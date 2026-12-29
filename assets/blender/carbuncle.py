"""Farmerville carbuncle generator (Blender 5.x, run as a Python module).

    python assets/blender/carbuncle.py --preview     # options in zone6_common.py

One mesh, rig and set of clips; four coats, each the tint of its stone: Ruby (rose cream), Emerald (sage), Sapphire
(slate blue) and Amethyst (lilac).

A fennec fox with one smooth oval stone in its forehead, in a low collar of fur. It stands on the bones, paws and mouth of
red_fox.py, finer in the limb. Measured on photos of wild fennecs, front on, as shares of the width of the face: eyes 0.44
apart and 0.2 long, nose 0.16 wide, ears as long as the head is high, half as wide as long, and set wide with bare warm
hollows. The skull is round and broad behind the eyes, the muzzle short, narrow and tapered to a small dark nose, the mouth
ends before the eye. A pale face, white legs, a dark tip on a long full tail.

The eyes are round, dark balls in modelled rims (around_eye): an almond opening with a thin dark edge, drawn out into a tear
line. The moving lids pass over the rims. The upper lip hangs a little over the lower, so that the shut mouth has no gaps.
The coat is painted hair by hair (skin_detail.py) with short tufts on the cheeks, chest, belly and tail (fur_tufts.py).

Clips (24 fps): Idle 72 (the ears turn by themselves), Walk 16 (2.46 studs a second), Run 14 (a springy bound, 7.80),
Graze 96, Startle 36 (a high hop), Flee 12 (ears flat, 11.28), Struggle 26, Exhausted 72, Squint 48.
"""

from __future__ import annotations

import importlib.util
import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gem_eyes  # noqa: E402
import skin_detail as S  # noqa: E402
import zone6_common as Z  # noqa: E402
from fur_tufts import grow  # noqa: E402
from jungle_cats import mirror  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_roundcone, smin, smoothstep, spline, unit)

# A copy of the fox's module of our own: its mouth is drawn along FOX.LIPS, and the red fox's must stay as they are.
_spec = importlib.util.spec_from_file_location("carbuncle_fox", os.path.join(HERE, "red_fox.py"))
FOX = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FOX)
FOX.LIPS = ((0.2, -0.25), (0.4, -0.275), (0.6, -0.3), (0.8, -0.315), (1.0, -0.31))
lips_z, TOOTH, TONGUE = FOX.lips_z, FOX.TOOTH, FOX.TONGUE

GEM, RIM = 6, 7  # vertex kinds, after the fox's
EAR = np.array((0.29, 0.03, 0.36))  # foot of the right ear, head units
EAR_Z, EAR_W = (0.0, 0.34, 0.96), (0.16, 0.285, 0.12)  # up the ear from its foot: height, half width
EAR_TIP = EAR_Z[2] + EAR_W[2]
ALMOND = (52, 36, 29)  # the opening of the eye, degrees from the gaze: to the corners, up, down
GEM_R = np.array((0.09, 0.124, 0.07))  # of the stone: half width, half height, how far it stands out


class Carbuncle(FOX.RedFox):
	SPECIES = "Carbuncle"
	VARIANTS = ["Ruby", "Emerald", "Sapphire", "Amethyst"]
	K = 0.6
	HEAD_S = 1.22
	SHORT = 0.24  # how much further forward the hind legs stand than the fox's
	HIPS, HEAD = (-1.4 + SHORT, 2.42), (1.8, 3.3)
	HIND = dict(x=0.27, joint=(-1.42 + SHORT, 2.25), knee=(-1.2 + SHORT, 1.52), hock=(-1.66 + SHORT, 0.82), ball=(-1.55 + SHORT, 0.17), ground=-1.42 + SHORT)
	TRUNK = np.array([
		(-1.74, 2.52, 2.12, 0.15), (-1.56, 2.74, 1.86, 0.31), (-1.18, 2.89, 1.68, 0.41), (-0.8, 2.91, 1.6, 0.435), (-0.4, 2.89, 1.55, 0.445),
		(0.0, 2.85, 1.5, 0.45), (0.5, 2.86, 1.45, 0.455), (1.0, 2.87, 1.42, 0.445), (1.4, 2.86, 1.5, 0.41), (1.7, 2.74, 1.7, 0.33), (1.9, 2.55, 2.0, 0.18)])
	VOXEL = 0.0118
	TRIS, TUFTS, MAX_TRIS = 6600, 1400, 11500
	TEX_RES, MAX_KB = 2048, 14000
	SIZE = ((0.5, 1.2), (4.2, 4.8), (2.85, 3.15))
	GAITS0 = {
		"Walk": dict(duty=0.53, exc=1.45, ahead=(0.47, 0.45), lift=(0.2, 0.24), top=(0.42, 0.5), off=(0.8, 0.8), land=(0.6, 0.4), phase={"BL": 0.0, "FR": 0.02, "BR": 0.5, "FL": 0.52}),
		"Run": dict(duty=0.29, exc=2.2, ahead=(0.46, 0.4), lift=(0.42, 0.46), top=(0.42, 0.42), off=(0.35, 0.1), land=(0.2, 0.35), phase={"BL": 0.0, "BR": 0.04, "FR": 0.45, "FL": 0.51}),
		"Flee": dict(duty=0.25, exc=2.35, ahead=(0.46, 0.4), lift=(0.44, 0.46), top=(0.41, 0.42), off=(0.35, 0.0), land=(0.2, 0.25), phase={"BL": 0.0, "BR": 0.035, "FR": 0.43, "FL": 0.48}),
	}
	LID_KIT = dict(cover=0.36, rise=0.2, angry=9, lash=4, margin=12, thick=(1.14, 1.12), strip=0.6)  # they pass over the rims
	RELIEF = (
		((0.27, 0.6, 0.01), (0.12, 0.13, 0.1), -0.03),  # the eye socket
		((0.36, 0.48, 0.03), (0.1, 0.14, 0.11), -0.05),  # the temple falls away behind it
		((0.17, 0.72, -0.1), (0.07, 0.12, 0.08), -0.012),  # beside the bridge
	)

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k) for c, g in self.GAITS0.items()}
		self.SOLE = 0.42 * k
		self.LO, self.HI = (-1.1 * k, -5.4 * k, -0.06), (1.1 * k, 3.3 * k, 5.7 * k)
		at = lambda *p: tuple(self.from_head(np.array(p, float)) * k)
		h = self.HEAD_S * k
		self.SNOUT_Y, self.SNOUT_MAX = at(0, 0.8, 0)[1], 0.35 * k
		self.EYE = dict(r=0.12 * h, sink=0.48, origin=at(0.17, 0.3, 0.015), aim=(0.22, 0.975, 0), gaze=(0.53, 0.85, 0.02))
		self.LID = dict(open=39, low=-32, close=30, low_close=20, angry=12)  # the outline of the eye at rest
		self.NECK = dict(at=(0, 1.55 * k, 2.8 * k), axis=(0, 0.75, 0.66), reach=1.5 * k)
		self.HEAD_LOOK = (0, -0.18 * h, 0.16 * h, 2.3 * h)
		Z.Animal.__init__(self, voxel_scale)

	# -- anatomy --
	def tail(self):
		"""Long and full: out behind in a low curve, the tip turned up."""
		pts = [(-1.56, 2.54), (-1.9, 2.47), (-2.28, 2.24), (-2.68, 1.96), (-3.1, 1.76), (-3.54, 1.72), (-3.94, 1.86), (-4.24, 2.12)]
		rad = [0.15, 0.24, 0.35, 0.44, 0.49, 0.47, 0.35, 0.12]
		x = np.linspace(0, len(pts) - 1, 26)
		key = lambda i: [spline(v, [(j, p[i]) for j, p in enumerate(pts)]) for v in x]
		out = np.array([np.zeros(len(x)), key(0), key(1)]).T
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		return out, np.interp(x, range(len(rad)), rad), L / L[-1]

	@staticmethod
	def ear_turn(sx):
		"""From the ear's own axes (x across, y the way it opens, z to the tip): leaning out, open to the front and side."""
		return rot_z(-sx * 22) @ rot_y(sx * 25) @ rot_x(5)

	def bones(self):
		B = super().bones()
		h = lambda p: tuple(self.from_head(p) * self.K)
		for s, sx in SIDES.items():
			foot = EAR * (sx, 1, 1)
			B["Ear" + s] = (h(foot), h(foot + self.ear_turn(sx) @ (0, 0, EAR_TIP)), "Head")
		return B

	def in_ear(self, H):
		"""Points in head units in the axes of the ear on their side."""
		q = np.empty_like(H)
		for sx in (-1, 1):
			m = np.sign(H[:, 0]) == sx if sx > 0 else H[:, 0] <= 0
			q[m] = (H[m] - EAR * (sx, 1, 1)) @ self.ear_turn(sx)
		return q

	GEM_AT = None

	def gem(self):
		"""The middle of the stone on the brow, and its axes (across, up the forehead, out), head units."""
		if self.GEM_AT is None:
			o, d = np.array((0, 0.15, 0.1)), unit((0, 0.94, 0.34))
			P = o + np.linspace(0.1, 0.9, 1500)[:, None] * d
			skull = [p for p in self.PARTS if p.region == "head" and p.name != "collar"]

			def f(H):
				D = None
				for p in skull:
					v = p.sdf(self.from_head(H) * self.K)
					D = v if D is None else smin(D, v, p.k)
				return D
			c = P[int(np.argmax(f(P) > 0))]
			e = 0.05
			n = unit((0, *[float((f((c + e * a)[None]) - f((c - e * a)[None]))[0]) for a in np.eye(3)[1:]]))
			self.GEM_AT = c, np.stack([(1.0, 0, 0), np.cross((1.0, 0, 0), n), n], 1)
		return self.GEM_AT

	def on_gem(self, H):
		"""Points in head units in the stone's own axes, in its radii: 1 across and up at its rim."""
		c, A = self.gem()
		return (H - c) @ A / GEM_R

	def parts(self):
		K, S0 = self.K, self.HEAD_S
		out = []
		for p in super().parts():
			if p.region in ("head", "muzzle", "ruff", "ear", "nose") or p.name in ("neck", "bib"):
				continue
			thin = 0.0 if p.name in ("trunk", "tail") else 0.012 if p.region == "paw" else 0.028 if p.region == "leg" else 0.05
			if thin:  # a fennec's limbs are finer than a fox's
				p.sdf = (lambda f, t: lambda P: f(P) + t * K)(p.sdf, thin)
			if p.name[:-1] in ("haunch", "thigh", "ham", "shin", "calf", "foot"):
				p.sdf = (lambda f: lambda P: f(P - (0, self.SHORT * K, 0)))(p.sdf)
			out.append(p)

		def on_head(name, sdf, k, region="head", bones=const_w(Head=1)):
			H = S0 * K
			out.append(Part(name, lambda P: sdf(self.to_head(P / K)) * H, k * H, lambda P: bones(self.to_head(P / K)), region, tau=0.018))

		def body(name, sdf, k, bones):
			out.insert(1, Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), "torso", tau=0.018))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		def neck_w(P):
			t = Z.seg_t(P, (0, *self.NAPE), (0, *self.HEAD))
			wc, wh = smoothstep(0.5, -0.3, t), smoothstep(0.55, 1.2, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		body("bib", ell((0, 1.52, 2.24), (0.31, 0.32, 0.5), rot_x(-24)), 0.3, neck_w)
		body("neck", cone((0, 1.12, 2.32), (0, 1.76, 3.12), 0.5, 0.38), 0.3, neck_w)
		# The head: a round, high skull, a clear step down at the eyes, a short fine muzzle, full cheeks.
		on_head("skull", ell((0, 0.17, 0.14), (0.43, 0.41, 0.34)), 0.16)
		on_head("forehead", ell((0, 0.37, 0.155), (0.32, 0.26, 0.255)), 0.14)
		on_head("bridge", cone((0, 0.54, -0.01), (0, 0.88, -0.165), 0.15, 0.085), 0.1)
		on_head("muzzle", cone((0, 0.48, -0.165), (0, 0.84, -0.23), 0.21, 0.125), 0.1, "muzzle")
		on_head("jaw", cone((0, 0.26, -0.26), (0, 0.83, -0.315), 0.17, 0.075), 0.08, "muzzle")
		for s, sx in SIDES.items():
			on_head("cheekbone" + s, ell((sx * 0.29, 0.27, -0.09), (0.2, 0.25, 0.19)), 0.14)
			on_head("masseter" + s, ell((sx * 0.27, 0.17, -0.15), (0.22, 0.3, 0.2)), 0.16)
			on_head("brow" + s, cone((sx * 0.13, 0.575, 0.13), (sx * 0.32, 0.45, 0.16), 0.055, 0.055), 0.08)
			for i, (y, z, w, r) in enumerate(((0.08, 0.04, 0.54, 0.17), (0.04, -0.11, 0.57, 0.18), (0.02, -0.28, 0.42, 0.17))):
				on_head(f"ruff{s}{i}", cone((sx * 0.27, y + 0.1, z + 0.04), (sx * w, y - 0.09, z - 0.07), r, 0.07), 0.16, "ruff")
			foot, turn = EAR * (sx, 1, 1), self.ear_turn(sx)

			def blade(P, foot=foot, turn=turn, dy=0.0, less=0.0, up=0.0, flat=0.42):
				"""Two round cones pressed flat: narrow at the foot, widest a third of the way up, a round tip."""
				q = ((P - foot) @ turn - np.array((0, dy, 0))) / (1, flat, 1)
				p = [np.array((0, 0, max(z, up))) for z in EAR_Z]
				r = [w - less for w in EAR_W]
				return smin(sd_roundcone(q, p[0], p[1], r[0], r[1]), sd_roundcone(q, p[1], p[2], r[1], r[2]), 0.05) * flat
			on_head("ear" + s, lambda P, blade=blade: np.maximum(blade(P), -blade(P, dy=0.1, less=0.03, up=0.06, flat=0.62)), 0.05, "ear",
				(lambda n, foot, turn: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(-0.02, 0.14, ((P - foot) @ turn)[:, 2])))("Ear" + s, foot, turn))
		on_head("nose", ell((0, 0.96, -0.165), (0.06, 0.052, 0.047), rot_x(-8)), 0.025, "nose")
		on_head("chin", ell((0, 0.83, -0.35), (0.075, 0.07, 0.045)), 0.05, "muzzle")
		self.PARTS = out

		def collar(P):
			"""A low rim of fur round the stone."""
			q = self.on_gem(P)
			r = np.hypot(q[:, 0], q[:, 1])
			return np.hypot((r - 1.2) * 0.095, q[:, 2] * GEM_R[2] + 0.024 + 0.07 * np.clip(q[:, 1], 0, 1.5) ** 2) - 0.034  # above the stone form() takes over
		on_head("collar", collar, 0.085)
		return out

	def form(self, P):
		"""The skin gives way in front of the eyes, so that their round balls and rims lie open all round."""
		D = super().form(P)
		if self.GEM_AT is not None:  # above the stone the collar runs out into the crown, with no corner in the profile
			g = self.on_gem(self.to_head(P / self.K))
			D = D - 0.028 * self.K * self.HEAD_S * smoothstep(3.0, 1.1, np.hypot(g[:, 0], g[:, 1])) * smoothstep(0.5, 1.25, g[:, 1]) * (np.abs(g[:, 2]) < 6)
		for e in getattr(self, "eyes", {}).values():
			q = P - e["c"]
			d = _len(q)
			D = -smin(-D, np.maximum(np.maximum(d - 1.01 * e["r"], 0.72 * e["r"] - d), 0.37 * d - q @ e["f"]), 0.2 * e["r"])
		return D

	def halves(self, P, canines=False):
		"""The upper lip stands out a little and hangs over the lower one, so that the shut mouth shows no gaps."""
		up, low = super().halves(P, canines)
		q = self.to_head(P / self.K)
		over = q[:, 2] - lips_z(q)
		return up - 0.016 * self.K * self.HEAD_S * smoothstep(0.42, 0.56, q[:, 1]) * smoothstep(0.13, 0.03, over), low

	def around_eye(self, e, t, out=0.0, r=1.0):
		"""A point on the rim of the eye: once round it with t (0: the outer corner, a quarter: the top), out degrees outside."""
		wide, up, down = ALMOND
		a, b = math.cos(TAU * t), math.sin(TAU * t)
		x, y = wide * a, (up if b > 0 else -down) * abs(b) ** 1.15 - 7 * max(-a, 0) ** 2
		n = math.hypot(x, y)
		th = math.radians(n + out)
		return e["c"] + r * e["r"] * (math.cos(th) * e["f"] + math.sin(th) * (e["sx"] * x * e["s"] + y * e["u"]) / n)

	def outside_eye(self, e, P):
		"""How many degrees each point lies outside the rim of the eye."""
		def polar(P):
			d = unit(P - e["c"]) if P.ndim == 1 else (P - e["c"]) / _len(P - e["c"])[:, None]
			return np.degrees(np.arccos(np.clip(d @ e["f"], -1, 1))), np.arctan2(d @ e["u"], e["sx"] * (d @ e["s"]))
		th, az = polar(np.array([self.around_eye(e, t) for t in np.linspace(0, 1, 180, endpoint=False)]))
		i = np.argsort(az)
		n, a = polar(P)
		return n - np.interp(a, az[i], th[i], period=TAU)

	def fittings(self):
		"""The fox's teeth and tongue; the rims of the eyes, almonds over round balls; and the stone: a smooth dome on
		the skin of the brow."""
		out = super().fittings()
		out = [(pts * (0.88, 1, 1) if kind == TOOTH else pts, faces, kind, jaw) for pts, faces, kind, jaw in out]  # well behind the lips
		rows, n = ((0, 0.985), (4, 1.035), (9, 1.055), (24, 1.055), (44, 1.05), (66, 1.03)), 28
		for e in self.eyes.values():
			V = [self.to_head(self.around_eye(e, j / n, o, r)[None] / self.K)[0] for o, r in rows for j in range(n)]
			out.append((np.array(V), [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rows) - 1) for j in range(n)], RIM, False))
		c, A = self.gem()
		m, n, V, F = 7, 28, [], []
		for i in range(m):
			a = math.radians(108 * i / m)
			for j in range(n):
				b = TAU * j / n
				V.append(c + A @ (GEM_R * (math.sin(a + 0.09) * math.cos(b), math.sin(a + 0.09) * math.sin(b), math.cos(a + 0.09))))
		for i in range(m - 1):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		V.append(c + A[:, 2] * GEM_R[2])
		F += [(m * n, j, (j + 1) % n) for j in range(n)]
		out.append((np.array(V), F, GEM, False))
		return out

	def keep_detail(self, ob, mod):
		"""The head and the rims of the ears keep more triangles for their size than the body."""
		q = np.array([v.co[:] for v in ob.data.vertices]) / self.K
		H = self.to_head(q)
		w = np.maximum(0.6 * smoothstep(-0.1, 0.2, H[:, 1]) * (H[:, 2] > -0.6), 1.3 * smoothstep(0.42, 0.55, H[:, 2]))
		w = np.maximum(w, 1.4 * smoothstep(0.45, 0.6, H[:, 1]))  # most of all the muzzle and the lips
		g = ob.vertex_groups.new(name="keep")
		for i, v in enumerate(1 - 0.6 * w):
			g.add([i], max(0.0, float(v)), "REPLACE")
		mod.vertex_group, mod.vertex_group_factor = "keep", 0.75

	# -- texture --
	def unwrap(self, ob):
		kind = self.kind
		self.kind = np.where(kind >= GEM, Z.LID_LOW, kind)  # as large in the texture as the lids
		super().unwrap(ob)
		self.kind = kind

	COMMON = dict(nose=rgb(52, 36, 40), lip=rgb(66, 44, 48), liner=rgb(40, 26, 28), iris=rgb(56, 32, 22))
	COATS = {
		"Ruby": dict(COMMON, coat=rgb(236, 202, 180), back=rgb(210, 158, 142), dark=rgb(134, 62, 66), pale=rgb(253, 244, 234), inner=rgb(248, 214, 204), hollow=rgb(206, 132, 128), lid=rgb(204, 142, 128),
			gem=(rgb(84, 2, 20), rgb(206, 14, 44), rgb(255, 104, 104))),
		"Emerald": dict(COMMON, coat=rgb(206, 217, 206), back=rgb(158, 182, 168), dark=rgb(74, 118, 100), pale=rgb(248, 251, 246), inner=rgb(238, 226, 218), hollow=rgb(184, 158, 148), lid=rgb(142, 170, 154),
			gem=(rgb(0, 48, 32), rgb(6, 146, 88), rgb(122, 240, 170))),
		"Sapphire": dict(COMMON, coat=rgb(170, 184, 208), back=rgb(122, 141, 176), dark=rgb(58, 76, 120), pale=rgb(240, 244, 251), inner=rgb(226, 218, 228), hollow=rgb(160, 142, 164), lid=rgb(112, 130, 164),
			gem=(rgb(6, 14, 78), rgb(24, 70, 206), rgb(116, 182, 255))),
		"Amethyst": dict(COMMON, coat=rgb(194, 180, 206), back=rgb(152, 134, 172), dark=rgb(92, 68, 122), pale=rgb(247, 242, 250), inner=rgb(234, 216, 230), hollow=rgb(170, 136, 164), lid=rgb(144, 124, 162),
			gem=(rgb(44, 6, 76), rgb(134, 44, 194), rgb(218, 152, 255))),
	}

	def flow(self, q, region):
		"""As on the fox, but the hair of the brow lies away from the stone."""
		out = super().flow(q, region)
		g = self.on_gem(self.to_head(q))
		r = np.hypot(g[:, 0], g[:, 1])
		w = (smoothstep(2.6, 1.3, r) * smoothstep(2.6, 1.2, np.abs(g[:, 2])) * (region == "head"))[:, None]
		_, A = self.gem()
		away = np.stack([g[:, 0], g[:, 1], 0 * r], 1) @ A.T / np.maximum(r, 1e-6)[:, None]
		out = out * (1 - w) + away * w
		return out / np.maximum(_len(out), 1e-6)[:, None]

	def coat_detail(self, P, N, region):
		"""As on the cats, but plush: finer, shorter hair."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = self.closed(P) / self.K
			T = S.along(self.flow(q, region), N)
			bend = S.noise(q, 2.6, 5)[:, None] - 0.5  # locks don't all lie the same way
			T = S.along(T + 0.5 * bend * np.cross(N, T), N)
			face = np.isin(region, ["head", "muzzle", "nose", "ear"])
			hairs = np.where(face, S.strands(q, T, 135, 0.075, 1), S.strands(q, T, 88, 0.13, 1))
			locks = np.where(face, S.strands(q, T, 60, 0.13, 3), S.strands(q, T, 32, 0.24, 3))
			rag = np.where(face, 0.03, 0.055) * (S.strands(q, T, 48, 0.1, 8) - 0.5)
			cache[len(P)] = hairs, locks, self.occlusion(P, N), T * rag[:, None]
		return cache[len(P)]

	def paint(self, P, N, region, variant):
		opened, closed = P, self.closed(P)
		hairs, locks, crease, rag = self.coat_detail(P, N, region)
		C = self.COATS[variant]
		one = lambda c: np.tile(c, (len(P), 1))
		P = closed / self.K  # painted with the mouth shut
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		leg, torso, tail, ear = np.isin(region, ["leg", "paw"]), region == "torso", region == "tail", region == "ear"
		H0 = self.to_head(P)
		H = mirror(H0)
		R = P + 1.5 * rag  # where the tints are looked up, so that they end in hairs
		HR = mirror(self.to_head(P + rag))
		ry, rz = R[:, 1], R[:, 2]
		h = np.isin(region, ["head", "muzzle", "nose", "ruff"]) | (H[:, 1] > 0.3) & ~ear & ~leg
		soft = lambda c, r, e=0.3, H=H: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		skin, rim = self.texel == Z.BODY, self.texel == RIM
		# Body: one soft colour, deeper along the back, pale below and on the chest.
		col = one(C["coat"])
		col = mix(col, C["back"], 0.8 * smoothstep(2.25, 2.85, rz) * smoothstep(1.9, 1.2, ry) * (torso | leg | tail))
		col = mix(col, C["pale"], 0.9 * smoothstep(1.98, 1.6, rz + 0.25 * nz) * torso)
		inside = leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)) * smoothstep(1.1, 1.45, rz)
		col = mix(col, C["pale"], 0.75 * inside)
		front = 0.72 * (ry - self.NAPE[0]) - 0.7 * (rz - self.NAPE[1])
		col = mix(col, C["pale"], smoothstep(0.12, 0.36, front - 0.25 * smoothstep(0.24, 0.42, np.abs(R[:, 0]))) * torso * (ry > 1.0))
		# Tail: the back's colour above, a dark tip.
		s = self.along_tail(R)
		tc = mix(one(C["coat"]), C["back"], 0.75 * smoothstep(-0.3, 0.7, nz))
		tc = mix(tc, C["dark"], 0.95 * smoothstep(0.68, 0.86, s))
		col = np.where(tail[:, None], mix(tc, col, smoothstep(0.1, 0.02, s)), col)
		# Legs: paler and paler down to white paws.
		col = mix(col, C["pale"], 0.92 * leg * smoothstep(1.75, 0.95, rz))
		# Face: a tinted crown, pale muzzle, cheeks and brows, a soft darker line from the eye to the nose.
		fy, fz = HR[:, 1], HR[:, 2]
		fc = mix(one(C["coat"]), C["back"], 0.45 * smoothstep(0.1, 0.42, fz) * smoothstep(0.62, 0.2, fy))
		line = np.interp(fy, (-0.25, -0.05, 0.15, 0.35, 0.5, 0.65, 0.8, 0.95), (-0.34, -0.2, -0.1, -0.06, -0.08, -0.13, -0.15, -0.12))
		fc = mix(fc, C["pale"], smoothstep(line + 0.05, line - 0.05, fz))
		fc = mix(fc, C["pale"], 0.35 * smoothstep(0.55, 0.85, fy))
		g = self.on_gem(H0)
		r = np.hypot(g[:, 0], g[:, 1])
		near = (np.abs(g[:, 2]) < 2.5) * (region == "head")
		fc = mix(fc, C["pale"], 0.6 * smoothstep(1.75, 1.35, r + 0.7 * (locks - 0.5)) * near)  # the collar
		fc = mix(fc, C["back"] * 0.6, 0.8 * smoothstep(1.12, 0.98, r) * near)
		e = self.eyes["R"]
		c = self.to_head(e["c"] / self.K)
		fc = mix(fc, C["pale"], 0.65 * soft(c + (-0.02, 0.0, 0.16), (0.14, 0.24, 0.075), 0.9))  # pale brows
		fc = mix(fc, C["back"], 0.3 * rim)
		# The dark line of a thin lid edge, drawn out at the inner corner into a soft tear line and a little at the outer one.
		fc = mix(fc, C["liner"], 0.94 * smoothstep(8, 4.5, self.outside_eye(e, self.from_head(H) * self.K)) * rim)
		inner, outer = (self.to_head(self.around_eye(e, t)[None] / self.K)[0] for t in (0.5, 0.0))

		def stroke(p, q, w0, w1):
			t = np.clip(((H - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
			w = w0 + (w1 - w0) * t
			return smoothstep(w, w * 0.35, _len(H - p - t[:, None] * (q - p))) * (skin | rim), t
		k, t = stroke(inner, inner + (-0.045, 0.17, -0.1), 0.028, 0.016)
		fc = mix(fc, C["liner"], 0.9 * k * (1 - t) ** 1.2)
		k, t = stroke(outer, outer + (0.05, -0.05, 0.02), 0.02, 0.008)
		fc = mix(fc, C["liner"], 0.85 * k * (1 - 0.5 * t))
		onto = np.where(np.isin(region, ["head", "muzzle", "nose", "ruff"]), 1.0, h * smoothstep(0.2, 0.4, H[:, 1]))
		col = mix(col, fc, onto * smoothstep(-0.3, -0.1, fy))
		# Ears: dark backs, pale hair inside along the rims round a bare, warmer hollow.
		q = self.in_ear(H0)
		half = np.interp(q[:, 2], EAR_Z, EAR_W)
		half = np.where(q[:, 2] > EAR_Z[2], np.sqrt(np.maximum(half ** 2 - (q[:, 2] - EAR_Z[2]) ** 2, 4e-4)), half)
		wide = np.abs(q[:, 0]) / half
		face = smoothstep(-0.03, 0.0, q[:, 1]) * smoothstep(1.03, 0.9, wide)
		ec = mix(one(C["coat"]), C["dark"], 0.9 * smoothstep(0.02, 0.6, q[:, 2] + 0.08 * (locks - 0.5)))
		ic = mix(one(C["inner"]), C["hollow"], 0.85 * smoothstep(1.0, 0.25, np.hypot(wide / 0.85, (q[:, 2] - 0.36) / 0.52) + 0.2 * (locks - 0.5)))
		ic = mix(ic, C["pale"], 0.8 * smoothstep(0.6, 0.86, wide + 0.18 * (locks - 0.5)))
		ec = mix(ec, ic, face)
		rest = np.min([p.sdf(opened) for p in self.PARTS if p.region in ("head", "ruff", "torso")], 0) / self.K
		near = smoothstep(0.004, 0.03, rest + 0.02 * (locks - 0.5)) * (ear | (region == "head")) * (q[:, 2] > -0.05) * (np.abs(q[:, 0]) < 0.34) * (np.abs(q[:, 1]) < 0.22) * (H[:, 1] < 0.3)
		col = mix(col, ec, near)
		# Nose and lips.
		nose = soft((0, 0.977, -0.158), (0.062, 0.076, 0.05), 0.08) * np.isin(region, ["nose", "muzzle", "head"])
		col = mix(col, C["nose"] * (0.9 + 0.5 * smoothstep(0.2, 0.9, nz))[:, None], nose)
		col = mix(col, C["nose"] * 0.35, soft((0.036, 1.003, -0.166), (0.016, 0.05, 0.012), 0.4) * nose)
		split = smoothstep(0.011, 0.004, H[:, 0]) * smoothstep(0.87, 0.91, H[:, 1]) * (H[:, 2] < -0.19) * (H[:, 2] > -0.31)
		line = 0.018 * np.clip((H[:, 1] - 0.58) / 0.24, 0, 1) ** 0.8 + 1e-6  # half its width: it runs out to a point
		lip = smoothstep(line, line * 0.33, np.abs(H[:, 2] - lips_z(H))) * (H[:, 1] > 0.58)
		col = mix(col, C["lip"], 0.9 * np.maximum(split, lip) * h)
		cut = np.zeros(len(P))
		for L, w in ((self.FORE, 0.066), (self.HIND, 0.062)):
			for i in (-1, 0, 1):
				cut = np.maximum(cut, smoothstep(0.012, 0.004, np.abs(ax - L["x"] - i * w)) * smoothstep(L["ground"] + 0.12, L["ground"] + 0.17, y) * smoothstep(L["ground"] + 0.4, L["ground"] + 0.35, y) * (region == "paw") * (z < 0.17))
		col = mix(col, col * 0.6, cut)
		# Light, and the plush itself: fine hairs, faint soft partings between the locks.
		light = 0.97 + 0.06 * smoothstep(-0.2, 0.9, nz) - 0.06 * smoothstep(0.0, -0.8, nz)
		hairy = (1 - nose) * (1 - 0.5 * (region == "paw")) * (1 - 0.4 * ear) * (1 - 0.4 * rim) * (1 - 0.3 * (h & (H[:, 1] > 0.6)))
		crease = crease * (1 - 0.85 * h * smoothstep(0.08, 0.04, np.abs(H[:, 2] - lips_z(H))) * (H[:, 1] < 0.8))
		crease = crease * (1 - 0.8 * smoothstep(0.1, 0.25, H[:, 1]) * h)
		deep = mix(np.ones(3), C["back"] / C["back"].max(), 0.8)  # the roots are deeper in colour, not greyer
		roots = 1 - 0.3 * (hairy * (1 - locks) ** 1.5)[:, None] * (1.25 - deep)
		col = col * roots
		light = light * (1 + hairy * (0.16 * (locks - 0.55) + 0.24 * (hairs - 0.5))) * (1 - (0.3 - 0.15 * ear) * crease)
		col = col * light[:, None]
		# The inside of the mouth.
		inn = self.in_mouth(opened, N) & skin
		HO = mirror(self.to_head(opened / self.K))
		mc = mix(one(rgb(70, 30, 34)), rgb(150, 72, 74), smoothstep(0.32, 0.66, H[:, 1]))
		depth = -self.form(closed) / self.K  # in from the skin of the shut mouth
		mc = mix(C["lip"], mc, smoothstep(0.022, 0.045, depth))
		furry = 1 - smoothstep(0.76, 0.84, H[:, 1])
		mc = mix(mc, col, furry * smoothstep(1.5, 1, depth / (0.022 + 0.05 * smoothstep(0.7, 0.62, H[:, 1]))))
		mc = mix(mc, rgb(38, 14, 18), smoothstep(self.HINGE[1] + 0.14, self.HINGE[1] + 0.05, HO[:, 1]))
		col = np.where(inn[:, None], mc, col)
		corner = h * smoothstep(0.64, 0.59, H[:, 1]) * smoothstep(0.42, 0.46, H[:, 1]) * smoothstep(0.09, 0.06, np.abs(H[:, 2] - lips_z(H)))
		col = mix(col, C["pale"] * roots * light[:, None], corner * inn)  # pale fur closes over the corners
		tone = np.where(H[:, 1] > 0.5, 1.0, 0.75 + 0.5 * np.clip(H[:, 1] - 0.3, 0, 0.5))
		col = np.where((self.texel == TONGUE)[:, None], mix(one(rgb(220, 124, 128)), rgb(176, 84, 92), smoothstep(0.02, 0.0, H[:, 0])) * tone[:, None], col)
		col = np.where((self.texel == TOOTH)[:, None], rgb(248, 243, 230), col)
		m = self.texel == GEM
		col[m] = self.paint_gem(self.on_gem(self.to_head(opened[m] / self.K)), C["gem"])
		return col

	@staticmethod
	def paint_gem(g, shades):
		"""A polished cabochon: dark at the rim, lit from within on the side away from the light, one clear highlight."""
		deep, main, glow = shades
		a, b = g[:, 0], g[:, 1]
		r = np.hypot(a, b)
		blob = lambda x, y, w, k: smoothstep(1, 0, np.hypot((a - x) / w, (b - y) / k))
		c = mix(np.tile(main, (len(g), 1)), deep, 0.85 * smoothstep(0.45, 1.0, r) ** 1.2)
		c = mix(c, deep, 0.45 * blob(-0.05, 0.45, 0.9, 0.7))
		c = mix(c, glow, 0.85 * blob(-0.12, -0.42, 0.75, 0.52))
		c = mix(c, deep * 0.55, smoothstep(0.93, 1.02, r))
		t = np.hypot((a - 0.3 - 0.25 * (b - 0.42)) / 0.17, (b - 0.42) / 0.23)
		return mix(c, rgb(255, 252, 250), 0.96 * smoothstep(1.15, 0.8, t))

	def eye_look(self, variant):
		"""Dark brown with a large pupil, as a night animal's by day."""
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=33, slit=0.9, ring=74, ball=rgb(30, 19, 18), lid=0.9, lid_rgb=C["lid"])

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""A fennec's eye. No band of lid on the ball: the rims are modelled."""
		q = p[m] - e["c"]
		col[m] = gem_eyes.ball(q / Z._len(q)[:, None], e, L["iris"], pupil=36, ring=72, slit=0.85, rim=0.8, glow=0.2, white=L["ball"])

	# -- tufts --
	def tuft_sites(self, P, N):
		"""Short plush that only softens the outline: longest on the tail, the cheeks and the chest, a small collar round
		the stone. None on the face, the ears, the lower legs and the paws."""
		q = self.closed(P) / self.K
		region = self.regions(P)
		x, y, z = q.T
		H = self.to_head(q)
		on = lambda *r: np.isin(region, r)
		low = smoothstep(1.85, 1.68, z) * on("torso")
		throat = smoothstep(1.2, 1.55, y) * on("torso")
		s = self.along_tail(q)
		length = np.select([on("tail"), on("ruff"), on("leg")], [0.24 + 0.14 * smoothstep(0.1, 0.45, s) - 0.12 * smoothstep(0.86, 0.98, s), 0.17, 0.15], 0.2 + 0.03 * low + 0.05 * throat)
		chance = np.select([on("tail"), on("ruff"), on("torso"), on("leg")], [1.0, 1.0, 0.0, 0.3], 0.0)
		chance = np.maximum(chance, np.maximum(low, throat)) * np.where(on("leg"), smoothstep(1.15, 1.5, z), 1)
		back = on("head") & (H[:, 1] < 0.05)
		chance, length = np.where(back, 0.8, chance), np.where(back, 0.12, length)
		chance = np.where((H[:, 1] > 0.16) & on("head", "ruff", "muzzle", "nose") | (self.jaw_w(P) > 0), 0, chance)
		chance = np.where(on("ruff") & (H[:, 1] > 0.0) & (H[:, 2] > -0.12), 0, chance)  # the temples lie smooth
		chance = np.where(self.solid_gap(P, N) < 0.02, 0, chance)  # not down in a fold
		ax = np.abs(H[:, 0])
		cheek = on("head", "ruff", "muzzle") & (H[:, 1] > 0.1) & (H[:, 1] < 0.38) & (ax > 0.36) & (H[:, 2] < 0.02)
		chance, length = np.where(cheek, 0.5, chance), np.where(cheek, 0.14, length)
		lie = self.flow(q, region)
		chance = np.where(self.in_mouth(P, N, -1), 0, chance)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		chance = np.where(bald < 0.07 * self.K, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 2.6 * e["r"], 0, chance)
		g = self.on_gem(H)
		r = np.hypot(g[:, 0], g[:, 1])
		chance = np.where(on("head") & (np.abs(g[:, 2]) < 2) & (r < 2), 0, chance)
		return chance, length * self.K, lie

	def make_material(self, path):
		me, self.root_at = grow(self.ob.data, self.kind == Z.BODY, self.TUFTS, self.tuft_sites, width=0.27, lift=0.14, gap=0.3, stray=0.05, soft=0.92, blade=True)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return Z.Animal.make_material(self, path)

	def paint_kit_lid(self, col, p, k, e, lid, edge, L):
		"""The lids wear the fur they lie against when shut, short and fine, with one soft fold and a thin dark edge."""
		kit, up = self.kit, k[lid] == Z.LID_UP
		q = p[lid] - e["c"]
		R = _len(q)
		f, u, s = e["f"], e["u"], e["s"]
		lon = np.arctan2(q @ u, q @ f) + np.radians(np.where(up, -self.LID["close"], self.LID["low_close"]))
		side = q @ s / R
		n = np.sqrt(np.maximum(1 - side ** 2, 0))[:, None] * (np.cos(lon)[:, None] * f + np.sin(lon)[:, None] * u) + side[:, None] * s
		# The skin round the eye, without its dark strokes, blurred.
		d = p - e["c"]
		far = _len(d) / e["r"]
		ring = np.nonzero((k == Z.BODY) & (far > 1.3) & (far < 2.1) & (d @ f > 0))[0]
		ring = ring[:: max(1, len(ring) // 2500)]
		tone = col[ring].mean(1)
		ring = ring[tone > np.percentile(tone, 30)]
		at = d[ring] / _len(d[ring])[:, None]
		c = np.empty((len(n), 3))
		for i in range(0, len(n), 4096):
			w = np.exp((n[i:i + 4096] @ at.T - 1) / 0.09)
			c[i:i + 4096] = w @ col[ring] / w.sum(1)[:, None]
		edge = np.where(edge < -40, edge + 360, edge)
		x = p[lid] / self.K
		c = c * (0.93 + 0.14 * S.strands(x, np.tile(s, (len(x), 1)), 135, 0.075, 1))[:, None]
		fold = kit["crease"] * np.where(up, self.face["open"] - kit["edge"], kit["rim"] - self.face["low"])
		c = c * (1 - 0.2 * np.exp(-((edge - fold) / 5) ** 2) + 0.05 * np.exp(-((edge - fold + 10) / 6) ** 2))[:, None]
		return mix(c, self.COATS["Ruby"]["liner"], 0.92 * smoothstep(kit["lash"] * 1.3, kit["lash"] * 0.45, edge))

	# -- clips --
	def body(self, clip, t, f):
		"""The fox's clips on lighter feet: a bound with more spring, ears that never rest, a tail that streams out level."""
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		b = {} if clip in ("Run", "Flee") else super().body(clip, t, f)

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			p = lambda at, w=0.045: pulse(t, at, w)
			ears(Rz(24 * p(0.26) + 10 * p(0.37, 0.035)) @ Rx(7 * p(0.26)) @ Ry(-5 * p(0.8, 0.06)), Rz(-24 * p(0.64) - 10 * p(0.74, 0.035)) @ Rx(7 * p(0.64)) @ Ry(5 * p(0.8, 0.06)))
		elif clip == "Walk":
			ears(Rx(3 + 4 * c(0.12, 2)) @ Rz(5 * c(0.3)), Rx(3 + 4 * c(0.12, 2)) @ Rz(5 * c(0.3)))
			tail(Rz(4 * c(0.5)) @ Rx(-3 + 2 * c(0.15, 2)), Rz(6 * c(0.6)) @ Rx(2 * c(0.25, 2)), Rz(7 * c(0.72)) @ Rx(2.5 * c(0.35, 2)), Rz(9 * c(0.84)) @ Rx(3 * c(0.45, 2)))
		elif clip in ("Run", "Flee"):
			# Both hind feet, a spring, both fore feet, a longer spring with the feet gathered under an arched back.
			fast = clip == "Flee"
			A = 1.15 if fast else 1.0
			tuck = c(0.93)  # 1 with the feet gathered, -1 stretched out
			spring = (0.115 if fast else 0.125) * c(0.37, 2)
			hips = 0.02 + spring + 0.06 * A * c(0.45)
			fore = -0.05 + spring + 0.06 * A * c(0.1)
			pelvis, chest = A * (2 + 13 * tuck), A * (-1 - 9 * c(0.9))
			up = lambda P, Q, deg: math.sin(math.radians(deg)) * (Q[0] - P[0]) + math.cos(math.radians(deg)) * (Q[1] - P[1])
			waist = math.degrees(math.asin((self.NAPE[1] + fore - self.HIPS[1] - hips - up(self.HIPS, self.WAIST, pelvis) - up(self.RIBS, self.NAPE, chest)) / (self.RIBS[0] - self.WAIST[0])))
			middle = self.HIPS[1] + hips + up(self.HIPS, self.WAIST, pelvis) + up(self.WAIST, self.RIBS, waist) / 2 - (self.WAIST[1] + self.RIBS[1]) / 2
			self.trunk(b, pelvis=pelvis, waist=waist, chest=chest, head=(-5 if fast else -3) + 2.5 * c(0.3), head_z=(-0.3 if fast else -0.16) + 0.6 * spring + 0.03 * c(0.06), at=(0, middle), roll=(s(1), 0, -s(1), 0, 0))
			ears(Rx(44 + 5 * c(0.5)) if fast else Rx(16 + 11 * c(0.5, 2)))
			b["Jaw"] = (Rx(-(8 + 4 * c(0.6) if fast else 2 + 2 * c(0.6))), None)
			lead = (-16, -3, 7, 14) if fast else (-12, -3, 5, 8)
			tail(*(Rx(a - w * c(ph)) for a, w, ph in zip(lead, (8, 8, 9, 11), (0.05, 0.17, 0.29, 0.41))))
		elif clip == "Graze":
			R, move = b["Hips"]
			b["Hips"] = R, move + Vector((0, 0, 0.12 * self.K))  # its head is the larger one
		elif clip == "Exhausted":
			tail(Rx(15 + 1.2 * s(1)), Rx(7) @ Rz(2 * s(1)), Rz(4 * s(1)) @ Rx(2), Rz(6 * s(1, -0.1)) @ Rx(-4))
		return b


if __name__ == "__main__":
	Z.main(Carbuncle)
