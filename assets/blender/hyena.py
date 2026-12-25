"""Farmerville hyena generator (Blender 5.x, run as a Python module).

    python assets/blender/hyena.py --preview     # options in zone8_common.py

One mesh, rig and set of clips; four coats: Spotted, Striped, Brown, Ginger. The jaw is cut free of the muzzle by a
real slit, so the mouth opens on a painted palate and tongue when it giggles, cackles, snaps and pants. The coat is real
tufts of fur (fur_tufts.py), and the mane is slim curved bristles (Hyena.bristles). The back legs stay long and nearly
straight, standing and moving (Hyena.gait_target).

An adult, built to ratios measured on side-on photos, as shares of the shoulder height (3.75 studs with the mane):
head length 0.34, head width 0.26, neck depth 0.31, chest depth 0.52, belly depth 0.48, front leg up to the chest 0.47,
hips 0.84, chest to rump 0.97, ear height 0.15. The muzzle in front of the eye is 0.47 of the head length.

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
from zone6_common import (Part, Rx, Ry, Rz, _len, chain_w, const_w, fur_strands, mix, noise3, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402
	sd_ellipsoid, sd_polyline, sd_roundcone, seg_t, smin, smoothstep, spline)
import fur_tufts  # noqa: E402
from zone8_common import SIDES, TAU, Zone8Animal, main  # noqa: E402

LEG_X = 0.34
FRONT = dict(top=(1.06, 2.62), joint=(0.74, 1.84), foot=(0.93, 0.42), ground=1.03)
BACK = dict(top=(-1.28, 2.42), joint=(-1.7, 0.94), foot=(-1.57, 0.38), ground=-1.45)  # nearly straight, the hock only a little behind
TAIL = [(-1.62, 2.82, 0.1), (-1.93, 2.62, 0.1), (-2.1, 2.26, 0.13), (-2.18, 1.9, 0.165), (-2.17, 1.52, 0.165), (-2.13, 1.2, 0.11), (-2.1, 0.96, 0.035)]
TAIL_S = (0.0, 0.33, 0.66, 1.0)
NECK_A, NECK_B = (0, 0.95, 2.76), (0, 2.22, 3.48)
EAR = np.array([0.385, 2.4, 3.98])  # middle of the right ear
LIFT = 0.21
SLIT = 0.018  # half the gap between the lips


def gait(speed, frames, duty, **kw):
	return dict(duty=duty, exc=speed * duty * frames / 24, **kw)


def lip_z(y):
	"""Height of the mouth line; almost level, as in a closed adult mouth."""
	return 3.3 + 0.05 * np.clip(3.4 - y, 0, 0.6)


def unlift(P, up=-1):
	"""The head is drawn low, level with the shoulders; the neck then carries it LIFT higher. From the finished shape
	to the drawing, or the other way with up=1."""
	P = np.array(P, float)
	P[..., 2] += up * LIFT * smoothstep(1.2, 2.3, P[..., 1]) * smoothstep(1.2, 1.8, P[..., 2])
	return P


def lift(p):
	return tuple(float(v) for v in unlift(p, 1))


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.35 - y) / 0.8, 0, 1)
	wc = np.clip((y - 0.1) / 0.75, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = np.clip(1 - t / 0.55, 0, 1)
	wh = np.clip((t - 0.68) / 0.32, 0, 1) * 0.65
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


def crest_w(P):
	"""The mane follows whatever skin it grows from."""
	b = smoothstep(0.85, 1.25, P[:, 1])
	h = smoothstep(2.1, 2.4, P[:, 1])
	out = {k: w * (1 - b) for k, w in torso_w(P).items()}
	for k, w in neck_w(P).items():
		out[k] = out.get(k, 0) + w * b * (1 - h)
	out["Head"] = out["Head"] + b * h
	return out


def head_w(P):
	j = smoothstep(0.015, -0.015, P[:, 2] - lip_z(P[:, 1])) * smoothstep(2.58, 2.86, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


class Hyena(Zone8Animal):
	SPECIES = "Hyena"
	VARIANTS = ["Spotted", "Striped", "Brown", "Ginger"]
	VOXEL = 0.024
	TRIS = 3300
	MAX_TRIS = 9000  # with the fur
	TEX_RES = 1024
	MAX_KB = 2560
	LO, HI = (-0.95, -2.6, -0.06), (0.95, 3.85, 4.7)
	SIZE = ((1.2, 1.7), (5.2, 6.2), (4.4, 5.0))
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": gait(2.6, 24, 0.62, lift=0.3, flex=45, phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}),
		"Run": gait(13, 13, 0.34, lift=0.5, flex=75, phase={"BL": 0.0, "BR": 0.15, "FL": 0.45, "FR": 0.6}),
		"Flee": gait(19, 11, 0.29, lift=0.62, flex=90, phase={"BL": 0.0, "BR": 0.08, "FL": 0.46, "FR": 0.55}),
	}
	TOE, HEEL, SHIFT_MAX, SOLE = 0.3, -0.18, 0.22, 0.42
	IRIS = 36
	EYE = dict(r=0.066, sink=0.5, origin=lift((0.06, 2.76, 3.74)), aim=(0.62, 0.78, 0.0), gaze=(0.6, 0.8, 0.03))
	LID = dict(open=38, low=-39, close=43, low_close=14, angry=26)
	LID_KIT = dict(angry=10, rise=0.12)  # the real lids rest in the head; LID open/low is the outline of the eye (already slanted)
	NECK = dict(at=lift((0, 2.0, 3.36)), axis=(0, 0.82, 0.57), reach=1.4)
	SNOUT_Y, SNOUT_MAX = 3.2, 0.35
	HEAD_LOOK = (0, -0.3, -0.05, 1.7)

	def make_eye(self, sx):
		"""The lids slant down a little towards the nose."""
		e = super().make_eye(sx)
		a = sx * math.radians(10)
		u, s = e["u"], e["s"]
		e["s"], e["u"] = s * math.cos(a) + u * math.sin(a), u * math.cos(a) - s * math.sin(a)
		return e

	# -- anatomy --
	def tail(self):
		n = np.arange(len(TAIL))
		out = np.array([[0] + [spline(v, list(zip(n, (p[i] for p in TAIL)))) for i in (0, 1, 2)] for v in np.linspace(0, len(TAIL) - 1, 18)])
		pts = out[:, :3]
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		return pts, out[:, 3], L / L[-1]

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(float(np.interp(s, S, pts[:, i])) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.25, 2.6), (0, -0.4, 2.7), "Root"),
			"Spine": ((0, -0.4, 2.7), (0, 0.45, 2.78), "Hips"),
			"Chest": ((0, 0.45, 2.78), (0, 1.1, 2.84), "Spine"),
			"Neck": ((0, 1.1, 2.84), lift((0, 2.2, 3.47)), "Chest"),
			"Head": (lift((0, 2.2, 3.47)), lift((0, 3.3, 3.5)), "Neck"),
			"Jaw": (lift((0, 2.6, 3.34)), lift((0, 3.3, 3.2)), "Head"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = (lift((sx * 0.28, 2.42, 3.86)), lift((sx * 0.42, 2.38, 4.25)), "Head")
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
			out.append(Part(name, lambda P: sdf(unlift(P)), k, lambda P: bones(unlift(P)), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2, sx=1.0):
			q = np.array([sx, 1, 1])
			return lambda P: sd_roundcone(P / q, np.array(a) / q, np.array(b) / q, r1, r2) * min(sx, 1.0)
		# High shoulders with the blades showing, a deep narrow chest, and a back that falls away to lean hips.
		add("barrel", cone((0, -1.2, 2.7), (0, 0.6, 2.76), 0.43, 0.64, 0.82), 0, torso_w, "torso")
		add("chest", ell((0, 0.78, 2.56), (0.49, 0.84, 0.78), rot_x(-6)), 0.3, torso_w, "torso")
		add("belly", ell((0, -0.38, 2.27), (0.5, 1.08, 0.72), rot_x(3)), 0.3, torso_w, "torso")
		add("rump", ell((0, -1.38, 2.58), (0.4, 0.5, 0.47), rot_x(-20)), 0.25, torso_w, "torso")
		for s, sx in SIDES.items():
			fore = (lambda s: lambda P: {"Chest": np.full(len(P), 0.7), f"LegF{s}_Upper": np.full(len(P), 0.3)})(s)
			add("blade" + s, ell((sx * 0.19, 0.84, 3.2), (0.13, 0.32, 0.38), rot_x(-20)), 0.1, fore, "torso")
			add("shoulder" + s, ell((sx * 0.34, 0.98, 2.46), (0.22, 0.4, 0.68), rot_x(-16)), 0.12, fore, "torso")
			thigh = (lambda s: lambda P: (lambda w: {"Hips": 1 - w, f"LegB{s}_Upper": w})(0.2 + 0.65 * smoothstep(2.4, 1.7, P[:, 2])))(s)
			add("haunch" + s, ell((sx * 0.29, -1.34, 2.3), (0.23, 0.52, 0.7), rot_x(10)), 0.13, thigh, "torso")
			add("knee" + s, ell((sx * 0.35, -1.06, 1.86), (0.165, 0.25, 0.34), rot_x(22)), 0.22, thigh, "leg")
			add("calf" + s, cone((sx * 0.35, -1.17, 1.76), (sx * LEG_X, -1.64, 1.02), 0.22, 0.125), 0.12, thigh, "leg")
		add("neck", cone(NECK_A, NECK_B, 0.66, 0.475, 0.82), 0.28, neck_w, "torso")
		# A long low skull on strong jaw muscles, and a deep blunt muzzle.
		add("skull", ell((0, 2.56, 3.67), (0.375, 0.45, 0.31), rot_x(-6)), 0.14, head_w, "head")
		for s, sx in SIDES.items():
			add("cheek" + s, ell((sx * 0.25, 2.58, 3.49), (0.21, 0.34, 0.27)), 0.14, head_w, "head")
		add("bridge", cone((0, 2.84, 3.66), (0, 3.34, 3.54), 0.185, 0.135), 0.1, head_w, "head")
		add("muzzle", cone((0, 2.78, 3.5), (0, 3.29, 3.44), 0.27, 0.2, 1.0), 0.12, head_w, "muzzle")
		add("jaw", cone((0, 2.6, 3.28), (0, 3.25, 3.22), 0.21, 0.125, 1.12), 0.08, head_w, "muzzle")
		add("nose", ell((0, 3.47, 3.535), (0.112, 0.075, 0.085), rot_x(-10)), 0.03, const_w(Head=1), "nose")
		for s, sx in SIDES.items():
			add("brow" + s, cone((sx * 0.16, 2.95, 3.77), (sx * 0.29, 2.76, 3.81), 0.065, 0.055), 0.1, const_w(Head=1), "head")
		for s, sx in SIDES.items():  # round cupped ears, set wide
			a, b = (sx * 0.28, 2.42, 3.86), (sx * 0.38, 2.4, 4.12)
			c = EAR * (sx, 1, 1)
			turn = self.ear_turn(sx)
			hollow = c + turn @ np.array([0, 0.105, 0.0])

			def cup(P, c, t, r, flat):
				"""A round cone pressed flat: broad at the base, a blunt tip."""
				q = (P - c) @ t / (1, flat, 1)
				return sd_roundcone(q, np.array([0, 0, -0.09]), np.array([0, 0, 0.17]), r + 0.03, r - 0.03) * flat
			add("ear" + s, (lambda c, h, t: lambda P: np.maximum(cup(P, c, t, 0.162, 0.52), -cup(P, h, t, 0.126, 0.8)))(c, hollow, turn), 0.05,
				(lambda a, b, n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.0, 0.45, seg_t(P, a, b))))(a, b, "Ear" + s), "ear")
			# Longer hair where the cheek meets the neck.
			add("ruff" + s, cone((sx * 0.31, 2.4, 3.5), (sx * 0.33, 2.16, 3.3), 0.17, 0.1), 0.14, const_w(Head=1), "torso")
		body = list(out)

		def top(y):
			"""Height of the skin on the middle line."""
			z = lift((0, y, 3.5))[2] - 3.5 + np.linspace(4.6, 2.6, 400)
			P = np.stack([0 * z, 0 * z + y, z], 1)
			d = None
			for p in body:
				d = p.sdf(P) if d is None else smin(d, p.sdf(P), p.k)
			return float(unlift((0, y, z[np.argmax(d < 0)]))[2])
		# The bristly crest: tufts that lean back, longest over the neck and the shoulders.
		rng = random.Random(4)
		ys = np.linspace(2.62, -0.7, 25)
		line = [top(y) for y in ys]
		for i, y in enumerate(ys):
			size = spline(y, [(-0.8, 0.12), (0.0, 0.6), (0.7, 0.95), (1.5, 1.1), (2.1, 1.0), (2.7, 0.55)]) * rng.uniform(0.85, 1.15)
			back = y - 0.4 * size
			z1 = float(np.interp(back, ys[::-1], line[::-1])) + rng.uniform(0.03, 0.07) * size
			x = 0.045 * (-1) ** i
			add(f"crest{i}", cone((x, y + 0.03, line[i] - 0.06), (x * 1.3, back, z1), 0.125 * (0.55 + 0.45 * size), 0.03, 0.8), 0.11, crest_w, "crest")
		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.12, b + 0.12, s) for b in TAIL_S[1:3]]
			wh = 0.6 * np.clip(1 - s / 0.12, 0, 1)
			return {"Hips": wh, "Tail1": 1 - c[0] - wh, "Tail2": c[0] - c[1], "Tail3": c[1]}
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.08, tail_w, "tail")
		for i, (y, z, dy, dz) in enumerate(((-2.24, 1.9, -0.13, -0.28), (-2.24, 1.55, -0.12, -0.3), (-2.08, 1.62, 0.1, -0.3), (-2.18, 1.28, -0.08, -0.26))):
			add(f"wisp{i}", cone((0, y, z), (0.02 * (-1) ** i, y + dy, z + dz), 0.1, 0.012), 0.05, tail_w, "tail")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.28, 0.23, 0.13)), ("B", BACK, "Hips", (0.26, 0.125, 0.125))):
			for s, sx in SIDES.items():
				x, n = sx * LEG_X, f"Leg{fb}{s}_"
				a, b, c = (x, *L["top"]), (x, *L["joint"]), (x, *L["foot"])

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.8 * np.clip(1 - t / 0.5, 0, 1)
					wl = 0.5 * np.clip((t - 0.78) / 0.22, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r[0], r[1], 0.88), 0.14, upper_w, "leg")
				low_w = chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.2, bottom=0.14 if fb == "F" else 0.25)
				if fb == "F":  # muscle at the top of the forearm, a knobbly wrist, the tendon behind it, and the elbow
					add("lower" + fb + s, cone(b, (x, 0.9, 0.78), 0.225, 0.135, 0.86), 0.06, low_w, "leg")
					add("cannon" + s, cone((x, 0.9, 0.8), (x, 0.95, 0.3), 0.14, 0.135, 0.9), 0.04, low_w, "leg")
					add("wrist" + s, ell((x, 0.945, 0.7), (0.145, 0.145, 0.15)), 0.05, low_w, "leg")
					add("tendon" + s, cone((x, 0.68, 1.5), (x, 0.8, 0.55), 0.08, 0.065), 0.05, low_w, "leg")
					add("elbow" + s, cone((x, 0.64, 1.96), (x, 0.5, 1.7), 0.15, 0.06), 0.09, upper_w, "leg")
				else:  # the hock and the tendon that runs down from its point
					add("lower" + fb + s, cone(b, (x, -1.54, 0.26), 0.135, 0.13, 0.92), 0.05, low_w, "leg")
					add("hock" + s, ell((x, -1.77, 0.99), (0.085, 0.085, 0.13), rot_x(-12)), 0.07, low_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.48, 0.32, P[:, 2])))(n)
				g = L["ground"]
				add("paw" + fb + s, ell((x, g + 0.03, 0.12), (0.165, 0.27, 0.15), rot_x(-8)), 0.09, w, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):
					add(f"toe{fb}{s}{i}", ell((x + i * 0.082, g + 0.25 - 0.045 * abs(i), 0.105), (0.052, 0.115, 0.105)), 0.025, w, "paw")
		return out

	@staticmethod
	def ear_turn(sx):
		"""Leaning out, and open to the front and a little to the side."""
		return rot_z(-sx * 22) @ rot_y(sx * 26) @ rot_x(-6)

	def solid(self, P):
		return super().sdf(P)

	def sdf(self, P):
		d = self.solid(P)
		P = unlift(P)
		near = (P[:, 1] > 2.6) & (P[:, 2] > 2.9) & (P[:, 2] < 3.8)
		if near.any():
			q = P[near]
			gap = SLIT * smoothstep(2.88, 2.98, q[:, 1]) - np.abs(q[:, 2] - lip_z(q[:, 1]))
			gap = np.minimum(gap, q[:, 1] - 2.88)
			d[near] = np.maximum(d[near], gap)
		return d

	def uv_scale(self, c):
		return 1.75 if c[1] > 2.3 and c[2] > 3.0 else 1.0

	def unwrap(self, ob):
		"""The tail hangs right behind the thighs, and the palate lies over the chin: unwrapped with them, they would share
		the same texels."""
		me = ob.data
		tail = np.array([self.kind[p.vertices[0]] == 0 for p in me.polygons]) & (self.regions(np.array([p.center[:] for p in me.polygons])) == "tail")
		C, N = unlift([p.center[:] for p in me.polygons]), np.array([p.normal[:] for p in me.polygons])
		mouth = np.array([self.kind[p.vertices[0]] == 0 for p in me.polygons]) & (C[:, 1] > 2.86) & (np.abs(C[:, 2] - lip_z(C[:, 1])) < 0.05) & (np.abs(N[:, 2]) > 0.5)
		rest = ~tail & ~mouth
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for part in (rest, tail, mouth):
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
		fix = math.sqrt(size(rest) / size(tail))  # each unwrap filled the whole square
		fix_mouth = math.sqrt(size(rest) / size(mouth))
		for p, t, o in zip(me.polygons, tail, mouth):
			k = self.kind[p.vertices[0]]
			s = 3.0 if k == 1 else 1.8 if k else fix if t else fix_mouth if o else self.uv_scale(np.array(p.center[:]))
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- coat --
	COATS = {
		"Spotted": dict(coat=rgb(184, 154, 122), back=rgb(158, 124, 88), pale=rgb(208, 190, 164), mark=rgb(56, 42, 36), sock=rgb(98, 76, 62), muzzle=rgb(74, 62, 57), brow=rgb(164, 124, 84),
			crest=rgb(176, 128, 80), root=rgb(112, 78, 52), tail=rgb(44, 34, 32), ear=rgb(110, 86, 68), inner=rgb(196, 170, 146), iris=rgb(58, 34, 24), spots=1.0, size=1.0),
		"Striped": dict(coat=rgb(184, 163, 130), back=rgb(160, 138, 106), pale=rgb(200, 182, 150), mark=rgb(44, 37, 36), sock=rgb(120, 106, 90), muzzle=rgb(72, 64, 64), brow=rgb(186, 164, 124),
			crest=rgb(212, 192, 154), root=rgb(136, 116, 90), tail=rgb(86, 74, 66), ear=rgb(92, 80, 74), inner=rgb(176, 134, 110), iris=rgb(70, 42, 26), stripes=1.0, throat=1.0),
		"Brown": dict(coat=rgb(88, 60, 45), back=rgb(66, 44, 35), pale=rgb(112, 80, 58), mark=rgb(44, 30, 27), sock=rgb(150, 122, 92), muzzle=rgb(66, 54, 50), brow=rgb(112, 84, 62),
			crest=rgb(206, 174, 126), root=rgb(134, 100, 68), tail=rgb(42, 30, 27), ear=rgb(70, 52, 45), inner=rgb(160, 116, 94), iris=rgb(92, 52, 26), mantle=rgb(202, 170, 124), bars=1.0),
		"Ginger": dict(coat=rgb(166, 108, 72), back=rgb(128, 76, 50), pale=rgb(232, 200, 160), mark=rgb(70, 34, 27), sock=rgb(124, 72, 48), muzzle=rgb(84, 70, 68), brow=rgb(170, 100, 58),
			crest=rgb(158, 84, 44), root=rgb(108, 50, 28), tail=rgb(58, 32, 28), ear=rgb(104, 72, 58), inner=rgb(206, 186, 166), iris=rgb(70, 36, 22), spots=0.92, size=1.1, cheeks=1.0),
	}

	def flow(self, P, region):
		"""The way the hair lies."""
		y, z = P[:, 1], P[:, 2]
		f = np.tile([0.0, -1.0, -0.4], (len(P), 1))
		f[:, 2] -= 0.9 * smoothstep(2.7, 2.0, z)
		neck = smoothstep(1.0, 1.7, y)[:, None]
		f = f * (1 - neck) + np.array([0.0, -0.8, -0.75]) * neck
		f[np.isin(region, ["leg", "paw"])] = (0, -0.15, -1)
		f[region == "crest"] = (0, -0.8, 0.75)
		f[region == "tail"] = (0, -0.1, -1)
		face = np.isin(region, ["head", "muzzle", "nose"])
		f[face] = (P - np.array([0, 3.55, 3.45]))[face]
		ear = region == "ear"
		f[ear] = (0.2, 0, 1)
		return f

	def coat_sites(self, P, N):
		"""Tufts all over the coat, shaggy on the neck, belly, rump and tail. The face, the ears and the lower legs stay
		smooth."""
		region = self.regions(P)
		open_skin = self.sdf(P + N * 0.06) > 0.025  # not down in a fold
		P = unlift(P)
		x, y, z = P.T
		body, leg, tail = np.isin(region, ["torso", "crest"]), (region == "leg") & (z > 1.2), region == "tail"
		cheek = (region == "head") & (y < 2.6 - 0.25 * smoothstep(3.55, 3.75, z))
		length = 0.26 + 0.08 * smoothstep(0.9, 1.6, y) - 0.1 * smoothstep(2.0, 2.5, y) + 0.05 * smoothstep(-0.9, -1.4, y) + 0.05 * (N[:, 2] < -0.3)
		length = np.where(leg, 0.13 + 0.1 * smoothstep(1.2, 2.1, z), length)
		length = np.where(cheek, 0.1 + 0.1 * smoothstep(2.6, 2.4, y), length)
		length = np.where(tail, 0.3 + 0.12 * smoothstep(2.3, 1.7, z), length)
		return (body | leg | tail | cheek) & open_skin & ~self.on_mane(P, N), length, self.flow(P, region)

	@staticmethod
	def on_mane(P, N):
		return (np.abs(P[:, 0]) < 0.17) & (N[:, 2] > 0.45) & (P[:, 1] > -0.7) & (P[:, 1] < 2.55) & (P[:, 2] > 2.6)

	def mane_sites(self, P, N):
		"""The bristly mane from the crown to the middle of the back, longest over the shoulders. It leans back and
		opens a little to both sides."""
		P = unlift(P)
		x, y = P[:, 0], P[:, 1]
		length = np.interp(y, (-0.7, -0.1, 0.7, 1.5, 2.1, 2.55), (0.24, 0.36, 0.5, 0.56, 0.46, 0.2))
		return self.on_mane(P, N), length, np.stack([1.8 * x, -np.ones(len(P)), 0 * y], 1)

	def rasterize(self, ob, res):
		"""The fur grows once the body has its UVs: the tufts take their colour from the skin they stand on."""
		uv = ob.data.uv_layers.active.data
		for c in uv:  # frees a strip along the top for the mane's own colours
			c.uv = c.uv * self.STRIP
		raster = super().rasterize(ob, res)
		body = self.kind == 0
		bare = len(body)
		me, root = fur_tufts.grow(ob.data, body, 900, self.coat_sites, gap=0.4, width=0.34, lift=0.27)
		body = np.concatenate([body, np.zeros(len(root) - bare, bool)])
		ob.data, root2 = self.bristles(me, body)
		self.roots = np.concatenate([root, root2[len(root):]])
		more = len(self.roots) - bare
		print(f"{self.SPECIES}: {(len(root) - bare) // 4} tufts of fur, {(len(root2) - len(root)) // 7} bristly locks in the mane")
		self.kind, self.side = np.append(self.kind, np.zeros(more, int)), np.append(self.side, np.full(more, ""))
		return raster

	STRIP = 0.965  # the body's share of the texture's height; the mane's colours lie above it
	MANE_CELLS = 16  # differently drawn locks in that strip

	def bristles(self, me, body):
		"""The mane: slim curved locks, three-sided, that rise from the skin and bend back over it."""
		rng = np.random.default_rng(5)
		S = fur_tufts.spread(me, body, 260, self.mane_sites, rng, 0.17)
		n = len(S["P"])
		one = lambda sd: rng.normal(0, sd, (n, 1))
		N, P = S["N"], S["P"]
		L = S["length"][:, None] * rng.uniform(0.7, 1.25, (n, 1))
		T = fur_tufts._unit(S["lie"] + rng.normal(0, 0.16, (n, 3)))
		T = fur_tufts._unit(T - (T * N).sum(1, keepdims=True) * N)
		up = np.radians(46 - 20 * smoothstep(2.1, 2.5, unlift(P)[:, 1])[:, None] + one(7))
		d1, d2 = (T * np.cos(a) + N * np.sin(a) for a in (up, up - np.radians(30)))
		B = np.cross(N, T)
		w = 0.085 * L ** 0.5 * rng.uniform(0.8, 1.25, (n, 1))
		over = N * np.cos(up) - T * np.sin(up)
		foot, mid = P - 0.03 * N, P + d1 * L * 0.5 + B * one(0.02)
		tip = mid + d2 * L * 0.55 + B * one(0.05)
		V = np.stack([foot - B * w, foot + over * w, foot + B * w, mid - B * w * 0.8, mid + over * w * 0.7, mid + B * w * 0.8, tip], 1)
		C = V[:, :6].mean(1, keepdims=True)
		soft = fur_tufts._unit(0.55 * N[:, None] + 0.45 * fur_tufts._unit(V - C))
		uvd = me.uv_layers.active.data
		polys = [tuple(p.vertices) for p in me.polygons]
		uvs = [tuple(uvd[i].uv) for p in me.polygons for i in p.loop_indices]
		normals = [tuple(c.vector) for c in me.corner_normals]
		base = len(me.vertices)
		faces = [f for i, j in ((0, 1), (1, 2), (2, 0)) for f in ((i, j, j + 3), (i, j + 3, i + 3), (i + 3, j + 3, 6))]
		cell = rng.integers(0, self.MANE_CELLS, n)
		across, along = (0.1, 0.5, 0.9, 0.15, 0.5, 0.85, 0.5), (0.04, 0.04, 0.04, 0.5, 0.5, 0.5, 0.96)
		for k in range(n):
			for f in faces:
				a, b, c = V[k, list(f)]
				if np.dot(np.cross(b - a, c - a), (a + b + c) / 3 - V[k, [0, 1, 2, 3, 4, 5]].mean(0)) < 0:
					f = f[::-1]
				polys.append(tuple(base + 7 * k + j for j in f))
				uvs += [((cell[k] + along[j]) / self.MANE_CELLS, self.STRIP + 0.004 + (0.996 - self.STRIP) * across[j]) for j in f]
				normals += [tuple(soft[k, j]) for j in f]
		new = bpy.data.meshes.new(me.name)
		new.from_pydata([v.co[:] for v in me.vertices] + V.reshape(-1, 3).tolist(), [], polys)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uvs, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(normals)
		return new, np.concatenate([np.zeros((base, 3)), np.repeat(P, 7, 0)])

	def paint_all(self, raster, variant):
		"""And the locks of the mane: dark at the root, light at the tip, with single hairs along them."""
		img = super().paint_all(raster, variant)
		C, res = self.COATS[variant], len(img)
		y0 = int(res * self.STRIP) + 1
		x, y = np.meshgrid((np.arange(res) + 0.5) / res * self.MANE_CELLS, np.arange(y0, res))
		cell, t = np.floor(x), x % 1.0
		q = (y - y0) * 0.9 * (1 - 0.3 * t) + cell * 1.7
		hair = 0.6 * np.sin(q + 0.8 * np.sin(4 * t + cell)) + 0.4 * np.sin(2.3 * q + cell)
		c = np.tile(C["root"] * 0.8, (*x.shape, 1))
		c = c + ((0.8 * C["crest"] + 0.2 * C["coat"]) * 1.04 - c) * smoothstep(0.0, 0.62, t + 0.08 * hair)[..., None]
		if "stripes" in C:  # black tips
			c = c + (C["mark"] - c) * (0.85 * smoothstep(0.55, 0.75, t + 0.08 * hair))[..., None]
		tone = np.random.default_rng(3).uniform(0.84, 1.1, self.MANE_CELLS)[cell.astype(int)]
		img[y0:] = np.clip(c * (tone * (1 + 0.12 * hair))[..., None], 0, 1)
		return img

	def skin(self, ob, arm):
		"""Each tuft moves with the skin at its root."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		me.vertices.foreach_set("co", self.roots.astype(np.float32).ravel())
		super().skin(ob, arm)
		me.vertices.foreach_set("co", co.ravel())
		me.update()

	def detail(self, P, N, region):
		"""Hair strands: fine and in clumps (both -1..1), and crease shading (0..1); the same for every coat."""
		if getattr(self, "_detail", (0,))[0] != len(P):
			f = self.flow(P, region)
			self._detail = len(P), fur_strands(P, N, f, 0.018, 0.16), fur_strands(P, N, f, 0.06, 0.45), self.occlusion(unlift(P, 1), N), f
		return self._detail[1:]

	def spots(self, P, region, f, ragged, scale):
		"""Dark spots of mixed sizes, a little drawn out along the hair, with furry edges, 0..1."""
		rng = random.Random(23)
		ok = np.nonzero(np.isin(region, ["torso", "leg"]) & (P[:, 2] > 0.95) & (P[:, 1] < 1.95))[0]
		d = f / _len(f)[:, None]
		C, D, R, A = np.empty((0, 3)), np.empty((0, 3)), [], []
		for i in rng.sample(list(ok), min(12000, len(ok))):
			p = P[i]
			r = rng.choice((0.05, 0.06, 0.07, 0.075, 0.085, 0.095)) * scale
			r *= 0.72 if region[i] == "leg" or p[2] < 1.9 else 0.8 if p[1] > 1.2 else 1.12 if p[1] < -0.7 else 1.0
			if len(C) and (_len(C - p) < (np.array(R) + r) * rng.uniform(1.25, 2.0) + 0.02).any():
				continue
			C, D, R, A = np.vstack([C, p]), np.vstack([D, d[i]]), R + [r], A + [rng.uniform(0, TAU)]
		R, A = np.array(R), np.array(A)
		depth = np.array([rng.uniform(0.7, 1.0) for _ in R])
		out = np.zeros(len(P))
		Q = P + 0.07 * (np.stack([noise3(P * 7 + o) for o in (0, 17, 41)], 1) - 0.5)
		for a in range(0, len(P), 8000):
			q = Q[a:a + 8000]
			v = q[:, None] - C[None]
			along = np.einsum("nki,ki->nk", v, D)
			e = np.sqrt(np.maximum(np.sum(v * v, 2) - along ** 2, 0) + (along / 1.45) ** 2) / R
			j = np.argmin(e, 1)
			out[a:a + 8000] = smoothstep(1.35, 0.7, e[np.arange(len(q)), j] + 0.3 * ragged[a:a + 8000]) * depth[j]
		y, z = P[:, 1], P[:, 2]
		# Along the spine they run together into long dark dashes.
		dash = smoothstep(0.1, 0.04, np.abs(np.abs(P[:, 0]) - 0.13 + 0.05 * np.sin(y * 5)) + 0.02 * ragged) * smoothstep(0.42, 0.52, noise3(P * [2, 3.1, 2] + 7)) * smoothstep(0.5, 0.0, y) * smoothstep(-1.8, -1.5, y) * (z > 2.8)
		out = np.maximum(out, 0.9 * dash)
		fade = smoothstep(1.9, 2.25, z)
		fade = np.where(region == "leg", smoothstep(0.8, 1.2, z), fade) * smoothstep(2.0, 1.7, y)
		return out * fade * np.isin(region, ["torso", "leg", "crest"])

	def bars(self, P, N, region, ragged):
		"""Dark bars round the legs."""
		y, z = P[:, 1], P[:, 2]
		w = z * 3.4 + 1.0 * (noise3(P * 3 + 9) - 0.5) + 0.35 * y + 0.1 * np.sign(P[:, 0])
		saw = np.abs(w % 1.0 - 0.5) * 2 + 0.1 * ragged
		return smoothstep(0.14, -0.1, saw - 0.3 * smoothstep(0.05, 0.5, np.abs(N[:, 0]))) * smoothstep(0.42, 0.55, z) * smoothstep(2.15, 1.95, z) * (region == "leg")

	def stripes(self, P, N, region, ragged):
		x, y, z = P.T
		side = np.tanh(x * 9)
		wob = noise3(P * 2.4 + 3) - 0.5
		w = y * 3.1 + 0.9 * wob + 0.12 * side - 0.35 * (z - 2.4) * smoothstep(0.3, 1.2, y) + 0.5 * (z - 2.4) * smoothstep(-0.6, -1.4, y)
		idx = np.floor(w)
		saw = np.abs(w - idx - 0.5) * 2 + 0.09 * ragged
		low = 2.08 + 0.14 * np.sin(idx * 2.6 + side)
		thick = (0.07 + 0.3 * smoothstep(0.3, 0.7, noise3(P * [3.3, 3.3, 2.2] + 20))) * smoothstep(low - 0.2, low + 0.4, z) * (1 - 0.45 * smoothstep(2.9, 3.25, z))
		body = smoothstep(0.12, -0.08, saw - thick) * smoothstep(low - 0.15, low + 0.1, z) * smoothstep(1.7, 1.4, y) * smoothstep(0.02, 0.1, thick)
		return np.where(region == "leg", np.maximum(self.bars(P, N, region, ragged), body * (z > 2.0)), np.where(region == "torso", body, 0.0))

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		finished, P = P, unlift(P)
		fine, clump, crease, f = self.detail(P, N, region)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		face = np.isin(region, ["head", "muzzle", "nose"])
		head = (face & (y > 2.62)) | (region == "ear")
		front = face | (np.isin(region, ["torso", "crest"]) & (y > 2.2))  # the face colours fade out over the neck, whatever part is on top
		rag = 0.6 * clump + 0.4 * fine
		soft = lambda c, r, e=0.3: smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)) + 0.12 * rag)
		both = lambda c, r, e=0.3: np.maximum(soft(c, r, e), soft((-c[0], *c[1:]), r, e))
		col = np.tile(C["coat"], (len(P), 1))
		# Broad patches of warmer and cooler hair, a deeper back and a paler underside.
		tint = smoothstep(0.3, 0.7, noise3(P * 1.7 + 30))[:, None]
		col = col * (0.95 + 0.1 * tint)
		col = mix(col, C["back"], 0.85 * smoothstep(2.6, 3.1, z + 0.1 * rag) * ~head)
		low = smoothstep(2.15, 1.75, z + 0.12 * rag) * (region == "torso")
		pale = 0.6 * low
		pale = np.maximum(pale, 0.8 * smoothstep(0.25, 0.7, N[:, 1] - 0.5 * nz + 0.15 * rag) * smoothstep(0.95, 1.4, y) * ~is_leg * ~head)
		pale = np.maximum(pale, 0.55 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x)))
		col = mix(col, C["pale"], pale)
		if "mantle" in C:  # a pale cape over the neck and shoulders
			m = smoothstep(0.35, 0.85, y - 0.3 * (z - 2.9) + 0.16 * rag) * smoothstep(2.2, 2.65, z + 0.16 * rag) * ~head
			m = np.maximum(m, both((0.36, 2.35, 3.5), (0.2, 0.26, 0.3), 0.5) * front)
			col = mix(col, C["mantle"], 0.92 * m)
		dark = np.zeros(len(P))
		if "spots" in C:
			dark = C["spots"] * self.spots(P, region, f, rag, C["size"]) * (1 - 0.35 * pale)
		if "stripes" in C:
			dark = 0.88 * self.stripes(P, N, region, rag)
		if "bars" in C:
			dark = 0.85 * self.bars(P, N, region, rag) * smoothstep(1.7, 1.3, z)
		# The belly is dark and shaggy between the legs.
		if "mantle" not in C:
			col = mix(col, C["sock"], 0.6 * smoothstep(2.15, 1.75, z + 0.14 * rag) * smoothstep(0.95, 0.5, np.abs(y + 0.25)) * (region == "torso"))
		# Legs darken towards the paws.
		col = mix(col, C["sock"], 0.85 * is_leg * smoothstep(1.45, 0.45, z + 0.15 * rag))
		col = mix(col, C["mark"], dark)
		col = mix(col, C["mark"], (0.75 if "bars" in C else 0.45) * smoothstep(0.36, 0.1, z) * is_leg)
		if "throat" in C:  # the striped hyena's black throat, up behind the cheeks
			t = smoothstep(0.62, 0.38, _len(P - (np.array([0, 1.35, 2.5]) + seg_t(P, (0, 1.35, 2.5), (0, 2.45, 3.08))[:, None] * np.array([0, 1.1, 0.58]))) + 0.06 * rag)
			col = mix(col, C["mark"], C["throat"] * t * ((region == "torso") | face) * smoothstep(0.35, -0.1, nz))
		# The mane melts into the coat: dark at the roots, light at the tips.
		near = lambda mane: np.min([q.sdf(finished) for q in self.PARTS if (q.region == "crest") == mane], 0)
		away = near(False)
		m = smoothstep(0.05, -0.05, near(True) - away + 0.03 * rag) * smoothstep(2.62, 2.3, y + 0.05 * rag)
		mane = np.maximum(m, 0.75 * smoothstep(0.3, 0.05, ax + 0.06 * rag) * smoothstep(0.1, 0.7, y) * smoothstep(0.35, 0.8, nz) * ~head)
		if "mantle" in C or "stripes" in C:
			mane = np.maximum(mane, 0.7 * smoothstep(0.55, 0.95, y + 0.15 * rag) * smoothstep(2.75, 3.15, z - 0.35 * np.clip(y - 1, 0, 2) + 0.14 * rag) * ~head)
		mane = mane * smoothstep(-0.9, -0.3, y)
		tuft = mix(np.tile(C["root"], (len(P), 1)), C["crest"], smoothstep(-0.35, 0.45, clump + 5 * np.clip(away - 0.03, 0, 1) + 0.25 + smoothstep(2.0, 2.4, y)))
		col = mix(col, tuft, mane * (1 - 0.75 * dark))
		if "stripes" in C:
			col = mix(col, C["mark"], 0.7 * m * smoothstep(0.1, 0.17, away + 0.02 * rag))
		# Tail: pale and dark hair mixed, then the dark tip.
		t = region == "tail"
		tc = mix(np.tile(C["coat"], (len(P), 1)), C["back"], 0.5 + 0.5 * clump)
		tc = mix(tc, C["tail"], smoothstep(2.0, 1.6, z + 0.16 * rag))
		col = np.where(t[:, None], tc, col)
		# Face: warm forehead, a dark blunt muzzle that runs up the nose to the eyes, greyer cheeks.
		fc = mix(np.tile(0.45 * C["pale"] + 0.5 * C["coat"], (len(P), 1)), C["brow"], smoothstep(3.55, 3.78, z + 0.06 * rag + 0.25 * np.clip(2.7 - y, 0, 0.4)))
		if "mantle" in C:
			fc = mix(np.tile(C["coat"], (len(P), 1)), C["brow"], smoothstep(3.5, 3.8, z + 0.06 * rag))
		w = front * smoothstep(2.26, 2.62, y + 0.1 * rag)
		if "throat" in C:
			w = w * smoothstep(3.02, 3.22, z + 0.05 * rag)
		col = mix(col, fc, w * (1 - (0.9 * m)))
		if "mantle" in C:
			col = mix(col, C["mantle"], 0.8 * both((0.4, 2.3, 3.45), (0.2, 0.2, 0.3), 0.5) * front)
		if "throat" in C:
			col = mix(col, C["mark"], 0.7 * both((0.43, 2.5, 3.2), (0.2, 0.07, 0.3), 0.6) * front)
		snout = smoothstep(2.9, 3.16, y + 0.05 * rag - 0.1 * np.clip(3.45 - z, 0, 0.3))
		blaze = smoothstep(0.15, 0.04, ax + 0.03 * rag) * smoothstep(2.78, 3.0, y)
		if "cheeks" in C:  # red hyenas keep a grey, grizzled muzzle under the dark bridge
			col = mix(col, mix(C["muzzle"], C["pale"], 0.3), 0.85 * snout * face)
			col = mix(col, C["muzzle"] * 0.62, 0.9 * np.maximum(blaze * smoothstep(3.5, 3.6, z), smoothstep(3.28, 3.42, y) * smoothstep(3.42, 3.5, z)) * face)
		else:
			col = mix(col, C["muzzle"], 0.95 * np.maximum(snout, 0.75 * blaze) * face)
		for e in self.eyes.values():
			c, sx = unlift(e["c"]), e["sx"]
			col = mix(col, C["muzzle"], 0.5 * soft(c + np.array([0, 0.03, -0.02]), (0.15, 0.16, 0.13), 0.5) * face)
			col = mix(col, C["muzzle"] * 0.4, soft(c, (0.1, 0.1, 0.088), 0.16) * face)
			tear = c + seg_t(P, c, c + np.array([-sx * 0.09, 0.17, -0.12]))[:, None] * np.array([-sx * 0.09, 0.17, -0.12])
			col = mix(col, C["muzzle"] * 0.45, 0.8 * smoothstep(0.06, 0.02, _len(P - tear)) * face)
			col = mix(col, C["pale"], 0.45 * soft(c + np.array([-sx * 0.02, -0.06, 0.15]), (0.09, 0.1, 0.045), 0.5) * face)
		# Ears: a dark back, pale hair inside round a dark hollow.
		ear = region == "ear"
		inside = np.zeros(len(P))
		deep = np.zeros(len(P))
		for sx in (-1, 1):
			q = (P - EAR * (sx, 1, 1)) @ self.ear_turn(sx)
			on = (x * sx > 0) * smoothstep(0.0, 0.03, q[:, 1] + 0.02)
			rr = np.hypot(q[:, 0] / (0.175 - 0.2 * np.clip(q[:, 2] + 0.05, 0, 0.3)), (q[:, 2] - 0.03) / 0.26)
			inside = np.maximum(inside, on * smoothstep(1.12, 0.92, rr + 0.05 * rag))
			deep = np.maximum(deep, on * smoothstep(0.95, 0.3, np.hypot(q[:, 0] / 0.13, (q[:, 2] + 0.06) / 0.17) + 0.15 * rag))
		ec = mix(np.tile(C["ear"], (len(P), 1)), C["coat"], 0.35 * smoothstep(-0.5, 0.5, rag))
		ec = mix(mix(ec, C["inner"], inside), C["ear"] * 0.55, 0.8 * deep)
		root = smoothstep(0.06, 0.01, np.min([q.sdf(finished) for q in self.PARTS if q.region != "ear"], 0))
		col = np.where(ear[:, None], mix(ec, mix(C["brow"], C["coat"], 0.5), root * (1 - inside)), col)
		# Light, hair and creases.
		nose = smoothstep(1.12, 0.96, _len((P - np.array([0, 3.48, 3.54])) / np.array([0.122, 0.11, 0.092]))) * face
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
		hair = 1 + (0.13 * fine + 0.17 * clump * ~face) * (1 - nose)
		col = col * (light * hair * (1 - (0.45 - 0.2 * ear) * crease))[:, None]
		# Nose with nostrils and the split under it.
		col = mix(col, rgb(34, 28, 31) * (1 + 0.5 * smoothstep(0.3, 0.9, nz))[:, None], nose)
		for sx in (-1, 1):
			col = mix(col, rgb(12, 9, 11), soft((sx * 0.062, 3.535, 3.525), (0.032, 0.05, 0.024)) * (region == "nose"))
		col = mix(col, C["muzzle"] * 0.35, smoothstep(0.014, 0.005, ax) * smoothstep(3.42, 3.46, y) * (z < 3.48) * (region == "muzzle"))
		# Inside the mouth: a dark lip line, a deep red palate and a pink tongue.
		inn = (y > 2.86) & (np.abs(z - lip_z(y)) < 0.07) & face
		if inn.any():
			depth = -self.solid(finished[inn])
			c = mix(col[inn], rgb(32, 22, 24), smoothstep(0.004, 0.018, depth))
			c = mix(c, rgb(120, 46, 50), smoothstep(0.03, 0.07, depth))
			tongue = smoothstep(0.12, 0.09, ax[inn]) * (nz[inn] > 0.3) * smoothstep(3.28, 3.22, y[inn]) * smoothstep(0.03, 0.06, depth)
			col[inn] = mix(c, rgb(214, 112, 116), tongue)
		corner = smoothstep(0.022, 0.008, np.abs(z - lip_z(y))) * smoothstep(2.8, 2.88, y) * smoothstep(0.1, 0.2, ax)
		col = mix(col, rgb(32, 22, 24), 0.85 * corner * face)
		# Toes and dark claws.
		for g in (FRONT["ground"], BACK["ground"]):
			for i in (-1, 0, 1):
				gap = smoothstep(0.014, 0.005, np.abs(ax - LEG_X - i * 0.082)) * smoothstep(g + 0.16, g + 0.22, y) * smoothstep(g + 0.5, g + 0.45, y)
				col = mix(col, col * 0.45, gap * (region == "paw") * (z < 0.22))
			for i in (-1.5, -0.5, 0.5, 1.5):
				claw = smoothstep(0.034, 0.022, np.abs(ax - LEG_X - i * 0.082)) * smoothstep(0.12, 0.1, z) * smoothstep(0.0, 0.02, y - (g + 0.325 - 0.045 * abs(i)))
				col = mix(col, rgb(24, 19, 19), claw * (region == "paw"))
		return col

	def eye_look(self, variant):
		# An off-white ball round a smaller iris, set a little towards the nose: white stays in the squint's slit.
		return dict(super().eye_look(variant), iris=self.COATS[variant]["iris"], pupil=26, ring=40, iris_at=(0, 8), lid=0.7, sclera=rgb(238, 232, 222), limbus=0.5)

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
			b["Hips"] = (Rz(3.5 * s(1, 0.05)) @ Ry(3.5 * s(1)), v(0, 0, -0.035 + 0.025 * s(2, 0.1)))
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
			b["Hips"] = (Ry(3 * s(1, 0.1)) @ Rx(A * 9 * c(0.28)), v(0, 0, -0.07 + 0.09 * A * math.cos(TAU * (t - 0.42) * 2)))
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
			b["Hips"] = (Rx(-4), v(0, 0, -0.03))
			b["Spine"] = (Rx(-6 + 0.6 * s(3)), None)
			b["Chest"] = (Rz(2 * s(1)) @ Rx(-11 + 0.6 * s(3)), v(0, 0, -0.13))
			b["Neck"] = (Rz(8 * s(1) * sn + 2 * s(5) * gn) @ Rx(-63 + 1.5 * s(4) * sn + 5 * tug), None)
			b["Head"] = (Rz(8 * s(1, 0.1) * sn) @ Ry(13 * gn * math.sin(TAU * t * 2.5)) @ Rx(20 + 2 * s(12) * sn - 3 * gn + 5 * tug), None)
			b["Jaw"] = (Rx(-2 * sn - gn * (6 + 5 * s(10))), None)
			ears(Rx(-4 - 14 * pulse(t, 0.3, 0.05) + 10 * gn), Rx(-4 - 14 * pulse(t, 0.75, 0.05) + 10 * gn))
			tail(Rz(8 * s(2)), Rz(10 * s(2, -0.12)), Rz(12 * s(2, -0.24)))
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.12), (6, -0.22), (8, -0.08), (11, 0.55), (13.5, 0.7), (16, 0.42), (18, -0.02), (20, -0.17), (24, -0.08), (29, -0.03), (33, 0))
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
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.7), v(0.05 * s(1), -0.1, -0.09 + 0.04 * s(2)))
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
			b["Hips"] = (Ry(2 * sway) @ Rx(1), v(0.04 * sway, 0, -0.07 + 0.015 * br))
			b["Spine"] = (Rx(-3 + 1.5 * br), v(0, 0, 0.025 * br))
			b["Chest"] = (Rx(-4 + 1.4 * br), v(0, 0, -0.12 + 0.03 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-44 + 3 * s(6, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(4 * sway) @ Rx(17 + 3 * s(6, -0.2)), None)
			b["Jaw"] = (Rx(-21 - 5 * s(6, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-16), Rx(20 + 3 * br) @ Ry(16))
			tail(Rx(10 + 2 * sway), Rz(4 * sway) @ Rx(3), Rz(6 * s(1, -0.1)))
		R, tr = b.get("Jaw", (Rx(0), None))
		b["Jaw"] = (Rx(6.5) @ R, tr)  # the jaw is modelled a little open; this closes the lips
		return b

	# The least the back legs open at the hock in a stride, degrees; and how far those feet lift and fold.
	HOCK = {"Walk": (112, 0.2, 24), "Run": (98, 0.34, 34), "Flee": (92, 0.4, 38)}

	def gait_target(self, clip, g, leg, t, P):
		"""A hyena swings its back legs from the hip, long and nearly straight. Left to the shared gait they folded up at
		the hock, so here the foot stays far enough from the hip."""
		if leg["front"]:
			return super().gait_target(clip, g, leg, t, P)
		least, lift, flex = self.HOCK[clip]
		F, th = super().gait_target(clip, dict(g, lift=lift / 0.85, flex=flex), leg, t, P)
		a, b = self.rig.length[leg["up"]], self.rig.length[leg["lo"]]
		near = math.sqrt(a * a + b * b - 2 * a * b * math.cos(math.radians(least)))
		S = self.shoulder(P, leg)
		d = (F - S).length
		soft = 0.05  # eases into the limit
		far = near + soft * math.log1p(math.exp((d - near) / soft)) if d < near + 6 * soft else d
		s = ((t - g["phase"][leg["key"]]) % 1.0 - g["duty"]) / (1 - g["duty"])
		if s >= 0:
			G = S + (F - S) * (far / d)
			F = Vector((F.x, G.y, max(G.z, leg["fet"].z + 0.11 * math.sin(math.pi * s))))
			th = max(th, -math.asin(min(1.0, max(0.0, F.z - leg["fet"].z - 0.05 * math.sin(math.pi * s)) / self.TOE)))  # the toes clear the ground
		return F, th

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
