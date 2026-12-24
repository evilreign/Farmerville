"""Farmerville crocodile generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/crocodile.py --draft      # one quick look in /tmp/lagoon/Crocodile
    /tmp/bvenv/bin/python assets/blender/crocodile.py --preview    # textures, models, clips, checks and previews

Follows assets/blender/ANIMAL_SPEC.md and uses lagoon_kit.py (eyelids, squint, neck ring, export, checks,
previews) on top of the four-legged engine in rabbit.py.

Size (rest pose): about 9 studs from nose to tail tip, 1.9 at the back, 2.8 across the feet.

Mesh: a soft SDF body carried clear of the ground on half-sprawled legs, a broad flat head with a long tapering
snout, eye and nostril bumps, and a carved mouth, so the jaws really part (dark pink inside). The rounded teeth
and the back scutes (four rows, a double crest and then a single one down the tail) are clean little shapes set
into the finished body, which keeps them crisp and cheap.

Rig: the shared four-legged bones without ears, plus Jaw and a fourth tail bone (Tail1 to Tail4).

Variants (colour only): Green (olive, darker bands), Swamp (dark, mottled), Sand (golden tan, brown bands),
Albino (cream white, pink eyes).

Clips (24 fps, in place, first frame == last frame):
    Idle      72  slow breaths, the tail tip sways, a lazy gape
    Walk      24  the high walk: diagonal legs in step, body and tail bending in S waves
    Run       12  the same at speed, tail sweeping wide
    Graze     96  creeps its head down, snaps something up, tosses its head back and gulps
    Startle   30  (once) jolts up, jaws wide in a hiss, a small hop
    Flee      10  a bounding gallop, tail lashing
    Struggle  24  rolls from side to side, tail whipping, jaws snapping
    Exhausted 72  flat on its belly, jaw a little open, slow heavy breaths

Ground speeds (studs per second at normal playback): Walk 1.7, Run 7, Flee 13.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy  # noqa: F401, I001  (bpy must come before bmesh)
import bmesh
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402
import rabbit as kit  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, Part, Rx, Ry, Rz, V, chain_w, const_w, mix, pulse, rgb, sd_ellipsoid, sd_roundcone, sd_sphere, seg_t,
	smoothstep, soft_ell, spline, union_parts)

TAU = 2 * math.pi
JAW_Y = 1.98  # corner of the mouth
SHUT = 2.2  # degrees that close the modelled gap between the jaws
SNOUT = [(2.05, 0.55), (2.5, 0.45), (3.1, 0.34), (3.6, 0.31), (3.86, 0.24), (3.99, 0.0)]  # y, half width of the jaws
TAIL = [(-1.45, 1.17, 0.50), (-2.4, 1.0, 0.39), (-3.3, 0.76, 0.27), (-4.15, 0.53, 0.17), (-5.05, 0.40, 0.065)]  # y, z, radius


def mouth_z(y):
	"""The mouth line: level along the snout with a small wave, curling up into a smile at the corner."""
	return 1.10 + 0.13 * smoothstep(2.55, 1.95, y) + 0.025 * np.sin((y - 2.5) * 4.2) * smoothstep(2.3, 2.7, y)


def jaw_half(y):
	return np.interp(y, [a for a, _ in SNOUT], [b for _, b in SNOUT])


def slit(P):
	x, y, z = P[:, 0], P[:, 1], P[:, 2]
	room = smoothstep(0.02, 0.16, jaw_half(y) - np.abs(x)) * smoothstep(JAW_Y + 0.05, JAW_Y + 0.5, y)
	return np.maximum(np.abs(z - mouth_z(y)) - (0.02 + 0.03 * room), JAW_Y - y)


def boxed(sdf, lo, hi, margin=0.3):
	"""Evaluates a part only near its box; far away any big distance does."""
	lo, hi = np.asarray(lo, float) - margin, np.asarray(hi, float) + margin

	def f(P):
		m = np.all((P > lo) & (P < hi), axis=1)
		out = np.linalg.norm(np.maximum(np.maximum(lo - P, P - hi), 0), axis=1) + margin
		if m.any():
			out[m] = sdf(P[m])
		return out
	return f


def cone(a, b, ra, rb, squash=(1, 1, 1)):
	"""A round cone, thinner along an axis by `squash`."""
	k = np.asarray(squash, float)
	a, b = np.asarray(a, float), np.asarray(b, float)
	f = lambda P: sd_roundcone(P * k, a * k, b * k, ra, rb) / k.max()
	r = max(ra, rb)
	return boxed(f, np.minimum(a, b) - r, np.maximum(a, b) + r)


def ball(c, r, rot=None):
	c, m = np.asarray(c, float), max(r)
	return boxed(lambda P: sd_ellipsoid(P, c, r, rot), c - m, c + m)


def torso_w(P):
	y = P[:, 1]
	tail = 0.5 * smoothstep(-1.3, -1.6, y)
	hips = smoothstep(-0.15, -0.85, y) - tail
	chest = smoothstep(0.1, 0.75, y)
	neck = smoothstep(1.05, 1.5, y)
	return {"Tail1": tail, "Hips": hips, "Spine": np.maximum(1 - hips - tail - chest, 0), "Chest": chest * (1 - neck), "Neck": neck}


def tail_w(P):
	y = P[:, 1]
	cuts = [smoothstep(c + 0.22, c - 0.22, y) for c in (-1.6, -2.45, -3.3, -4.15)]
	return {"Hips": 1 - cuts[0], "Tail1": cuts[0] - cuts[1], "Tail2": cuts[1] - cuts[2], "Tail3": cuts[2] - cuts[3], "Tail4": cuts[3]}


def head_w(P):
	y, z = P[:, 1], P[:, 2]
	jaw = smoothstep(0.008, -0.008, z - mouth_z(y)) * smoothstep(JAW_Y - 0.16, JAW_Y + 0.16, y)
	neck = smoothstep(1.95, 1.6, y) * (1 - jaw)
	return {"Head": np.maximum(1 - jaw - neck, 0), "Jaw": jaw, "Neck": neck}


class Crocodile(L.Quad):
	SPECIES = "Crocodile"
	VARIANTS = ["Green", "Swamp", "Sand", "Albino"]
	VOXEL = 0.034
	TARGET_TRIS = 2900
	DECIMATE_SYMMETRY = True
	PROTECT_FACTOR = 1.0
	SIZE_RANGE = ((2.5, 3.1), (8.6, 9.4), (1.7, 2.1))
	GRID_LO = (-1.6, -5.25, -0.06)
	GRID_HI = (1.6, 4.15, 1.95)
	ROUGHNESS = 0.8
	SPECULAR = 0.2
	SHIFT_MAX = 0.14
	AIR_BLEND = 0.12
	STARTLE_AIR = 0.12
	CONTACT = {"F": (-0.10, 0.36), "B": (-0.12, 0.44)}
	MAXANG = {"F": 50, "B": 55}
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw"] + L.Quad.LEG_BONES + ["Tail1", "Tail2", "Tail3", "Tail4"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 12, "Graze": 96, "Startle": 30, "Flee": 10, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.7, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.6, "B": 0.62},
			lift={"F": 0.2, "B": 0.2}, flex={"F": 35, "B": 35}),
		"Run": dict(v=7.0, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.33, "B": 0.35},
			lift={"F": 0.3, "B": 0.32}, flex={"F": 60, "B": 60}),
		"Flee": dict(v=13.0, phase={"BL": 0.0, "BR": 0.09, "FL": 0.47, "FR": 0.56}, duty={"F": 0.23, "B": 0.25},
			lift={"F": 0.36, "B": 0.4}, flex={"F": 80, "B": 75}),
	}
	VIEW = dict(size=6.4, mid=1.0, gap=1.15, eye_at=(0, 2.6, 1.35), eye_size=1.9,
		action=dict(Startle=(3, 7, 11, 15, 21), Struggle=(0, 4, 9, 14, 19), Exhausted=(0, 9, 27, 45, 60)))
	NECK = dict(at=(0, 1.5, 1.2), axis=(0, 1, 0.05), reach=0.95)
	LOOK = {
		"Green": dict(iris=(226, 176, 52), white=(120, 88, 34), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Swamp": dict(iris=(196, 206, 82), white=(84, 90, 40), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Sand": dict(iris=(232, 142, 48), white=(128, 74, 34), iris_r=0.95, pupil_r=0.55, shape="slit"),
		"Albino": dict(iris=(240, 138, 156), white=(206, 104, 124), pupil=(120, 26, 48), iris_r=0.95, pupil_r=0.5, shape="slit"),
	}
	LID = {"Green": (112, 138, 62), "Swamp": (78, 90, 58), "Sand": (204, 160, 92), "Albino": (248, 232, 214)}

	# -- skeleton --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.15, 1.2), (0, -0.45, 1.22), "Root"),
			"Spine": ((0, -0.45, 1.22), (0, 0.4, 1.22), "Hips"),
			"Chest": ((0, 0.4, 1.22), (0, 1.2, 1.2), "Spine"),
			"Neck": ((0, 1.2, 1.2), (0, 1.78, 1.22), "Chest"),
			"Head": ((0, 1.78, 1.22), (0, 3.9, 1.18), "Neck"),
			"Jaw": ((0, JAW_Y - 0.02, 1.16), (0, 3.8, 1.0), "Head"),
		}
		ys = [(-1.6, 1.14), (-2.45, 0.99), (-3.3, 0.76), (-4.15, 0.53), (-5.05, 0.40)]
		for i in range(4):
			B[f"Tail{i + 1}"] = ((0, *ys[i]), (0, *ys[i + 1]), f"Tail{i}" if i else "Hips")
		for s, sx in SIDES.items():
			for fb, pts, par in (("F", ((0.6, 0.85, 1.14), (1.07, 0.52, 0.72), (1.11, 0.78, 0.17), (1.26, 1.14, 0.05)), "Chest"),
					("B", ((0.52, -1.12, 1.14), (1.09, -0.68, 0.74), (1.07, -1.2, 0.18), (1.26, -0.76, 0.05)), "Hips")):
				p = [(sx * q[0], q[1], q[2]) for q in pts]
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (p[0], p[1], par)
				B[n + "Lower"] = (p[1], p[2], n + "Upper")
				B[n + "Hoof"] = (p[2], p[3], n + "Lower")
		return B

	# -- body --
	def build_parts(self):
		B = self.bones()
		parts = []

		def add(name, sdf, k, w, region, tau=0.05, op="union"):
			parts.append(Part(name, sdf, k, w, region, tau, op))
		# Torso: long, low and wide, a flat back and a full belly.
		add("trunk", ball((0, -0.15, 1.16), (0.8, 1.75, 0.54)), 0, torso_w, "torso")
		add("back", ball((0, -0.2, 1.42), (0.62, 1.5, 0.32)), 0.25, torso_w, "torso")
		add("hipmass", ball((0, -1.15, 1.18), (0.66, 0.72, 0.5)), 0.3, torso_w, "torso")
		add("shoulders", ball((0, 0.85, 1.16), (0.7, 0.66, 0.5)), 0.3, torso_w, "torso")
		add("neck", cone((0, 1.1, 1.2), (0, 1.95, 1.22), 0.53, 0.47, (1, 1, 1.1)), 0.25, torso_w, "torso")
		# Tail: deep at the root, a little taller than wide.
		for i in range(4):
			(y0, z0, r0), (y1, z1, r1) = TAIL[i], TAIL[i + 1]
			add(f"tail{i}", cone((0, y0, z0), (0, y1, z1), r0, r1, (1.12, 1, 1)), 0.22 if i == 0 else 0.1, tail_w, "tail")
		# Head: broad and flat, full cheeks, a long snout with a round, slightly wider tip.
		flat = (1, 1, 1.85)
		add("skull", ball((0, 2.05, 1.36), (0.56, 0.62, 0.32)), 0.2, head_w, "head")
		add("snout", cone((0, 2.4, 1.26), (0, 3.2, 1.21), 0.47, 0.33, flat), 0.15, head_w, "head")
		add("snout2", cone((0, 3.2, 1.21), (0, 3.68, 1.2), 0.33, 0.31, flat), 0.08, head_w, "head")
		add("jaw", cone((0, 2.25, 1.04), (0, 3.2, 0.99), 0.47, 0.33, flat), 0.1, head_w, "head")
		add("jaw2", cone((0, 3.2, 0.99), (0, 3.64, 0.99), 0.32, 0.29, flat), 0.08, head_w, "head")
		add("nose", ball((0, 3.72, 1.36), (0.18, 0.17, 0.11)), 0.1, head_w, "head")
		for s, sx in SIDES.items():
			add("jowl" + s, ball((sx * 0.38, 2.02, 1.1), (0.24, 0.34, 0.24)), 0.14, head_w, "head")
			add("brow" + s, ball((sx * 0.31, 2.2, 1.6), (0.19, 0.27, 0.19)), 0.1, const_w(Head=1), "head")
			add("ridge" + s, cone((sx * 0.24, 2.4, 1.5), (sx * 0.13, 3.1, 1.36), 0.09, 0.05), 0.12, const_w(Head=1), "head")
		add("mouth", slit, 0.01, None, "mouth", op="sub")
		# Legs: half sprawled, soft and stout, with spread round toes.
		for s, sx in SIDES.items():
			for fb, par, r0, r1, r2 in (("F", "Chest", 0.31, 0.2, 0.14), ("B", "Hips", 0.36, 0.22, 0.15)):
				n = f"Leg{fb}{s}_"
				a, b, c, d = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]

				def upper_w(P, a=a, b=b, n=n, par=par):
					t = seg_t(P, a, b)
					wp = smoothstep(0.65, 0.05, t)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": np.maximum(1 - wp - wl, 0), n + "Lower": wl}
				add("upper" + fb + s, cone(a, b, r0, r1), 0.2, upper_w, "leg")
				add("lower" + fb + s, cone(b, c, r1, r2), 0.08, chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.3, bottom=0.25), "leg")
				hoof = const_w(**{n + "Hoof": 1})
				a2 = np.array([c[0] * 0.98 + d[0] * 0.02, c[1] + 0.1, 0.09])
				add("palm" + fb + s, ball(a2 + np.array([sx * 0.03, 0.03, 0]), (0.17, 0.2, 0.1)), 0.07, hoof, "foot")
				out = math.degrees(math.atan2(abs(d[0] - c[0]), d[1] - c[1]))
				spread = (-30, 0, 30) if fb == "F" else (-28, 0, 28)
				long = 0.27 if fb == "F" else 0.34
				for q in spread:
					g = math.radians(out * 0.75 + q)
					tip = a2 + np.array([sx * math.sin(g), math.cos(g), 0]) * long
					tip[2] = 0.062
					add("toe" + fb + s, cone(a2, tip, 0.085, 0.066), 0.035, hoof, "foot")
		return parts

	def protect(self, P):
		"""Lips, inside of the mouth, toes and brows keep more of their triangles."""
		y = P[:, 1]
		m = 0.8 * smoothstep(0.05, 0.0, np.abs(slit(P))) * (y > JAW_Y - 0.1)
		m = np.maximum(m, 0.35 * smoothstep(1.7, 2.0, y))
		return np.clip(np.maximum(m, 0.4 * smoothstep(0.2, 0.1, P[:, 2])), 0, 1)

	def eye(self, sdf):
		g = (0.86, 0.46, 0.2)
		return L.seat_eye(sdf, (0.27, 2.2, 1.6), g, 0.17, 0.42), 0.17, g, 40.0, 38.0

	# -- teeth and scutes: clean shapes set into the finished body --
	def teeth(self):
		"""[(bone, base, tip, radius)]. The upper ones overlap the lower lip from outside, so they show when it is closed."""
		out = []
		for sx in (-1, 1):
			for y, h in ((2.45, 0.09), (2.8, 0.12), (3.15, 0.1), (3.5, 0.13), (3.82, 0.1)):
				x, z = float(jaw_half(y)) - 0.012, float(mouth_z(np.array(y)))
				back = 0.75 if y > 3.8 else 1.0
				out.append(("Head", (sx * x * back, y, z + 0.06), (sx * (x * back + 0.02), y + 0.01, z - h), 0.07))
			for y, h in ((2.62, 0.1), (2.97, 0.12), (3.32, 0.1), (3.67, 0.12)):
				x, z = float(jaw_half(y)) - 0.02, float(mouth_z(np.array(y)))
				out.append(("Jaw", (sx * x, y, z - 0.06), (sx * (x + 0.012), y, z + h), 0.062))
		return out

	@staticmethod
	def tooth_shape(a, b, r, n=5):
		"""A blunt rounded peg from a to b: three rings and a tip."""
		a, d = np.array(a), np.array(b) - np.array(a)
		V_ = [tuple(a + d * q + r * k * np.array([math.cos(TAU * j / n), math.sin(TAU * j / n), 0]))
			for q, k in ((0, 1), (0.58, 0.86), (0.88, 0.5)) for j in range(n)] + [tuple(a + d)]
		F_ = [(m * n + j, m * n + (j + 1) % n, (m + 1) * n + (j + 1) % n, (m + 1) * n + j) for m in (0, 1) for j in range(n)]
		return V_, F_ + [(2 * n + j, 2 * n + (j + 1) % n, 3 * n) for j in range(n)]

	def on_tooth(self, P, N, a, b, r):
		"""True for points on the surface of that tooth (it is convex, so its face planes describe it)."""
		V_, F_ = self.tooth_shape(a, b, r)
		V_ = np.array(V_)
		near = np.all((P > V_.min(0) - 0.01) & (P < V_.max(0) + 0.01), axis=1)
		out = np.zeros(len(P), bool)
		if not near.any():
			return out
		mid, ns, ds = V_.mean(0), [], []
		for f in F_:
			n = np.cross(V_[f[1]] - V_[f[0]], V_[f[2]] - V_[f[0]])
			n = n / np.linalg.norm(n) * (1 if n @ (V_[f[0]] - mid) > 0 else -1)
			ns.append(n)
			ds.append(n @ V_[f[0]])
		ns = np.array(ns)
		e = P[near] @ ns.T - np.array(ds)
		q = np.argmax(e, 1)
		# Lips cross the teeth, so away from an exact hit the normal has to look like the tooth's as well.
		a, b, e = np.array(a), np.array(b), np.abs(e.max(1))
		t = np.clip((P[near][:, 2] - a[2]) / (b[2] - a[2]), 0, 1)
		out_ = P[near] - (a + (b - a) * t[:, None])
		out_ = out_ / (np.linalg.norm(out_, axis=1, keepdims=True) + 1e-9)
		out_[:, 2] += np.sign(b[2] - a[2]) * np.interp(t, [0, 0.4, 0.88, 1], [0.05, 0.25, 1.2, 6.0])
		like = (N[near] * out_).sum(1) / np.linalg.norm(out_, axis=1)
		out[near] = ((N[near] * ns[q]).sum(1) > 0.4) & ((e < 0.0002) | ((e < 0.002) & (like > 0.94)))
		return out

	def scutes(self, sdf):
		"""[(centre on the skin, half width, half length, height)] down the back and tail."""
		def top(x, y):
			zs = np.linspace(2.0, 0.2, 721)
			P = np.stack([np.full_like(zs, x), np.full_like(zs, y), zs], 1)
			return zs[int(np.argmax(sdf(P) < 0))]
		out = []
		for y in np.linspace(1.22, -1.5, 9):
			swell = math.sqrt(max(0.0, 1 - ((y + 0.15) / 2.2) ** 2))
			for x in (0.17, 0.47 * (0.55 + 0.45 * swell)):
				if x > 0.2 and abs(y + 0.15) > 1.2:
					continue
				for sx in (-1, 1):
					out.append(((sx * x, y, top(sx * x, y)), 0.115, 0.15, 0.105 if x < 0.2 else 0.08))
		for i, y in enumerate(np.linspace(-1.86, -3.05, 5)):
			for sx in (-1, 1):
				x = 0.165 - 0.024 * i
				out.append(((sx * x, y, top(sx * x, y)), 0.075, 0.14, 0.15))
		for i, y in enumerate(np.linspace(-3.36, -4.72, 6)):
			k = 1 - 0.09 * i
			out.append(((0, y, top(0, y)), 0.06 * k, 0.135 * k, 0.19 * k))
		return out

	def set_details(self, ob, parts):
		sdf = lambda P: kit.full_sdf(parts, P)
		me = ob.data
		bm = bmesh.new()
		bm.from_mesh(me)

		def shape(V_, F_):
			vs = [bm.verts.new(v) for v in V_]
			mid = sum((v.co for v in vs), vs[0].co * 0) / len(vs)
			for f in F_:
				p = [vs[i] for i in f]
				n = (p[1].co - p[0].co).cross(p[2].co - p[0].co)
				if n.dot(sum((v.co for v in p), p[0].co * 0) / len(p) - mid) < 0:
					p.reverse()
				bm.faces.new(p).smooth = True
		self.tooth_ids = []
		at = len(me.vertices)
		for bone, a, b, r in self.teeth():
			V_, F_ = self.tooth_shape(a, b, r)
			shape(V_, F_)
			self.tooth_ids.append((bone, at, at + len(V_)))
			at += len(V_)
		for (x, y, z), w, l_, h in self.scutes(sdf):
			sink = 0.05
			rim = [(x, y + l_, z - sink), (x + w, y + l_ * 0.35, z - sink), (x + w * 0.95, y - l_ * 0.6, z - sink),
				(x, y - l_ * 1.05, z - sink), (x - w * 0.95, y - l_ * 0.6, z - sink), (x - w, y + l_ * 0.35, z - sink)]
			for i in range(6):  # each corner just under the skin where it stands
				px, py, _ = rim[i]
				zs = np.linspace(z + 0.08, z - 0.25, 100)
				Q = np.stack([np.full_like(zs, px), np.full_like(zs, py), zs], 1)
				inside = sdf(Q) < 0
				rim[i] = (px, py, float(zs[int(np.argmax(inside))]) - 0.03 if inside.any() else z - 0.2)
			V_ = rim + [(x, y + l_ * 0.3, z + h * 0.62), (x, y - l_ * 0.5, z + h)]
			shape(V_, [(0, 1, 6), (1, 2, 7, 6), (2, 3, 7), (3, 4, 7), (4, 5, 6, 7), (5, 0, 6)])
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
		bm.to_mesh(me)
		bm.free()

	def weight_fix(self, P, W):
		for bone, a, b in self.tooth_ids:
			for w in W.values():
				w[a:b] = 0
			W[bone][a:b] = 1

	def uv_boost(self, c):
		if c[1] > 1.85:
			return 1.5
		return None

	# -- paint --
	def paint(self, parts, P, N, variant):
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		up = union_parts(parts)
		D = np.stack([p.sdf(P) for p in up], 1)
		region = np.array([p.region for p in up])[np.argmin(D, 1)]
		skin = kit.full_sdf(parts, P)
		limb = np.isin(region, ["leg", "foot"])
		head = (region == "head") & (y > 1.7)
		tail = smoothstep(-1.4, -2.0, y)
		C = dict(
			Green=dict(base=(118, 146, 64), light=(152, 176, 84), dark=(68, 96, 46), belly=(232, 222, 158), scute=(82, 112, 50), claw=(74, 70, 48)),
			Swamp=dict(base=(76, 90, 58), light=(104, 116, 74), dark=(44, 50, 40), belly=(176, 172, 126), scute=(54, 64, 46), claw=(42, 40, 36)),
			Sand=dict(base=(212, 168, 98), light=(236, 200, 132), dark=(140, 92, 54), belly=(250, 234, 194), scute=(178, 126, 70), claw=(104, 72, 48)),
			Albino=dict(base=(248, 222, 190), light=(255, 238, 212), dark=(242, 198, 176), belly=(255, 246, 236), scute=(246, 218, 198), claw=(226, 176, 166)),
		)[variant]
		C = {k: rgb(*v) for k, v in C.items()}
		col = mix(C["base"], C["light"], smoothstep(0.1, 0.95, nz) * 0.7)
		if variant in ("Green", "Sand", "Albino"):
			# Saddle bands: broad at the back, thin and broken on the flanks, rings round the tail.
			wob = 0.16 * np.sin(ax * 5.0 + 1.3) + 0.05 * np.sin(z * 9)
			wave = 0.5 + 0.5 * np.cos((y + wob) * TAU / 0.78)
			band = smoothstep(0.55, 0.8, wave) * smoothstep(1.5, 1.1, y) * (~limb)
			band = band * np.maximum(smoothstep(0.95, 1.4, z), tail * smoothstep(-0.7, -0.1, nz))
			col = mix(col, C["dark"], band * (0.8 if variant != "Albino" else 0.55))
			spots = smoothstep(0.55, 0.8, np.sin(y * 9 + z * 4) * np.sin(z * 11 + ax * 9 + y * 2) * 0.5 + 0.5)
			col = mix(col, C["dark"], 0.35 * spots * limb * smoothstep(-0.2, 0.4, nz + np.abs(N[:, 0])))
		else:
			# Mottled: soft blotches, dark ones and a few mossy ones.
			rng = random.Random(23)
			dark, moss = np.full(len(P), -9.0), np.full(len(P), -9.0)
			for i in range(64):
				c = np.array([rng.uniform(-1.0, 1.0), rng.uniform(-4.8, 3.6), 0.0])
				c[2] = np.interp(c[1], [-5, -3.3, -1.5, 1.2, 1.9, 3.8], [0.45, 0.95, 1.5, 1.5, 1.5, 1.35]) - 0.45 * abs(c[0]) ** 2 * rng.uniform(0.5, 1.6)
				r = rng.uniform(0.15, 0.32)
				q = 1 - np.linalg.norm((P - c) / np.array([r, r * 1.35, r]), axis=1) + 0.12 * np.sin(y * 14 + c[0] * 9) * np.sin(ax * 13 + z * 9)
				if i % 4:
					dark = np.maximum(dark, q)
				else:
					moss = np.maximum(moss, q)
			col = mix(col, rgb(116, 134, 66), 0.75 * smoothstep(0.0, 0.25, moss))
			col = mix(col, C["dark"], 0.8 * smoothstep(0.0, 0.25, dark))
		# Soft scales on back, flanks and tail.
		row = np.floor(y / 0.17)
		around = np.where(np.abs(N[:, 0]) > 0.6, z, x)
		cell = np.hypot((y / 0.17) % 1 - 0.5, (around / 0.17 + 0.5 * (row % 2)) % 1 - 0.5)
		col = col * (1 - 0.09 * smoothstep(0.38, 0.6, cell) * (~head))[:, None]
		# Pale belly, throat and inner legs.
		line = np.where(y > 1.7, 1.06, np.interp(y, [-5, -3.3, -1.6, 0, 1.5], [0.28, 0.55, 0.86, 0.86, 0.95]))
		under = smoothstep(0.1, -0.12, z - line - 0.03 * np.sin(y * 8)) * smoothstep(0.25, -0.35, nz) * (~limb)
		under = np.maximum(under, limb * smoothstep(-0.35, -0.8, nz) * 0.7)
		col = mix(col, C["belly"], under)
		ribs = 0.5 + 0.5 * np.cos(y * TAU / 0.24)
		col = col * (1 - 0.07 * under * smoothstep(0.6, 1.0, ribs))[:, None]
		# Light wash and soft creases where the legs join.
		col = col * (0.93 + 0.09 * smoothstep(-0.3, 0.9, nz) - 0.05 * smoothstep(0.0, -0.8, nz))[:, None]
		# Scutes: darker at the foot, a light keel.
		sc = smoothstep(0.008, 0.022, skin) * (nz > -0.5) * (z > 0.45) * (y < 1.5)
		col = mix(col, mix(C["scute"], C["light"], smoothstep(0.05, 0.16, skin) * 0.75), sc)
		# Snout: lighter lips, nostrils, a dark line where the mouth closes, dark pink inside.
		lips = smoothstep(0.13, 0.03, np.abs(z - mouth_z(y))) * smoothstep(JAW_Y - 0.1, JAW_Y + 0.25, y) * (region == "head")
		col = mix(col, C["belly"], 0.4 * lips)
		for sx in (-1, 1):
			col = mix(col, C["dark"] * 0.5, soft_ell(P, (sx * 0.085, 3.8, 1.445), (0.042, 0.055, 0.05), 0.35))
		depth = jaw_half(y) - ax
		gap = smoothstep(0.072, 0.045, np.abs(z - mouth_z(y))) * (y > JAW_Y - 0.03) * (y < 3.96)
		flat = smoothstep(0.55, 0.8, np.abs(nz)) * (np.sign(nz) == np.sign(mouth_z(y) - z))  # palate faces down, tongue floor up
		inside = gap * flat * smoothstep(-0.03, 0.02, depth)
		col = mix(col, mix(rgb(206, 104, 112), rgb(160, 60, 78), smoothstep(0.08, 0.3, depth)), inside)
		corner = smoothstep(0.035, 0.012, np.abs(z - mouth_z(y))) * smoothstep(JAW_Y - 0.07, JAW_Y + 0.02, y) * (1 - inside)
		col = mix(col, C["dark"] * 0.7, 0.45 * corner * (region == "head"))
		# Claws and teeth.
		B = self.bones()
		for key in ("FL", "FR", "BL", "BR"):
			c = np.array(B[f"Leg{key}_Hoof"][0])
			reach = np.hypot(x - c[0], y - c[1] - 0.1)
			lim = 0.295 if key[0] == "F" else 0.365
			col = mix(col, C["claw"], smoothstep(lim - 0.03, lim, reach) * (region == "foot") * (reach < 0.6) * (z < 0.14))
		for bone, a, b, r in self.teeth():
			m = self.on_tooth(P, N, a, b, r)
			col = np.where(m[:, None], mix(rgb(238, 220, 178), rgb(255, 250, 234), smoothstep(0.02, 0.14, np.abs(z - a[2]))), col)
		return np.clip(col, 0, 1)

	# -- motion --
	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":
			return SIDES[key[1]] * 0.2, 0.22 if key[0] == "F" else -0.18
		return 0.0, 0.0

	@staticmethod
	def sway(b, amps, w, lag=0.55, lift=0.0, head=1.0):
		"""An S wave: hips one way, chest the other, the head held straight, the tail following in a travelling
		wave. amps: hips, chest, tail (degrees); w: phase (radians), 0 when the left hind foot lands."""
		h, c, tl = amps
		b["Hips"] = Rz(-h * math.cos(w))
		b["Spine"] = Rz((h + c) * 0.5 * math.cos(w))
		b["Chest"] = Rz((h + c) * 0.5 * math.cos(w))
		b["Neck"] = Rz(-c * 0.5 * head * math.cos(w))
		b["Head"] = Rz(-c * 0.5 * head * math.cos(w))
		for i in range(4):
			b[f"Tail{i + 1}"] = Rz(tl * (0.7 + 0.25 * i) * math.cos(w - lag * (i + 1))) @ Rx(lift * (1.0 if i == 0 else 0.4))

	def motion(self, clip, t):
		R, T = {}, {}
		w = TAU * t
		f = t * self.CLIPS[clip]
		sin, cos = math.sin, math.cos
		if clip == "Idle":
			br = sin(w * 2)
			gape = spline(f, [(0, 0), (30, 0), (39, 1), (50, 1), (56, 0), (72, 0)])
			T["Hips"] = V(0, 0, 0.012 * br)
			R["Spine"], T["Spine"] = Rx(0.5 * br), V(0, 0, 0.012 * br)
			R["Chest"] = Rx(0.5 * br)
			R["Neck"] = Rz(5 * sin(w)) @ Rx(4 * gape + sin(w * 2 + 0.6))
			R["Head"] = Rz(5 * sin(w - 0.4)) @ Rx(9 * gape)
			R["Jaw"] = Rx(SHUT * (1 - gape) - 20 * gape)
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((3 + 3.5 * i) * sin(w - 0.6 * i))
		elif clip == "Walk":
			self.sway(R, (8, 8, 10), w)
			T["Hips"] = V(0.05 * sin(w), 0, 0.02 * cos(2 * w))
			R["Hips"] = R["Hips"] @ Ry(2.5 * sin(w))
			R["Neck"] = R["Neck"] @ Rx(1.5 * cos(2 * w))
			R["Jaw"] = Rx(SHUT)
		elif clip == "Run":
			self.sway(R, (12, 12, 15), w, 0.6, -2)
			T["Hips"] = V(0.05 * sin(w), 0, 0.03 + 0.06 * cos(2 * w - 2.4))
			R["Hips"] = R["Hips"] @ Ry(4 * sin(w)) @ Rx(2 + 1.5 * cos(2 * w))
			R["Neck"] = R["Neck"] @ Rx(4 - 2 * cos(2 * w))
			R["Jaw"] = Rx(-5 - 3 * cos(2 * w))
		elif clip == "Flee":
			pitch = 8 * cos(w - 1.75)
			T["Hips"] = V(0, 0, 0.1 + 0.13 * cos(w - 5.3))
			arch = 9 * cos(w - 0.4)
			R["Hips"] = Rz(4 * sin(w)) @ Rx(pitch)
			R["Spine"] = Rz(-3 * sin(w)) @ Rx(-arch * 0.7)
			R["Chest"] = Rx(-arch * 0.6)
			R["Neck"] = Rx(5 - 0.5 * pitch + 0.4 * arch)
			R["Head"] = Rx(4 - 0.5 * pitch + 0.5 * arch)
			R["Jaw"] = Rx(-13 - 5 * cos(w))
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((11 + 4 * i) * sin(w - 0.6 * i)) @ Rx((-7 if i == 0 else -1) - 0.7 * pitch * (0.9 if i == 0 else 0.35))
		elif clip == "Graze":
			k = lambda pts: spline(f, pts)
			down = k([(0, 0), (6, 0.1), (24, 1), (40, 1), (50, 0.1), (56, 0), (96, 0)])
			toss = k([(0, 0), (44, 0), (54, 1), (59, 0.75), (64, 1), (69, 0.8), (74, 1), (86, 0), (96, 0)])
			lunge = k([(0, 0), (32, 0), (36, -0.4), (40, 1), (45, 0), (96, 0)])
			T["Hips"] = V(0, 0.06 * lunge - 0.05 * down, -0.06 * down)
			R["Spine"] = Rx(-2 * down + 3 * toss)
			R["Chest"], T["Chest"] = Rx(-4 * down + 5 * toss), V(0, 0, -0.06 * down)
			side = k([(0, 0), (14, 6), (28, -5), (38, 0), (96, 0)])
			R["Neck"], T["Neck"] = Rz(side) @ Rx(-4 * down + 18 * toss), V(0, 0.12 * lunge, 0)
			shake = 7 * sin(TAU * f / 8) * k([(0, 0), (41, 0), (45, 1), (50, 0), (96, 0)])
			gape = k([(0, 0), (22, 2), (35, 24), (38, 25), (41, 2), (52, 4), (57, 18), (60, 3), (65, 16), (68, 2), (74, 9), (80, 0), (96, 0)])
			R["Head"] = Rz(side + shake) @ Rx(0.5 * down + 21 * toss + 0.85 * gape * (1 - toss) * down)
			R["Jaw"] = Rx(SHUT - gape)
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((3 + 3 * i) * sin(w * 2 - 0.6 * i)) @ Rx((-2.0 if i == 0 else 0) * down)
		elif clip == "Startle":
			k = lambda pts: spline(f, pts)
			rise = k([(0, 0), (3, 0.06), (6, -0.18), (9, 0.2), (12, 0.46), (14, 0.36), (17, -0.02), (19, -0.13), (23, 0.03), (30, 0)])
			pitch = k([(0, 0), (3, 3), (6, -2), (10, 9), (14, 5), (18, -3), (23, 1), (30, 0)])
			hiss = k([(0, 0), (3, 0.5), (6, 0.7), (10, 1), (21, 0.9), (26, 0.1), (30, 0)])
			T["Hips"] = V(0, k([(0, 0), (6, -0.08), (13, -0.12), (20, -0.02), (30, 0)]), rise)
			R["Hips"] = Rx(pitch)
			R["Spine"] = Rx(3 * hiss)
			R["Chest"] = Rx(4 * hiss)
			R["Neck"] = Rx(9 * hiss)
			R["Head"] = Rz(k([(0, 0), (17, 0), (19, 8), (21, -7), (23, 4), (26, 0), (30, 0)])) @ Rx(12 * hiss)
			R["Jaw"] = Rx(SHUT * (1 - hiss) - 34 * hiss)
			lash = k([(0, 0), (4, 12), (9, -18), (14, 18), (19, -12), (24, 5), (30, 0)])
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz(lash * (0.6 + 0.3 * i)) @ Rx(-(6 if i == 0 else 9) * hiss)
		elif clip == "Struggle":
			roll = 20 * sin(w)
			T["Hips"] = V(0.1 * sin(w), 0, 0.12 + 0.08 * cos(2 * w))
			R["Hips"] = Rz(9 * sin(w + 0.9)) @ Ry(roll) @ Rx(3 * sin(2 * w))
			R["Spine"] = Rz(-12 * sin(w + 0.9)) @ Ry(4 * sin(w - 0.5))
			R["Chest"] = Rz(-10 * sin(w + 0.6)) @ Ry(5 * sin(w - 0.8)) @ Rx(4)
			R["Neck"] = Rz(17 * sin(w + 0.1)) @ Rx(7 + 5 * sin(2 * w))
			R["Head"] = Rz(17 * sin(w - 0.4)) @ Ry(8 * sin(w - 0.7)) @ Rx(6 + 6 * sin(2 * w + 0.8))
			R["Jaw"] = Rx(-15 - 14 * sin(3 * w))
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz((15 + 5 * i) * sin(w + 2.4 - 0.75 * i)) @ Rx(-5 if i < 2 else -3)
		elif clip == "Exhausted":
			br = sin(w * 3) + 0.2 * sin(w * 6)
			T["Hips"] = V(0, 0, -0.52 + 0.012 * br)
			R["Hips"] = Rz(1.2 * sin(w))
			R["Spine"], T["Spine"] = Rx(1.6 * br), V(0, 0, 0.035 * br)
			R["Chest"], T["Chest"] = Rx(-1.2 * br), V(0, 0, 0.0)
			R["Neck"] = Rz(3 * sin(w - 0.5)) @ Rx(-5 - 0.6 * br)
			R["Head"] = Rz(3 * sin(w - 0.9)) @ Rx(7 + 0.8 * sin(w * 3 - 0.8))
			R["Jaw"] = Rx(-8 - 2.5 * sin(w * 3 - 0.5))
			drop = (-11, 1, 4, 5)
			for i in range(4):
				R[f"Tail{i + 1}"] = Rz(9 + 2 * i + 2.5 * sin(w - 0.5 * i)) @ Rx(drop[i])
		names = set(R) | set(T)
		return {n: (R.get(n, Rx(0)), T.get(n)) for n in names}

	def air(self, clip, f, key):
		"""(dx, dy, dz, sole angle) of a foot the body has carried off the ground."""
		sx, front = SIDES[key[1]], key[0] == "F"
		if clip == "Startle":
			a = spline(f, [(0, 0), (8, 0), (12, 1), (15, 0.6), (18, 0), (30, 0)])
			return sx * 0.18 * a, (0.12 if front else -0.1) * a, 0.02 * a, -30 * a
		w = TAU * f / self.CLIPS["Struggle"]
		p = {"FL": 0.0, "BR": 0.6, "FR": math.pi, "BL": math.pi + 0.6}[key]
		k = max(0.0, math.sin(w * 2 + p))
		return sx * 0.12 * k, 0.16 * math.sin(w * 2 + p + 1.2) * k, 0.2 * k, -35 * k


def main():
	sp = Crocodile()
	plain = kit.build_mesh

	def with_details(species, parts):
		ob = plain(species, parts)
		species.set_details(ob, parts)
		return ob
	kit.build_mesh = with_details
	L.run_quad(sp)


if __name__ == "__main__":
	main()
