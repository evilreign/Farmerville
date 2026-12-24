"""Farmerville hyena generator (Blender 5.x, run as a Python module).

    python assets/blender/hyena.py --preview     # options in zone8_common.py

One mesh, rig and set of clips; four coats: Spotted, Striped, Brown, Ginger. The jaw is cut free of the muzzle by a
real slit, so the mouth opens on a painted palate and tongue when it giggles, cackles, snaps and pants.

Clips (24 fps): Idle 72 (head tilt, then a giggle), Walk 24 (lope, head low), Run 13, Graze 96 (sniffing, then
gnawing), Startle 33 (recoil, hop, cackle), Flee 11, Struggle 24 (half rearing, yanking, snapping), Exhausted 72
(panting), Squint 48. Ground speeds in studs per second: Walk 2.6, Run 13, Flee 19.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, seg_t, smoothstep, spline)
from zone8_common import SIDES, TAU, Zone8Animal, main  # noqa: E402

LEG_X = 0.42
FRONT = dict(top=(0.98, 2.62), joint=(0.66, 1.52), foot=(0.92, 0.3), ground=1.04)
BACK = dict(top=(-1.12, 2.15), joint=(-1.62, 1.06), foot=(-1.32, 0.3), ground=-1.2)
TAIL = [(-1.5, 2.5, 0.14), (-1.76, 2.34, 0.15), (-1.95, 2.02, 0.19), (-2.05, 1.66, 0.2), (-2.08, 1.36, 0.14), (-2.06, 1.16, 0.06)]
TAIL_S = (0.0, 0.33, 0.66, 1.0)
NECK_A, NECK_B = (0, 1.1, 2.88), (0, 2.12, 3.5)
SLIT = 0.024  # half the gap between the lips


def gait(speed, frames, duty, **kw):
	return dict(duty=duty, exc=speed * duty * frames / 24, **kw)


def lip_z(y):
	"""Height of the mouth line; it curls up into a grin at the corners."""
	return 3.375 + 0.55 * np.clip(3.02 - y, 0, 0.4) ** 1.5


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.25 - y) / 0.8, 0, 1)
	wc = np.clip((y - 0.15) / 0.75, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = np.clip(1 - t / 0.55, 0, 1)
	wh = np.clip((t - 0.65) / 0.35, 0, 1) * 0.65
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


def crest_w(P):
	"""The mane follows whatever skin it grows from."""
	b = smoothstep(1.0, 1.4, P[:, 1])
	h = smoothstep(2.05, 2.3, P[:, 1])
	out = {k: w * (1 - b) for k, w in torso_w(P).items()}
	for k, w in neck_w(P).items():
		out[k] = out.get(k, 0) + w * b * (1 - h)
	out["Head"] = out["Head"] + b * h
	return out


def head_w(P):
	j = smoothstep(0.015, -0.015, P[:, 2] - lip_z(P[:, 1])) * smoothstep(2.62, 2.9, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


class Hyena(Zone8Animal):
	SPECIES = "Hyena"
	VARIANTS = ["Spotted", "Striped", "Brown", "Ginger"]
	VOXEL = 0.027
	TRIS = 3600
	LO, HI = (-1.05, -2.55, -0.06), (1.05, 3.85, 5.0)
	SIZE = ((1.2, 1.7), (5.2, 6.2), (4.4, 5.0))
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": gait(2.6, 24, 0.62, lift=0.3, flex=45, phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Run": gait(13, 13, 0.34, lift=0.5, flex=75, phase={"BL": 0.0, "BR": 0.15, "FL": 0.45, "FR": 0.6}),
		"Flee": gait(19, 11, 0.29, lift=0.62, flex=90, phase={"BL": 0.0, "BR": 0.08, "FL": 0.46, "FR": 0.55}),
	}
	TOE, HEEL, SHIFT_MAX, SOLE = 0.3, -0.2, 0.22, 0.45
	EYE = dict(r=0.105, sink=0.42, origin=(0.1, 2.5, 3.8), aim=(0.55, 0.85, 0.1), gaze=(0.58, 0.8, 0.06))
	LID = dict(open=48, low=-50, close=50, low_close=14, angry=34)
	NECK = dict(at=(0, 1.95, 3.4), axis=(0, 0.86, 0.5), reach=1.4)
	SNOUT_Y, SNOUT_MAX = 3.2, 0.35

	# -- anatomy --
	def tail(self):
		n = np.arange(len(TAIL))
		out = np.array([[0] + [spline(v, list(zip(n, (p[i] for p in TAIL)))) for i in (0, 1, 2)] for v in np.linspace(0, len(TAIL) - 1, 16)])
		pts = out[:, :3]
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		return pts, out[:, 3], L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(float(np.interp(s, S, pts[:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.1, 2.36), (0, -0.3, 2.52), "Root"),
			"Spine": ((0, -0.3, 2.52), (0, 0.5, 2.7), "Hips"),
			"Chest": ((0, 0.5, 2.7), (0, 1.2, 2.86), "Spine"),
			"Neck": ((0, 1.2, 2.86), (0, 2.1, 3.46), "Chest"),
			"Head": ((0, 2.1, 3.46), (0, 3.2, 3.56), "Neck"),
			"Jaw": ((0, 2.6, 3.42), (0, 3.3, 3.24), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.33, 2.3, 4.02), (sx * 0.5, 2.24, 4.55), "Head")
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

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, sdf, k, bones, region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2, sx=1.0):
			q = np.array([sx, 1, 1])
			return lambda P: sd_roundcone(P / q, np.array(a) / q, np.array(b) / q, r1, r2) * min(sx, 1.0)
		# High shoulders, deep chest, and a back that falls away to low hips.
		add("barrel", cone((0, -1.02, 2.32), (0, 0.7, 2.64), 0.54, 0.76, 0.9), 0, torso_w, "torso")
		add("chest", ell((0, 0.92, 2.52), (0.62, 0.74, 0.86), rot_x(-8)), 0.3, torso_w, "torso")
		add("belly", ell((0, -0.5, 2.06), (0.48, 0.95, 0.42), rot_x(4)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.16, 2.28), (0.55, 0.54, 0.52)), 0.3, torso_w, "torso")
		for s, sx in SIDES.items():
			add("shoulder" + s, ell((sx * 0.41, 0.95, 2.6), (0.27, 0.46, 0.74), rot_x(-12)), 0.22,
				(lambda s: lambda P: {"Chest": np.full(len(P), 0.7), f"LegF{s}_Upper": np.full(len(P), 0.3)})(s), "torso")
			add("haunch" + s, ell((sx * 0.38, -1.14, 2.02), (0.3, 0.5, 0.66), rot_x(16)), 0.24,
				(lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.25 + 0.45 * smoothstep(2.2, 1.6, P[:, 2])))(s), "torso")
		add("neck", cone(NECK_A, NECK_B, 0.64, 0.46, 0.92), 0.3, neck_w, "torso")
		# A broad skull, strong cheeks and a blunt, heavy muzzle.
		add("skull", ell((0, 2.4, 3.7), (0.5, 0.52, 0.46)), 0.16, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.27, 2.45, 3.5), (0.25, 0.36, 0.3)), 0.16, head_w, "head")
		add("muzzle", cone((0, 2.7, 3.62), (0, 3.17, 3.55), 0.36, 0.28, 1.08), 0.16, head_w, "muzzle")
		add("jaw", cone((0, 2.68, 3.32), (0, 3.12, 3.27), 0.26, 0.195, 1.15), 0.08, head_w, "muzzle")
		add("nose", ell((0, 3.42, 3.68), (0.145, 0.085, 0.1)), 0.04, const_w(Head=1), "nose")
		for s, sx in SIDES.items():  # big round ears
			a, b = (sx * 0.33, 2.3, 4.02), (sx * 0.48, 2.26, 4.36)
			add("ear" + s, ell((sx * 0.46, 2.26, 4.3), (0.27, 0.09, 0.33), rot_y(sx * 24)), 0.07,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.45, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
		# The mane: soft clumps leaning back, from between the ears to the middle of the back.
		for i, (y, z, r, up) in enumerate(self.crest()):
			add(f"crest{i}", cone((0, y, z), (0, y - 0.2, z + up), r, r * 0.72, 0.85), 0.13, crest_w, "crest")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in TAIL_S[1:3]]
			wh = 0.6 * np.clip(1 - s / 0.15, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.33, 0.225, 0.18)), ("B", BACK, "Hips", (0.35, 0.21, 0.165))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.18, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.06, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.22), "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.38, 0.24, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g + 0.03, 0.16), (0.23, 0.3, 0.19)), 0.06, w, "paw")
				for i in (-1, 0, 1):
					add(f"toe{fb}{s}{i}", ell((x + i * 0.13, g + 0.23 - 0.035 * abs(i), 0.12), (0.088, 0.12, 0.125)), 0.035, w, "paw")
		return out

	def crest(self):
		"""(y, z, radius, height) of each clump, on the line of the back."""
		out = []
		for i, y in enumerate((2.42, 2.16, 1.88, 1.6, 1.32, 1.04, 0.76, 0.48, 0.22)):
			z = spline(y, [(0.0, 3.2), (0.5, 3.36), (1.0, 3.45), (1.5, 3.66), (2.0, 3.9), (2.45, 4.08)])
			size = spline(y, [(0.2, 0.55), (0.8, 0.9), (1.6, 1.1), (2.2, 0.95), (2.45, 0.7)])
			out.append((y, z - 0.08, (0.2 - 0.03 * (i % 2)) * size, (0.17 + 0.05 * (i % 2)) * size))
		return out

	def solid(self, P):
		return super().sdf(P)

	def sdf(self, P):
		d = self.solid(P)
		near = (P[:, 1] > 2.6) & (P[:, 2] > 2.9) & (P[:, 2] < 3.9)
		if near.any():
			q = P[near]
			gap = SLIT * smoothstep(2.74, 2.86, q[:, 1]) - np.abs(q[:, 2] - lip_z(q[:, 1]))
			gap = np.minimum(gap, q[:, 1] - 2.74)
			d[near] = np.maximum(d[near], gap)
		return d

	def uv_scale(self, c):
		return 1.7 if c[1] > 2.2 and c[2] > 3.0 else 1.0

	def unwrap(self, ob):
		"""The tail hangs right behind the thighs: unwrapped with them, they would share the same texels."""
		me = ob.data
		tail = np.array([self.kind[p.vertices[0]] == 0 for p in me.polygons]) & (self.regions(np.array([p.center[:] for p in me.polygons])) == "tail")
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for part in (~tail, tail):
			me.polygons.foreach_set("select", part)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data

		def size(part):
			"""UV area per square stud."""
			flat = 0.0
			ps = [p for p, m in zip(me.polygons, part) if m]
			for p in ps:
				a, b, c = (uv[i].uv for i in list(p.loop_indices)[:3])
				flat += abs((b - a).cross(c - a))
			return flat / sum(p.area for p in ps)
		fix = math.sqrt(size(~tail) / size(tail))  # each unwrap filled the whole square
		for p, t in zip(me.polygons, tail):
			k = self.kind[p.vertices[0]]
			s = 3.0 if k == 1 else 1.8 if k else fix if t else self.uv_scale(np.array(p.center[:]))
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- coat --
	COATS = {
		"Spotted": dict(coat=rgb(212, 172, 122), back=rgb(192, 146, 96), pale=rgb(234, 208, 168), mark=rgb(104, 72, 56), muzzle=rgb(82, 62, 58), crest=rgb(176, 122, 74),
			sock=0.5, tail=rgb(66, 48, 46), ear=rgb(150, 106, 72), inner=rgb(238, 192, 166), spots=1.0),
		"Striped": dict(coat=rgb(192, 170, 134), back=rgb(162, 142, 114), pale=rgb(216, 198, 166), mark=rgb(68, 56, 54), muzzle=rgb(74, 66, 74), crest=rgb(86, 76, 82),
			sock=0.35, tail=rgb(66, 58, 64), ear=rgb(120, 110, 112), inner=rgb(236, 200, 188), stripes=1.0, throat=0.9),
		"Brown": dict(coat=rgb(104, 68, 52), back=rgb(82, 53, 44), pale=rgb(132, 92, 68), mark=rgb(62, 42, 40), muzzle=rgb(56, 42, 42), crest=rgb(240, 212, 160),
			sock=0.0, tail=rgb(52, 38, 38), ear=rgb(70, 48, 44), inner=rgb(204, 152, 128), mantle=rgb(238, 208, 156)),
		"Ginger": dict(coat=rgb(226, 118, 58), back=rgb(206, 94, 44), pale=rgb(250, 208, 160), mark=rgb(122, 56, 38), muzzle=rgb(96, 54, 46), crest=rgb(150, 66, 40),
			sock=0.4, tail=rgb(92, 46, 38), ear=rgb(140, 64, 42), inner=rgb(250, 200, 170), spots=0.85, sparse=1.7, cheeks=1.0),
	}

	def spots(self, P, region, sparse):
		"""Soft dark spots of mixed sizes over the flanks, haunches and upper legs, 0..1."""
		rng = random.Random(11)
		ok = np.nonzero(np.isin(region, ["torso", "leg"]) & (P[:, 2] > 0.75) & (P[:, 1] < 2.0))[0]
		C, R, A = np.empty((0, 3)), [], []
		for i in rng.sample(list(ok), min(9000, len(ok))):
			p = P[i]
			r = rng.choice((0.065, 0.09, 0.115, 0.135)) * (0.72 if p[2] < 1.6 else 1.0) * (1 + 0.12 * (sparse > 1))
			if len(C) and (_len(C - p) < (np.array(R) + r) * 1.4 * sparse).any():
				continue
			C, R, A = np.vstack([C, p]), R + [r], A + [rng.uniform(0, TAU)]
		R, A = np.array(R), np.array(A)
		out = np.zeros(len(P))
		for a in range(0, len(P), 20000):
			q = P[a:a + 20000]
			D = np.linalg.norm(q[:, None] - C[None], axis=2) / R
			j = np.argmin(D, 1)
			v = q - C[j]
			ang = np.arctan2(v[:, 2], v[:, 1]) + A[j]
			out[a:a + 20000] = smoothstep(1.25, 0.8, D[np.arange(len(q)), j] * (1 + 0.13 * np.sin(2 * ang) + 0.07 * np.sin(3 * ang + A[j])))
		return out * np.isin(region, ["torso", "leg"])

	def stripes(self, P, N, region):
		x, y, z = P.T
		side = np.where(x > 0, 1.0, -1.0)
		w = y * 2.05 + 0.13 * np.sin(z * 3.2 + side) - 0.3 * (z - 2.3) * smoothstep(0.4, 1.2, y) + 0.3 * (z - 2.3) * smoothstep(-0.6, -1.3, y) + 0.1 * side
		idx = np.floor(w)
		saw = np.abs(w - idx - 0.5) * 2
		low = 2.1 + 0.16 * np.sin(idx * 2.6 + side)
		thick = (0.27 + 0.05 * np.sin(idx * 1.7)) * smoothstep(low - 0.2, low + 0.5, z)
		body = smoothstep(0.1, -0.1, saw - thick) * smoothstep(low - 0.2, low + 0.1, z) * smoothstep(1.75, 1.5, y)
		leg = np.abs(((z * 2.5 + 0.12 * np.sin(y * 5)) % 1.0) - 0.5) * 2
		legs = smoothstep(0.1, -0.1, leg - 0.36 * smoothstep(0.15, 0.6, np.abs(N[:, 0]))) * smoothstep(0.42, 0.55, z) * smoothstep(1.98, 1.8, z)
		return np.where(region == "leg", np.maximum(legs, body), np.where(region == "torso", body, 0.0))

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose", "ear"])
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))
		col = np.tile(C["coat"], (len(P), 1))
		col = mix(col, C["back"], 0.8 * smoothstep(-0.1, 0.9, nz) * smoothstep(2.2, 2.8, z) * ~head)
		pale = 0.85 * smoothstep(0.1, -0.7, nz) * smoothstep(2.4, 1.9, z) * smoothstep(0.42, 0.3, ax) * ~is_leg * ~head
		pale = np.maximum(pale, 0.7 * smoothstep(0.35, 0.8, N[:, 1] - 0.4 * nz) * smoothstep(1.0, 1.5, y) * ~is_leg * ~head)
		col = mix(col, C["pale"], pale)
		if "mantle" in C:  # a pale cape over the neck and shoulders
			edge = y - 0.45 * np.clip(z - 2.9, -1.2, 1.0) - 0.05 * np.sin(ax * 13) - 0.04 * np.sin(z * 11)
			m = smoothstep(0.75, 1.1, edge + 0.2) * smoothstep(2.05, 2.6, z + 0.05 * np.sin(y * 12) + 0.3 * smoothstep(0.35, 0.0, ax))
			m = m * np.where(head, smoothstep(2.32, 2.02, y), 1.0)
			col = mix(col, C["mantle"], m)
		if "spots" in C:
			col = mix(col, C["mark"], 0.88 * C["spots"] * self.spots(P, region, C.get("sparse", 1.0)) * (1 - 0.6 * pale))
		if "stripes" in C:
			col = mix(col, C["mark"], 0.92 * self.stripes(P, N, region))
		if "throat" in C:  # the striped hyena's black throat
			col = mix(col, C["mark"], C["throat"] * soft((0, 2.05, 2.98), (0.4, 0.5, 0.26), 0.35) * (region == "torso"))
		# Legs darken towards the paws.
		col = mix(col, C["muzzle"], C["sock"] * is_leg * smoothstep(0.75, 0.2, z))
		near = lambda mane: np.min([q.sdf(P) for q in self.PARTS if (q.region == "crest") == mane], 0)
		m = smoothstep(0.035, -0.035, near(True) - near(False))  # the mane melts into the coat
		col = mix(col, mix(C["crest"] * 0.86, C["crest"], smoothstep(-0.2, 0.8, nz)), m)
		t = region == "tail"
		col = np.where(t[:, None], mix(np.tile(C["coat"], (len(P), 1)), C["tail"], smoothstep(1.98, 1.6, z)), col)
		# Face: a dark blunt muzzle, a smudge round the eyes and up the brow.
		face = np.isin(region, ["head", "muzzle"])
		front = y + 0.35 * np.clip(z - 3.55, -0.1, 0.4) - 0.25 * np.clip(ax - 0.2, 0, 0.3)
		dark = smoothstep(2.82, 3.08, front)
		if "cheeks" in C:
			side = soft((0.33, 2.95, 3.5), (0.22, 0.34, 0.2), 0.35) + soft((-0.33, 2.95, 3.5), (0.22, 0.34, 0.2), 0.35)
			col = mix(col, C["pale"], 0.95 * np.minimum(side, 1) * face)
			dark = smoothstep(3.02, 3.2, y + 0.5 * np.clip(z - 3.6, 0, 0.3))
		col = mix(col, C["muzzle"], dark * face)
		for e in self.eyes.values():
			col = mix(col, C["muzzle"], 0.5 * soft(e["c"], (0.19, 0.2, 0.17), 0.45) * face)
		# Ears: a dark back, soft pink inside with a coat-coloured rim.
		ear = region == "ear"
		inside = np.zeros(len(P))
		for sx in (-1, 1):
			q = (P - np.array([sx * 0.46, 2.26, 4.3])) @ rot_y(sx * 24)
			inside = np.maximum(inside, smoothstep(1.12, 0.85, np.hypot(q[:, 0] / 0.185, (q[:, 2] - 0.0) / 0.26)))
		ec = mix(mix(np.tile(C["ear"], (len(P), 1)), C["coat"], 0.6 * smoothstep(0.0, 0.5, N[:, 1])), C["inner"], inside * smoothstep(0.2, 0.5, N[:, 1]))
		col = np.where(ear[:, None], ec, col)
		shade = 0.94 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Nose with nostrils.
		col = mix(col, rgb(42, 34, 38), (region == "nose") * smoothstep(3.36, 3.4, y))
		for sx in (-1, 1):
			col = mix(col, rgb(16, 12, 15), soft((sx * 0.078, 3.49, 3.66), (0.034, 0.05, 0.026)) * (region == "nose"))
		# Inside the mouth: a dark lip line, a deep red palate and a pink tongue.
		inn = (y > 2.7) & (np.abs(z - lip_z(y)) < 0.09) & face
		if inn.any():
			depth = -self.solid(P[inn])
			c = mix(col[inn], rgb(40, 26, 30), smoothstep(0.004, 0.02, depth))
			c = mix(c, rgb(126, 48, 54), smoothstep(0.035, 0.08, depth))
			tongue = smoothstep(0.13, 0.1, ax[inn]) * (nz[inn] > 0.3) * smoothstep(3.3, 3.24, y[inn]) * smoothstep(0.03, 0.06, depth)
			col[inn] = mix(c, rgb(232, 122, 128), tongue)
		corner = smoothstep(0.022, 0.008, np.abs(z - lip_z(y))) * smoothstep(2.62, 2.72, y) * smoothstep(2.95, 2.85, y) * smoothstep(0.1, 0.2, ax)
		col = mix(col, rgb(40, 26, 30), 0.85 * corner * face)
		# Toes.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 1):
				gap = smoothstep(0.02, 0.008, np.abs(ax - LEG_X - i * 0.065)) * smoothstep(g + 0.2, g + 0.27, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.24))
		return col

	def eye_look(self, variant):
		iris = dict(Spotted=rgb(112, 70, 38), Striped=rgb(120, 84, 44), Brown=rgb(140, 90, 40), Ginger=rgb(104, 60, 34))[variant]
		return dict(super().eye_look(variant), iris=iris, pupil=26)

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		z = lambda n, ph: s(n, ph) - math.sin(TAU * ph)  # starts at 0: the standing pose
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(*rots):
			for i, R in enumerate(rots):
				b[f"Tail{i + 1}"] = (R, None)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip == "Idle":
			br = s(3)
			tilt = spline(f, [(0, 0), (6, 0), (15, 1), (26, 1), (34, 0), (72, 0)])
			gig = spline(f, [(0, 0), (36, 0), (42, 1), (60, 1), (67, 0), (72, 0)])
			sh = math.sin(TAU * (f - 36) / 6) * gig  # the shoulders shake
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.5 * br - 2 * gig + 1.0 * sh), v(0, 0, 0.012 * br + 0.035 * sh - 0.02 * gig))
			b["Neck"] = (Rz(5 * tilt) @ Rx(1.2 * br - 5 * tilt + 7 * gig + 1.1 * sh), None)
			b["Head"] = (Rz(5 * tilt) @ Ry(17 * tilt - 4 * gig) @ Rx(6 * gig + 1.8 * sh), None)
			b["Jaw"] = (Rx(-3 * tilt - 15 * gig + 6 * sh), None)
			flick = pulse(t, 0.3, 0.05)
			ears(Rz(16 * flick) @ Rx(10 * flick + 14 * gig), Rx(14 * gig - 6 * tilt))
			tail(Rz(9 * s(1)) @ Rx(-10 * gig), Rz(9 * z(1, -0.12)) @ Rx(-6 * gig), Rz(9 * z(1, -0.22)))
		elif clip == "Walk":
			b["Hips"] = (Rz(3.5 * s(1, 0.05)) @ Ry(3.5 * s(1)), v(0, 0, -0.1 + 0.035 * s(2, 0.1)))
			b["Spine"] = (Rz(-3.5 * s(1, 0.05)) @ Ry(-2 * s(1)), None)
			b["Chest"] = (Rz(-3 * s(1, 0.1)) @ Ry(-3.5 * s(1, 0.25)) @ Rx(-2 + 1.2 * s(2, 0.3)), v(0, 0, 0.03 * s(2, 0.35)))
			b["Neck"] = (Rz(4 * s(1, 0.1)) @ Rx(-25 + 5 * s(2, 0.15)), None)
			b["Head"] = (Rz(2.5 * s(1, 0.05)) @ Ry(3 * s(1, 0.2)) @ Rx(14 - 3.5 * s(2, 0.08)), None)
			b["Jaw"] = (Rx(-4 - 2 * s(2)), None)
			ears(Rx(6 + 6 * s(2, 0.3)))
			tail(Rz(10 * s(1, 0.4)) @ Rx(-3), Rz(11 * s(1, 0.27)), Rz(13 * s(1, 0.14)))
		elif clip in ("Run", "Flee"):
			fast = clip == "Flee"
			A = 0.85 if fast else 0.66
			b["Hips"] = (Ry(3 * s(1, 0.1)) @ Rx(A * 9 * c(0.28)), v(0, 0, -0.18 + 0.16 * A * math.cos(TAU * (t - 0.42) * 2)))
			b["Spine"] = (Rx(A * -8 * c(0.02)), None)
			b["Chest"] = (Ry(-4 * s(1, 0.2)) @ Rx(A * -7 * c(0.02)), None)
			b["Neck"] = (Rx((-22 if fast else -14) + A * 8 * c(0.08)), None)
			b["Head"] = (Rx((17 if fast else 10) + A * 6 * c(0.16)), None)
			b["Jaw"] = (Rx(-15 - 5 * c(0.3) if fast else -8 - 4 * c(0.3)), None)
			ears(Rx(44 + 6 * s(2)) if fast else Rx(16 + 9 * c(0.4)))
			lift = -48 if fast else -30
			tail(Rx(lift - 9 * c(0.3)), Rx(-14 - 11 * c(0.42)), Rx(-6 - 12 * c(0.55)))
		elif clip == "Graze":
			# Sniffs along the ground, then sets a paw's weight and gnaws with short tugs.
			gn = smoothstep(0.42, 0.5, t) * smoothstep(0.96, 0.88, t)
			sn = 1 - gn
			tug = pulse(t * 5 % 1.0, 0.5, 0.35) * gn
			b["Hips"] = (Rx(-3), v(0, 0, -0.1))
			b["Spine"] = (Rx(-6 + 0.6 * s(3)), None)
			b["Chest"] = (Rz(2 * s(1)) @ Rx(-11 + 0.6 * s(3)), v(0, 0, -0.3))
			b["Neck"] = (Rz(8 * s(1) * sn + 2 * s(5) * gn) @ Rx(-63 + 1.5 * s(4) * sn + 5 * tug), None)
			b["Head"] = (Rz(8 * s(1, 0.1) * sn) @ Ry(13 * gn * math.sin(TAU * t * 2.5)) @ Rx(20 + 2 * s(12) * sn - 3 * gn + 5 * tug), None)
			b["Jaw"] = (Rx(-2 * sn - gn * (8 + 7 * s(10))), None)
			ears(Rx(-4 - 14 * pulse(t, 0.3, 0.05) + 10 * gn), Rx(-4 - 14 * pulse(t, 0.75, 0.05) + 10 * gn))
			tail(Rz(8 * s(2)), Rz(10 * s(2, -0.12)), Rz(12 * s(2, -0.24)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.18), (6, -0.36), (8, -0.12), (11, 0.55), (13.5, 0.7), (16, 0.42), (18, -0.02), (20, -0.26), (24, -0.12), (29, -0.03), (33, 0))
			back = q((0, 0), (5, -0.16), (9, -0.1), (20, -0.08), (33, 0))
			cack = q((0, 0), (9, 0), (12, 1), (26, 1), (31, 0), (33, 0))
			ha = math.sin(TAU * f / 4) * cack
			b["Hips"] = (Rx(q((0, 0), (5, 4), (9, 12), (13, 7), (18, -2), (22, 4), (28, 1), (33, 0))), v(0, back, rise))
			arch = q((0, 0), (5, -3), (9, 5), (13, -5), (18, -3), (22, -5), (28, -1), (33, 0))
			b["Spine"], b["Chest"] = (Rx(arch), None), (Rx(arch + 1.5 * ha), v(0, 0, 0.03 * ha))
			b["Neck"] = (Rx(q((0, 0), (4, 13), (8, -4), (13, 8), (19, -8), (23, 9), (28, 5), (33, 0)) + 2 * ha), None)
			b["Head"] = (Ry(q((0, 0), (15, 0), (20, 9), (26, -7), (33, 0))) @ Rx(q((0, 0), (4, 6), (9, 4), (14, 15), (20, 12), (26, 15), (33, 0)) + 4 * ha), None)
			b["Jaw"] = (Rx(q((0, 0), (4, -4), (8, -14), (11, -27), (26, -24), (31, -3), (33, 0)) + 7 * ha), None)
			ears(Rx(q((0, 0), (3, -8), (8, 38), (25, 34), (33, 0))))
			puff = q((0, 0), (5, 12), (11, 62), (18, 44), (24, 48), (29, 12), (33, 0))
			tail(Rx(-1.2 * puff), Rx(-0.5 * puff), Rx(0.1 * puff) @ Rz(q((0, 0), (17, 0), (20, 20), (23, -20), (26, 12), (33, 0))))
		elif clip == "Struggle":
			up = 11 + 11 * s(2, -0.1)
			tw = 9 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.7), v(0.05 * s(1), -0.14, -0.16 + 0.05 * s(2)))
			b["Spine"] = (Rz(-1.1 * tw) @ Ry(5 * s(1, 0.1)) @ Rx(up * 0.3), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(8 * s(1, 0.15)) @ Rx(up * 0.2), None)
			b["Neck"] = (Rz(27 * s(1, 0.32)) @ Rx(-8 + 9 * s(2, 0.3)), None)
			b["Head"] = (Rz(22 * s(1, 0.22)) @ Ry(-16 * s(1, 0.22)) @ Rx(4 + 10 * s(2, 0.45)), None)
			b["Jaw"] = (Rx(-15 - 14 * s(4)), None)
			ears(Rx(38 + 8 * s(3)))
			tail(Rz(20 * s(2)) @ Rx(-24), Rz(22 * s(2, -0.12)) @ Rx(-8), Rz(26 * s(2, -0.24)))
		elif clip == "Exhausted":
			br = s(6) + 0.15 * s(12)
			sway = s(1)
			b["Hips"] = (Ry(2 * sway) @ Rx(1), v(0.04 * sway, 0, -0.2 + 0.015 * br))
			b["Spine"] = (Rx(-3 + 1.5 * br), v(0, 0, 0.025 * br))
			b["Chest"] = (Rx(-4 + 1.4 * br), v(0, 0, -0.12 + 0.03 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-44 + 3 * s(6, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(4 * sway) @ Rx(17 + 3 * s(6, -0.2)), None)
			b["Jaw"] = (Rx(-21 - 5 * s(6, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-16), Rx(20 + 3 * br) @ Ry(16))
			tail(Rx(10 + 2 * sway), Rz(4 * sway) @ Rx(3), Rz(6 * s(1, -0.1)))
		R, tr = b.get("Jaw", (Rx(0), None))
		b["Jaw"] = (Rx(4) @ R, tr)  # the jaw is modelled a little open; this closes the lips
		return b

	def leg_target(self, clip, t, f, key, leg, P):
		front = leg["front"]
		if clip == "Startle":
			air = spline(f, [(0, 0), (8, 0), (12, 1), (15, 1), (18, 0), (33, 0)])
			return self.air_follow(P, leg, dy=(0.14 if front else -0.12) * air, dz=0.08 * air, pitch=-34 if front else -30, blend=0.2)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.1 if key == "FL" else 0.4)))
			return self.air_follow(P, leg, dy=0.22 * w, dz=0.28 * w, pitch=-30, blend=0.15)
		return None

	# -- pictures --
	def view(self, name):
		"""A little more headroom than usual: it rears and hops."""
		self.HI = (*Hyena.HI[:2], 6.1)
		cam = super().view(name)
		del self.HI
		return cam

	def sheet(self, shots, w, h, cols, out, poser):
		def pose(clip, f):
			if clip == "Squint":  # it keys only the lids: put the rest of the body back first
				poser("Idle", 0)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, pose)

	def load(self, path, loc, yaw):
		if yaw:  # the lineup: show their faces, and keep all four in the frame
			loc, yaw = (loc[0] * 0.94 - 1.3, *loc[1:]), -122
		return super().load(path, loc, yaw)


if __name__ == "__main__":
	main(Hyena)
