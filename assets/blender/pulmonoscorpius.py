"""Farmerville Pulmonoscorpius generator (Blender 5.x, run as a Python module).

    python3 assets/blender/pulmonoscorpius.py --preview     # options in zone6_common.py; --draft as in gem_common.py

Pulmonoscorpius kirktonensis, the giant scorpion of the Early Carboniferous of Scotland. World 2, Crystal Caverns.

Anatomy (compared with photos of Pandinus and Hadrurus; the eyes and the size after the published fossils):
  * prosoma: one carapace, wider behind than in front, with a shallow notch in its front edge, a pair of small median
    eyes on a low hill, and at the front corners one pair of large lateral eyes (much larger than in living scorpions);
  * two short, boxy chelicerae side by side under the front edge; their lower fingers are the Jaw;
  * pedipalps: femur out, patella forward, a fat palm whose inner side runs out into the fixed finger; the movable finger
    is hinged on the outer side;
  * four pairs of legs, longer and stouter from the first to the last: trochanter, femur up, patella over the knee, tibia
    down, tarsus with two claws;
  * mesosoma: seven smooth tergites, each lying over the front of the next, on soft paler side skin; flat on top for the rider;
  * metasoma: five boxy segments with soft keels, then the bulb with one curved sting, in an arch over the back.
Left out on purpose: tubercles, rows of hairs, the teeth of the pectines (one smooth plate each).

How it is built: not one skin but a hard shell in pieces. Every piece is a loft (or, for the carapace and the palms, a small
distance field) that belongs to one bone, with round ends that sit inside each other at the joints, so nothing stretches.
Only the soft skin under the tergites bends. The pieces are painted from their own length and the rest position.

Rig: Root, Hips, Spine, Chest, Head (carapace), Jaw, four lids, Tail1..5 + Sting, Leg1L_Upper/_Lower/_Foot .. Leg4R,
ArmL_Upper, ArmL_Lower, ClawL, ClawL_Finger and right. Legs and arms are posed by IK, see `pose`.

Clips (24 fps): Idle 72, Walk 20, Run 9, Graze 96, Startle 33, Flee 7, Struggle 24, Exhausted 72, Squint 48.
Walk, Run and Flee use the alternating tetrapod gait (L1 R2 L3 R4 against R1 L2 R3 L4) with a small wave from the back
to the front. Ground speeds: Walk 2.03, Run 6.52, Flee 9.09 studs a second.
About 13,900 triangles: more than 40 round pieces need them for a smooth outline.
Afterwards (also after --diamond and blink.py) run scorpion_lids.py: it gives the two median eyes lids, 400 triangles more.
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from scipy.ndimage import gaussian_filter, map_coordinates  # noqa: E402

import gem_common  # noqa: E402
import gem_eyes  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import fbm, jpeg_images  # noqa: E402
from zone6_common import (FPS, SIDES, TAU, Rx, Ry, Rz, _len, assign, find_action, ground_speed, mix, pulse, rgb,  # noqa: E402
	rot_x, rot_y, rot_z, sd_ellipsoid, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

PIECE = 10  # vertex kinds from here on: PIECE + number of the piece. The carapace is kind BODY.

# Right side; the left is its mirror. Legs: hip, knee, top of the tibia, ankle, ground under the toes, and thickness.
LEGS = {
	1: ((0.74, 1.40, 1.06), (1.36, 1.44, 1.62), (1.84, 1.58, 1.44), (2.16, 1.94, 0.40), (2.27, 2.12, 0), 0.140),
	2: ((0.80, 1.02, 1.08), (1.56, 0.93, 1.84), (2.14, 0.86, 1.61), (2.60, 0.82, 0.42), (2.77, 0.83, 0), 0.155),
	3: ((0.82, 0.66, 1.08), (1.60, 0.31, 1.94), (2.20, -0.02, 1.68), (2.66, -0.34, 0.44), (2.82, -0.44, 0), 0.172),
	4: ((0.78, 0.28, 1.10), (1.42, -0.36, 2.00), (1.88, -0.92, 1.72), (2.22, -1.56, 0.46), (2.32, -1.75, 0), 0.185),
}
ARM = ((0.66, 1.80, 1.08), (1.42, 2.17, 1.40), (1.62, 2.85, 1.30))  # shoulder, elbow, wrist
CLAW_TO = (1.22, 4.50, 1.12)  # where the claw points
CLAW = 1.13  # size of the claw
FINGER_GAP = 5  # degrees the claw stands open at rest
TAIL_AT, TAIL_LONG, TAIL_UP = (-1.98, 1.52), (0.62, 0.68, 0.76, 0.84, 0.80), (22, 48, 80, 117, 154)  # start; lengths; angle of each segment up from "straight back"
# Tergites, front edge of each and the end of the last: y, half width, height of the back.
BACK = [(0.72, 0.94, 1.90), (0.46, 1.02, 1.95), (0.14, 1.10, 1.99), (-0.24, 1.15, 2.01), (-0.68, 1.15, 2.01), (-1.12, 1.08, 1.98), (-1.58, 0.93, 1.89), (-2.08, 0.62, 1.72)]
EDGE = 1.36  # height of the tergites' side edges


def tail_joints():
	p = [np.array([0, *TAIL_AT])]
	for n, a in zip(TAIL_LONG, np.radians(TAIL_UP)):
		p.append(p[-1] + n * np.array([0, -math.cos(a), math.sin(a)]))
	return p


TAIL = tail_joints()


def unit_rows(v):
	return v / np.maximum(_len(v), 1e-9)[:, None]


def smooth_path(pts, n):
	"""n points along a Catmull-Rom curve through pts, and their share of the length (0..1)."""
	pts = np.asarray(pts, float)
	s = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
	q = np.linspace(0, s[-1], n)
	return np.array([[spline(v, list(zip(s, pts[:, k]))) for k in range(3)] for v in q])


def loft(path, rings, n=8, side=None, up=(0, 0, 1), box=1.0, caps=(True, True)):
	"""A tube. path: points of its middle; rings: (share of the length, half width, half height, how far up from the
	middle); box: below 1 the section gets squarer. side: fixed direction of the width (else from `up`).
	caps: which ends to close; the start of a limb is hidden in the piece before it."""
	P = np.asarray(path, float)
	s = np.concatenate([[0], np.cumsum(_len(np.diff(P, axis=0)))])
	at = lambda q: np.array([np.interp(q * s[-1], s, P[:, k]) for k in range(3)])
	V, F = [], []
	for t, w, h, *off in rings:
		c = at(t)
		d = unit(at(min(t + 0.03, 1)) - at(max(t - 0.03, 0)))
		x = unit(np.cross(d, up)) if side is None else unit(np.asarray(side, float) - np.dot(side, d) * d)
		z = np.cross(x, d)
		a = np.arange(n) / n * TAU + math.pi / n * (box < 1)
		q = lambda v: np.sign(v) * np.abs(v) ** box
		V += list(c + (off[0] if off else 0) * z + (w * q(np.sin(a)))[:, None] * x + (h * q(np.cos(a)))[:, None] * z)
	m = len(rings)
	for i in range(m - 1):
		for j in range(n):
			k = (j + 1) % n
			F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
	for i, end, shut in ((0, V[:n], caps[0]), (m - 1, V[-n:], caps[1])):
		if not shut:
			continue
		mid = np.mean(end, 0)
		V.append(mid + 0.42 * _len(end[0] - mid) * unit(P[-1] - P[-2] if i else P[0] - P[1]))  # a low dome
		F += [(i * n + j, i * n + (j + 1) % n, len(V) - 1) for j in range(n)]
	V = np.array(V)
	return V, outwards(V, F)


def outwards(V, F):
	"""Every face turned the way its neighbours are, the whole piece facing out."""
	import bmesh
	bm = bmesh.new()
	vs = [bm.verts.new(v) for v in V]
	for f in F:
		bm.faces.new([vs[i] for i in f])
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
	bm.verts.index_update()
	out = [tuple(v.index for v in f.verts) for f in bm.faces]
	bm.free()
	return out


def limb(a, b, r0, r1, swell=1.0, tall=1.0, n=12, bow=(0, 0, 0), box=1.0, up=(0, 0, 1), end=0.45, plain=False):
	"""A shell segment from joint a to joint b with round ends that reach a little past both joints. plain: mostly hidden."""
	a, b = np.asarray(a, float), np.asarray(b, float)
	d = unit(b - a)
	a, b = a - d * r0 * 0.55, b + d * r1 * 0.35
	mid = (a + b) / 2 + np.asarray(bow, float)
	belly, late, e = (0.40 + 0.60 * swell) * r0, (swell * 0.5 + 0.52) * r1, r1 / _len(b - a)
	rs = [(0.0, 0.56 * r0), (0.08, 0.86 * r0), (0.27, belly), (0.54, 0.5 * (belly + late) * 1.01), (0.79 - 0.2 * e, 0.4 * late + 0.6 * 1.07 * r1),
		(1 - 0.72 * e, 1.05 * r1), (1 - 0.26 * e, (0.60 * end + 0.58) * r1), (1.0, end * r1)]
	if plain:
		rs = [rs[0], rs[2], rs[5], rs[7]]
	elif n == 12 and box == 1:  # the straight shins do with one ring less
		del rs[3]
	return loft(smooth_path([a, mid, b], 17), [(t, r, r * tall) for t, r in rs], n, box=box, up=up, caps=(False, True))


class Pulmonoscorpius(gem_common.GemAnimal):
	SPECIES = "Pulmonoscorpius"
	VARIANTS = ["Black", "Amber", "Violet", "Sandy"]
	CLIPS = {"Idle": 72, "Walk": 20, "Run": 9, "Graze": 96, "Startle": 33, "Flee": 7, "Struggle": 24, "Exhausted": 72}
	VOXEL = 0.024
	LO, HI = (-3.1, -3.9, -0.05), (3.1, 4.9, 4.8)
	SIZE = ((5.2, 6.2), (7.6, 8.4), (4.3, 4.7))
	MAX_TRIS, MAX_KB, TEX_RES = 14000, 7168, 2048
	ACTION = (("Startle", (5, 10, 13, 17, 23), "side"), ("Flee", (0, 1, 3, 4, 6), "side"), *gem_common.GemAnimal.ACTION[2:])
	START_AIR = 0  # it rears up, it does not jump
	SOLE = 0.3
	EYE = dict(r=0.18, at=(0.60, 1.97, 1.69), gaze=(0.80, 0.56, 0.20))
	EYE_SEGS, LID_SEGS, EYE_UV = 14, 12, (3.0, 2.0)
	LID = dict(open=32, low=-50, close=56, low_close=18, angry=16)  # the outline of the eye at rest: a calm, level upper edge
	LID_KIT = dict(seg=10, cover=0.52, rise=0.22, angry=9)
	NECK = dict(at=(0, 1.62, 1.35), axis=(0, 1, -0.12), reach=1.6)
	HEAD_LOOK = (0, 0.15, -0.2, 2.5)
	LEGS = {f"{i}{s}": (f"Leg{i}{s}_Upper", f"Leg{i}{s}_Lower", f"Leg{i}{s}_Foot") for i in LEGS for s in "LR"}
	# Share of the loop a foot is down, studs it is swept back meanwhile, height of the step.
	GAITS = {c: dict(duty=d, exc=e, lift=h, phase={f"{i}{s}": (0.5 * ((i + (s == "R")) % 2) - 0.035 * (4 - i) * -1) % 1 for i in LEGS for s in "LR"})
		for c, d, e, h in (("Walk", 0.62, 1.05, 0.30), ("Run", 0.45, 1.10, 0.34), ("Flee", 0.43, 1.14, 0.38))}

	def __init__(self, voxel_scale=1.0):
		self.h = self.VOXEL * voxel_scale
		self.CLIPS = dict(self.CLIPS, Squint=Z.SQUINT_FRAMES)
		self.B, self.PARTS, self.pieces = dict(self.bones()), [], []
		self.eyes = {s: self.make_eye(sx) for s, sx in SIDES.items()}
		for s, e in self.eyes.items():
			for n in ("Lid" + s, "LidLow" + s):
				self.B[n] = (tuple(e["c"]), tuple(e["c"] + e["f"] * e["r"] * 1.6), "Head")
		self.legs = {}
		for key, (up, lo, ho) in self.LEGS.items():
			S, K, F, G = (Vector(self.B[n][k]) for n, k in ((up, 0), (lo, 0), (ho, 0), (ho, 1)))
			d = (F - S).normalized()
			self.legs[key] = dict(key=key, up=up, lo=lo, ho=ho, parent="Chest", front=True, fet=F, ground=Vector((G.x, G.y, 0)),
				pole=((K - S) - (K - S).dot(d) * d).normalized())
		self.arms = {}
		for s in SIDES:
			S, K, F = (Vector(self.B[f"{b}"][0]) for b in (f"Arm{s}_Upper", f"Arm{s}_Lower", f"Claw{s}"))
			d = (F - S).normalized()
			self.arms[s] = dict(up=f"Arm{s}_Upper", lo=f"Arm{s}_Lower", ho=f"Claw{s}", parent="Chest", fet=F, pole=((K - S) - (K - S).dot(d) * d).normalized())

	# -- rig --
	def claw_frame(self, sx):
		"""Columns: outwards, forwards, up along the claw; and the wrist."""
		m = np.array([sx, 1, 1])
		o = np.array(ARM[2]) * m
		f = unit(np.array(CLAW_TO) * m - o)
		x = unit(np.cross(f, (0, 0, 1))) * sx
		z = np.cross(x, f) * sx
		tilt = math.radians(16)  # the outer edge hangs a little
		return np.stack([math.cos(tilt) * x - math.sin(tilt) * z, f, math.cos(tilt) * z + math.sin(tilt) * x], 1), o

	def bones(self):
		B = {"Root": ((0, 0, 0), (0, 0.5, 0), None), "Hips": ((0, -1.6, 1.45), (0, -1.0, 1.47), "Root"),
			"Spine": ((0, -0.75, 1.47), (0, -0.1, 1.47), "Hips"), "Chest": ((0, 0.25, 1.47), (0, 0.7, 1.47), "Spine"),
			"Head": ((0, 0.72, 1.5), (0, 1.6, 1.55), "Chest"), "Jaw": ((0, 2.02, 1.30), (0, 2.5, 1.22), "Head")}
		for s, sx in SIDES.items():
			m = lambda p: (p[0] * sx, p[1], p[2])
			S, K, W = (m(p) for p in ARM)
			B[f"Arm{s}_Upper"], B[f"Arm{s}_Lower"] = (S, K, "Chest"), (K, W, f"Arm{s}_Upper")
			R, o = self.claw_frame(sx)
			B[f"Claw{s}"] = (W, tuple(o + CLAW * R @ (0, 0.7, 0)), f"Arm{s}_Lower")
			B[f"Claw{s}_Finger"] = (tuple(o + CLAW * R @ (0.17, 0.70, 0)), tuple(o + CLAW * R @ (0.12, 1.45, 0)), f"Claw{s}")
			for i, (hip, knee, _, ankle, toe, _) in LEGS.items():
				B[f"Leg{i}{s}_Upper"] = (m(hip), m(knee), "Chest")
				B[f"Leg{i}{s}_Lower"] = (m(knee), m(ankle), f"Leg{i}{s}_Upper")
				B[f"Leg{i}{s}_Foot"] = (m(ankle), m(toe), f"Leg{i}{s}_Lower")
		par = "Hips"
		for i in range(5):
			B[f"Tail{i + 1}"] = (tuple(TAIL[i]), tuple(TAIL[i + 1]), par)
			par = f"Tail{i + 1}"
		B["Sting"] = (tuple(TAIL[5]), tuple(TAIL[5] + [0, 0.5, -0.12]), par)
		return B

	# -- the carapace --
	def make_eye(self, sx):
		E, m = self.EYE, np.array([sx, 1, 1])
		f = unit(np.array(E["gaze"]) * m)
		u = unit(np.array([0, 0, 1.0]) - f[2] * f)
		return dict(sx=sx, c=np.array(E["at"]) * m, r=E["r"], f=f, u=u, s=np.cross(f, u))

	def carapace(self, P):
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		w = 0.96 - 0.25 * smoothstep(0.7, 2.2, y)  # narrower in front
		q = np.stack([x / w * 0.9, y, z + 0.16 * (x / w) ** 2 + 0.08 * smoothstep(1.2, 2.2, y)
			+ 0.055 * np.exp(-(x / 0.07) ** 2) * smoothstep(1.45, 0.9, y)], 1)  # the furrow behind the median eyes
		d = sd_roundbox(q, (0, 1.36, 1.62), (0.9, 0.78, 0.30), 0.24)
		d = -smin(-d, sd_ellipsoid(P, (0, 2.32, 1.62), (0.27, 0.27, 0.6)), 0.16)  # the notch
		d = -smin(-d, 0.93 * (z - 1.30 - 0.20 * smoothstep(1.35, 2.15, y)), 0.10)  # a thin plate in front, not a box
		d = smin(d, sd_ellipsoid(P, (0, 1.58, 1.87), (0.20, 0.34, 0.10)), 0.22)  # the hill of the median eyes
		for e in self.eyes.values():  # the swelling the large eye sits in, a little higher as a brow
			c = e["c"] - e["f"] * e["r"] * 0.62 + e["u"] * e["r"] * 0.10
			d = smin(d, sd_ellipsoid(P, c, np.full(3, e["r"] * 1.34)), 0.18)
			d = smin(d, sd_ellipsoid(P, c - [0.09 * e["sx"], 0.32, 0.05], (0.20, 0.52, 0.18)), 0.32)  # and runs out backwards in a soft ridge
		return d

	def sdf(self, P):
		"""The front of the body without its limbs: what the lids rest in and the noose goes round."""
		return np.minimum(self.carapace(P), sd_roundbox(P, (0, 1.2, 1.2), (0.62, 0.7, 0.34), 0.26))

	# -- the other pieces --
	def piece(self, name, VF, bone, look, a=None, b=None, uv=1.0):
		"""bone: a name, or P -> {bone: weight}. look: how it is painted. a, b: its two ends, for the paint."""
		V, F = VF
		self.pieces.append(dict(name=name, V=np.asarray(V, float), F=F, bone=bone, look=look, a=a, b=b, uv=uv))

	def pair(self, name, VF, bone, look, a, b, uv=1.0):
		"""A right-hand piece and its mirror image. {s} in the names becomes the side."""
		V, F = VF
		for s, sx in SIDES.items():
			m = np.array([sx, 1, 1])
			f = F if sx > 0 else [q[::-1] for q in F]
			self.piece(name.format(s=s), (np.asarray(V) * m, f), bone.format(s=s), look, np.asarray(a, float) * m, np.asarray(b, float) * m, uv)

	def field(self, fn, lo, hi, tris, symmetric=False, h=None):
		"""A piece from a distance field."""
		verts, quads = Z.surface_nets(fn, lo, hi, h or self.h)
		verts = Z.laplacian_smooth(verts, quads)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio, mod.use_symmetry, mod.symmetry_axis, mod.use_collapse_triangulate = tris / (len(me.polygons) * 2), symmetric, "X", True
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		V, F = np.array([v.co[:] for v in me2.vertices]), [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(ob)
		return V, F

	def tergite(self, i):
		(y0, w0, z0), (y1, w1, z1) = BACK[i], BACK[i + 1]
		side = np.array([-0.93, -1, -0.985, -0.9, -0.72, -0.42, 0, 0.42, 0.72, 0.9, 0.985, 1, 0.93])
		drop = np.array([1.1, 1.0, 0.80, 0.47, 0.19, 0.04, 0, 0.04, 0.19, 0.47, 0.80, 1.0, 1.1])
		u = np.linspace(0, 12, 19)  # more points across: a round outline
		side, drop = (np.array([spline(k, list(enumerate(v))) for k in u]) for v in (side, drop))
		long = y0 - y1
		V = []
		# (y, share of the way from front to rear, how far it stands out): tucked front, swell, rear edge, lip turned in
		for y, t, out in ((y0 + 0.08, 0, -0.035), (y0 - 0.45 * long, 0.45, 0.022), (y1 + 0.03, 0.95, 0.03), (y1 - 0.035, 1, 0.012), (y1 - 0.03, 1, -0.05)):
			w, z = w0 + (w1 - w0) * t + out, z0 + (z1 - z0) * t + out
			round_off = 0.10 * smoothstep(0.55, 1, t) * np.abs(side) ** 3  # rear corners swing forward
			V += [(w * a, y + r, z - (z - EDGE - 0.05 * t) * d) for a, d, r in zip(side, drop, round_off)]
		n = len(side)
		F = [(r * n + j, r * n + j + 1, (r + 1) * n + j + 1, (r + 1) * n + j) for r in range(4) for j in range(n - 1)]
		V = np.array(V)
		A = np.cross(V[F[n][1]] - V[F[n][0]], V[F[n][2]] - V[F[n][0]])
		return V, F if A @ (V[F[n][0]] - [0, V[F[n][0]][1], 1.4]) > 0 else [f[::-1] for f in F]

	def soft(self, P):
		"""The skin under the tergites bends between Hips, Spine and Chest."""
		a, b = smoothstep(-1.15, -0.45, P[:, 1]), smoothstep(-0.1, 0.5, P[:, 1])
		return {"Hips": 1 - a, "Spine": a * (1 - b), "Chest": a * b}

	def make_pieces(self):
		self.pieces = []
		add, pair = self.piece, self.pair
		# Trunk: soft skin, belly plate of the prosoma, tergites.
		ys = [0.86, 0.72, 0.4, 0.0, -0.45, -0.95, -1.4, -1.8, -2.04, -2.16]
		half = [0.55, 0.80, 0.94, 1.03, 1.07, 1.03, 0.9, 0.68, 0.5, 0.28]
		long = ys[0] - ys[-1]
		add("skin", loft([(0, ys[0], 1.4), (0, ys[-1], 1.46)], [((ys[0] - y) / long, w, 0.46 * min(1, (w / 1.0) ** 1.2) - 0.06 * (y < -1.3), -0.04 * (y < -1.3)) for y, w in zip(ys, half)], 12, side=(1, 0, 0), box=0.8), self.soft, "belly", np.array([0, 0.86, 1.4]), np.array([0, -2.16, 1.46]))
		V, F = self.pieces[-1]["V"], self.pieces[-1]["F"]
		self.pieces[-1]["F"] = [f for f in F if min(V[i][2] for i in f) < 1.62 or V[f[0]][1] < -1.9]
		add("breast", loft([(0, 0.4, 1.12), (0, 2.0, 1.16)], [(0, 0.4, 0.16), (0.08, 0.6, 0.24), (0.4, 0.66, 0.27), (0.75, 0.54, 0.25), (0.93, 0.42, 0.2), (1, 0.24, 0.1)], 12, box=0.8, caps=(False, True)), "Chest", "belly", np.array([0, 0.4, 1.1]), np.array([0, 2.0, 1.1]))
		for i in range(7):
			add(f"tergite{i + 1}", self.tergite(i), ("Chest", "Chest", "Spine", "Spine", "Spine", "Hips", "Hips")[i], "back", np.array([0, BACK[i][0], 1.9]), np.array([0, BACK[i + 1][0], 1.9]))
		# Median eyes: two small glossy balls.
		for sx in SIDES.values():
			c, q = np.array([sx * 0.105, 1.66, 0]), 0.062
			z = np.linspace(1.6, 2.2, 601)
			c[2] = z[np.argmax(self.carapace(np.stack([np.full(601, c[0]), np.full(601, c[1]), z], 1)) > 0)] - 0.022
			add("median", loft([c - [0, q, 0], c + [0, q, 0]], [(0.02, 0.3 * q, 0.3 * q), (0.2, 0.8 * q, 0.8 * q), (0.5, q, q), (0.8, 0.8 * q, 0.8 * q), (0.98, 0.3 * q, 0.3 * q)], 7), "Head", "median", c, c, 2.0)
		# Chelicerae: a box each with a fixed upper finger; the lower fingers hang on the Jaw.
		a, b = np.array([0.195, 1.80, 1.33]), np.array([0.20, 2.42, 1.30])
		pair("chelicera{s}", loft([a, b, (0.17, 2.62, 1.22), (0.155, 2.72, 1.10)], [(0, 0.14, 0.14), (0.15, 0.17, 0.175), (0.4, 0.185, 0.195), (0.58, 0.17, 0.175), (0.7, 0.125, 0.12, 0.03), (0.86, 0.075, 0.075, 0.01), (1, 0.02, 0.02)], 10, box=0.85, caps=(False, True)), "Head", "jaw", a, (0.155, 2.72, 1.10), 1.6)
		a, b = np.array([0.20, 2.06, 1.21]), np.array([0.175, 2.62, 1.06])
		pair("chelafinger{s}", loft([a, (0.2, 2.36, 1.10), b], [(0, 0.07, 0.05), (0.15, 0.115, 0.08), (0.5, 0.105, 0.075), (0.8, 0.065, 0.055), (1, 0.02, 0.02)], 8), "Jaw", "jaw", a, b, 1.6)
		# Pedipalps.
		S, K, W = (np.array(p) for p in ARM)
		pair("palpcoxa{s}", limb((0.34, 1.60, 1.04), S + [0.02, 0.02, 0], 0.18, 0.2, 1.05, n=10, plain=True), "Chest", "limb", (0.34, 1.60, 1.04), S)
		pair("palpfemur{s}", limb(S, K, 0.17, 0.205, 1.12, bow=(0.02, -0.03, 0.05), box=0.9), "Arm{s}_Upper", "claw", S, K)
		pair("palppatella{s}", limb(K, W, 0.205, 0.2, 1.28, bow=(0.07, 0, 0.02), box=0.9), "Arm{s}_Lower", "claw", K, W)
		R, o = self.claw_frame(1)

		bend = smooth_path([(-0.14, 0.68, 0), (-0.25, 0.98, 0), (-0.235, 1.24, 0), (-0.09, 1.51, 0)], 9)
		thick = np.interp(np.linspace(0, 1, 9), (0, 0.36, 0.68, 1), (0.20, 0.138, 0.086, 0.026))

		def palm(P):
			q = (P - o) @ R / CLAW
			d = sd_roundcone(q, (0, -0.05, 0), (0.0, 0.12, 0), 0.115, 0.155)
			d = smin(d, sd_ellipsoid(q, (-0.02, 0.38, 0), (0.43, 0.41, 0.29)), 0.16)  # broad near the wrist,
			d = smin(d, sd_ellipsoid(q, (-0.03, 0.68, 0), (0.33, 0.38, 0.24)), 0.18)  # narrower towards the fingers
			f = 9
			for a, b, r1, r2 in zip(bend[:-1], bend[1:], thick[:-1], thick[1:]):  # the fixed finger, one even curve
				f = np.minimum(f, sd_roundcone(q, a, b, r1, r2))
			d = smin(d, f, 0.07)
			return CLAW * smin(d, sd_ellipsoid(q, (0.19, 0.64, 0), (0.18, 0.21, 0.2)), 0.08)  # the socket of the finger
		mid = o + CLAW * R @ (0, 0.72, 0)
		pair("palm{s}", self.field(palm, mid - [1.05, 1.3, 0.7], mid + [1.05, 1.3, 0.7], 860, h=0.018 if self.h < 0.03 else 0.035), "Claw{s}", "claw", o, o + CLAW * R @ (-0.12, 1.5, 0))
		g = rot_z(-FINGER_GAP)  # opens outwards about the hinge
		hinge = np.array([0.17, 0.70, 0])
		w = lambda p: o + CLAW * R @ (hinge + g @ (np.array(p) - hinge))
		path = smooth_path([w(p) for p in ((0.15, 0.62, 0), (0.24, 0.92, 0), (0.165, 1.24, 0), (-0.075, 1.52, 0))], 25)
		pair("finger{s}", loft(path, [(0, 0.06, 0.07), (0.05, 0.12, 0.135), (0.16, 0.155, 0.17), (0.31, 0.142, 0.155), (0.46, 0.121, 0.131), (0.61, 0.097, 0.105), (0.75, 0.073, 0.079), (0.88, 0.047, 0.050), (1, 0.014, 0.014)], 12, up=R[:, 2]), "Claw{s}_Finger", "claw", path[0], path[-1])
		# Legs.
		for i, (hip, knee, top, ankle, toe, r) in LEGS.items():
			hip, knee, top, ankle, toe = (np.array(p, float) for p in (hip, knee, top, ankle, toe))
			B = f"Leg{i}{{s}}_"
			root = np.array([0.36, hip[1] + 0.03, 1.10])
			pair(f"coxa{i}{{s}}", limb(root, hip, r * 1.15, r * 1.2, 1.05, n=8, plain=True), "Chest", "limb", root, hip)
			pair(f"femur{i}{{s}}", limb(hip, knee, r * 0.95, r * 1.0, 1.25, 1.2, 14, bow=(0, 0, 0.05)), B + "Upper", "limb", hip, knee)
			pair(f"patella{i}{{s}}", limb(knee, top, r * 0.98, r * 0.86, 1.2, 1.12, 14, bow=(0, 0, 0.035)), B + "Lower", "limb", knee, top)
			pair(f"tibia{i}{{s}}", limb(top, ankle, r * 0.86, r * 0.62, 1.16, 1.08, end=0.70), B + "Lower", "limb", top, ankle)
			out = unit((toe - ankle) * [1, 1, 0])
			tip = toe - out * 0.07 + [0, 0, r * 0.42]
			pair(f"tarsus{i}{{s}}", loft(smooth_path([ankle - unit(tip - ankle) * r * 0.4, (ankle + tip) / 2 + out * 0.015, tip], 9), [(0, r * 0.4, r * 0.4), (0.3, r * 0.50, r * 0.50), (0.88, r * 0.46, r * 0.44), (1, r * 0.22, r * 0.22)], 8, caps=(False, True)), B + "Foot", "limb", ankle, tip)
			for k in (-1, 1):  # two small claws
				q = np.array([out[1], -out[0], 0]) * k
				p = [tip + q * r * 0.12, tip + out * 0.07 + q * r * 0.42 + [0, 0, 0.0], tip + out * 0.155 + q * r * 0.6 + [0, 0, -r * 0.40]]
				pair(f"toe{i}{{s}}", loft(smooth_path(p, 7), [(0, r * 0.2, r * 0.2), (0.5, r * 0.17, r * 0.19), (1, 0.008, 0.008)], 4, caps=(False, False)), B + "Foot", "tip", p[0], p[-1])
		# Tail: boxy segments with four soft keels, the bulb and the sting.
		wide = (0.335, 0.325, 0.315, 0.305, 0.29)
		for i, w in enumerate(wide):
			a, b = TAIL[i], TAIL[i + 1]
			d = unit(b - a)
			a, b = a - d * 0.10, b + d * 0.07
			add(f"tail{i + 1}", loft([a, b], [(q, w * k, w * k * 1.02) for q, k in ((0, 0.5), (0.05, 0.74), (0.13, 0.88), (0.28, 0.97), (0.70, 1.07), (0.92, 1.01), (0.98, 0.84), (1, 0.6))], 16, caps=(False, True), side=(-1, 0, 0), box=0.72), f"Tail{i + 1}", "tail", a, b)
		o = TAIL[5]
		path = smooth_path([o - [0, 0.09, 0.0], o + [0, 0.30, 0.03], o + [0, 0.60, -0.10], o + [0, 0.80, -0.34], o + [0, 0.84, -0.66]], 25)
		add("telson", loft(path, [(0, 0.10, 0.10), (0.035, 0.17, 0.17), (0.12, 0.235, 0.23), (0.24, 0.285, 0.285), (0.36, 0.28, 0.28), (0.47, 0.215, 0.215), (0.56, 0.14, 0.145), (0.66, 0.095, 0.10), (0.78, 0.068, 0.07), (0.9, 0.04, 0.04), (1, 0.008, 0.008)], 14, side=(-1, 0, 0), caps=(False, True)), "Sting", "sting", path[0], path[-1])

	def build_mesh(self):
		self.make_pieces()
		V, F = self.field(self.carapace, (-1.35, 0.3, 1.0), (1.35, 2.6, 2.25), 1150, True, 0.02 if self.h < 0.03 else 0.035)
		V, F = list(map(tuple, V)), list(F)
		self.kind, self.side, self.shells = [Z.BODY] * len(V), [""] * len(V), [("carapace", 0, len(V), 0, len(F))]
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			F += [tuple(len(V) + i for i in f) for f in ef]
			V += [tuple(float(x) for x in v) for v in ev]
			self.kind += ek
			self.side += [s] * len(ev)
		for k, p in enumerate(self.pieces):
			self.shells.append((p["name"], len(V), len(V) + len(p["V"]), len(F), len(F) + len(p["F"])))
			F += [tuple(len(V) + int(i) for i in f) for f in p["F"]]
			V += [tuple(v) for v in p["V"]]
			self.kind += [PIECE + k] * len(p["V"])
			self.side += [""] * len(p["V"])
		V = [(x, y, max(z, 0.0)) for x, y, z in V]
		self.kind, self.side = np.array(self.kind), np.array(self.side)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		me.shade_smooth()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		self.shade_grid(np.array(V), F)
		return ob

	def uv_scale(self, c):
		return 1.25

	def unwrap(self, ob):
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			k = self.kind[poly.vertices[0]]
			s = self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k in (Z.LID_UP, Z.LID_LOW) else 1.45 if k == Z.BODY else self.pieces[k - PIECE]["uv"]
			for li in poly.loop_indices:
				uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.0025)
		bpy.ops.object.mode_set(mode="OBJECT")

	# -- soft shadow between the pieces --
	def shade_grid(self, V, F):
		"""Distance to the nearest shell on a grid (negative inside a closed one), for the painted shadow in the joints."""
		h = self.grid_h = 0.045
		lo = self.grid_lo = np.array(self.LO) - 0.3
		n = np.ceil((np.array(self.HI) + 0.3 - lo) / h).astype(int)
		G = self.grid = np.full(n, 0.35, np.float32)
		for name, v0, v1, f0, f1 in self.shells:
			if name.startswith(("toe", "median")):  # too small for this grid: they would leave blots
				continue
			faces = [tuple(i - v0 for i in f) for f in F[f0:f1]]
			edges = [e for f in faces for e in zip(f, f[1:] + f[:1])]
			shut = len(edges) == len(set(edges)) and not set(edges) - {(b, a) for a, b in edges}
			tree = BVHTree.FromPolygons(V[v0:v1].tolist(), faces)
			a = np.maximum(((V[v0:v1].min(0) - 0.32 - lo) / h).astype(int), 0)
			b = np.minimum(((V[v0:v1].max(0) + 0.32 - lo) / h).astype(int) + 1, n)
			for idx in np.ndindex(*(b - a)):
				i = tuple(a + idx)
				p = Vector(lo + np.array(i) * h)
				at, nrm, _, d = tree.find_nearest(p, 0.33)
				if at is not None:
					G[i] = min(G[i], -d if shut and (p - at).dot(nrm) < 0 else d)
		self.grid = gaussian_filter(G, 0.8)

	def occlusion(self, P, N, reach=(0.08, 0.16, 0.3)):
		o = 0
		for d in reach:
			q = ((P + N * d - self.grid_lo) / self.grid_h).T
			o = o + np.clip(1 - map_coordinates(self.grid, q, order=1, mode="nearest") / d, 0, 1) / len(reach)
		return o

	# -- colour --
	COATS = {
		"Black": dict(shell=rgb(34, 44, 58), back=rgb(23, 31, 43), claw=rgb(29, 36, 48), limb=rgb(34, 42, 55), joint=rgb(116, 100, 94), belly=rgb(92, 84, 84), sting=rgb(120, 58, 32), tip=rgb(20, 18, 23), sheen=rgb(178, 208, 236), iris=rgb(40, 24, 18), lid=rgb(70, 82, 98)),
		"Amber": dict(shell=rgb(158, 80, 28), back=rgb(122, 56, 22), claw=rgb(164, 76, 26), limb=rgb(190, 116, 46), joint=rgb(236, 198, 134), belly=rgb(222, 172, 108), sting=rgb(104, 42, 22), tip=rgb(58, 26, 18), sheen=rgb(255, 232, 190), iris=rgb(42, 24, 16), lid=rgb(206, 138, 70)),
		"Violet": dict(shell=rgb(88, 74, 116), back=rgb(64, 52, 90), claw=rgb(80, 62, 108), limb=rgb(106, 92, 134), joint=rgb(196, 182, 200), belly=rgb(168, 156, 176), sting=rgb(80, 46, 88), tip=rgb(36, 26, 46), sheen=rgb(228, 220, 252), iris=rgb(42, 26, 24), lid=rgb(136, 122, 164)),
		"Sandy": dict(shell=rgb(178, 138, 80), back=rgb(122, 90, 56), claw=rgb(186, 140, 78), limb=rgb(198, 158, 98), joint=rgb(240, 216, 168), belly=rgb(228, 200, 150), sting=rgb(128, 76, 42), tip=rgb(68, 42, 30), sheen=rgb(255, 246, 222), iris=rgb(42, 26, 18), lid=rgb(168, 130, 82)),
	}

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=29, ring=self.IRIS, ball=rgb(26, 20, 24), lid_rgb=C["lid"])

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.now = K[K != Z.EYE]
		img = Z.Animal.paint_all(self, raster, variant)
		# A scorpion's eye: a glossy black bead. The band of lid that the kit painted on the ball stays.
		P, _, M, K, S = raster
		for e in self.eyes.values():
			m = M & (K == Z.EYE) & (S == e["sx"])
			q = unit_rows(P[m] - e["c"])
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			open_ = smoothstep(-1, 1, self.face["open"] - lon) * smoothstep(-1, 1, lon - self.face["low"])
			img[m] = mix(img[m], gem_eyes.ball(q, e), open_)
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def regions(self, P):
		return None

	def paint(self, P, N, region, variant):
		"""Every piece from its own length: a paler joint, broad soft growth bands, faint fine growth lines, a worn rear edge."""
		C, k = self.COATS[variant], self.now
		self.etched = 0.4 if variant in ("Amber", "Sandy") else 1.0  # at full depth the grooves of a light shell look like wood grain
		col = np.zeros((len(P), 3))
		if not hasattr(self, "memo"):
			f = lambda s, o=3, seed=0.0: fbm(P, s, o, seed).astype(np.float32)
			self.memo = dict(cloud=f(1.6), vein=f(5.5, 3, 1), dark=self.occlusion(P, N).astype(np.float32))
		cloud, vein, dark = (self.memo[n] for n in ("cloud", "vein", "dark"))
		up = N[:, 2]
		for i in np.unique(k):
			m = k == i
			p, n = P[m], N[m]
			args = (p, n, cloud[m], vein[m])
			if i < PIECE:
				col[m] = self.lacquer(C, self.look_carapace(C, *args), *args, None, None)
				continue
			q = self.pieces[i - PIECE]
			if q["look"] == "back":
				dark[m] = np.minimum(dark[m], 0.25)  # the plates shade each other in look_back; the legs move and leave no mark
			t = seg_t(p, q["a"], q["b"]) if _len(np.asarray(q["b"]) - q["a"]) > 0 else np.zeros(len(p))
			c = getattr(self, "look_" + q["look"])(C, *args, t, q)
			col[m] = c if q["look"] in ("belly", "median", "tip") else self.lacquer(C, c, p, n, cloud[m], vein[m], t, q)
		shade = 1.03 - 0.20 * smoothstep(0.1, -0.8, up)
		return col * (shade * (1 - 0.66 * np.clip(dark - 0.10, 0, 1)))[:, None]

	@staticmethod
	def lines(v, width):
		"""Thin lines at the whole numbers of v: 1 on the line; and the light lip beside it."""
		w = v - np.round(v)
		return np.exp(-(w / width) ** 2), np.exp(-((w - 2.1 * width) / width) ** 2)

	def etch(self, c, along, across, vein, cloud, on=1.0):
		"""Shallow lengthwise grooves (at the whole numbers of `along`) and faint growth lines (`across`)."""
		g, lip = self.lines(along + 0.2 * (vein - 0.5), 0.085)
		fade = smoothstep(0.36, 0.60, vein + 0.6 * (cloud - 0.5))
		r, _ = self.lines(across + 0.35 * (vein - 0.5), 0.13)
		return c * (1 - self.etched * on * (0.13 * g * fade - 0.06 * lip * fade + 0.055 * r * (1 - 0.6 * fade)))[:, None]

	def lacquer(self, C, c, p, n, cloud, vein, t, q):
		"""Polished cuticle: a broad soft light along the top with a brighter core, dark lower edges, fine grooves."""
		c = c * (1 + 0.16 * (cloud - 0.5) + 0.06 * (vein - 0.5))[:, None]
		streak = 0.88 + 0.24 * smoothstep(0.3, 0.7, vein)
		look = q["look"] if q else "carapace"
		if look == "carapace":
			x, y = p[:, 0], p[:, 1]
			c = self.etch(c, x / (0.96 - 0.25 * smoothstep(0.7, 2.2, y)) * 11 + 0.5, _len(np.stack([x / 0.95, (y - 1.35) / 0.86], 1)) * 13, vein, cloud)
			s = np.maximum(n @ unit((0.52, 0.25, 1.0)), n @ unit((-0.52, 0.25, 1.0)))
			broad, core, low = 1.25 * smoothstep(0.62, 1.0, s), 1.1 * smoothstep(0.92, 0.998, s), smoothstep(0.45, -0.2, n[:, 2])
			for e in self.eyes.values():  # keep the light off the rim of the eye
				far = smoothstep(1.15, 1.9, _len(p - e["c"]) / e["r"])
				broad, core = broad * far, core * far
		elif look == "back":
			i = int(q["name"][-1]) - 1
			x = p[:, 0] / max(BACK[i][1], BACK[i + 1][1])
			y = (BACK[i][0] - p[:, 1] + 0.10 * np.abs(x) ** 3 * smoothstep(0.3, 1, t)) / (BACK[i][0] - BACK[i + 1][0])
			c = self.etch(c, x * 12 + 0.5, y * 7, vein, cloud, smoothstep(0.92, 0.86, y))
			band = smoothstep(0.22, 0.52, y) * smoothstep(0.92, 0.66, y)
			broad = band * smoothstep(0.98, 0.35, np.abs(x))
			core = smoothstep(0.42, 0.56, y) * smoothstep(0.76, 0.62, y) * np.exp(-((np.abs(x) - 0.36) / 0.24) ** 2)
			low = smoothstep(0.62, 1.0, np.abs(x))
		else:
			a, b = np.asarray(q["a"], float), np.asarray(q["b"], float)
			d, L = unit(b - a), _len(b - a)
			sx = np.sign((a + b)[0]) or 1.0
			z = np.array([0, 0, 1.0])
			if look in ("tail", "sting"):
				z = np.cross((-1, 0, 0), d)  # the outside of the arch
			z = unit(z - z @ d * d)
			w = np.cross(d, z)
			w = w * (np.sign(w[0]) or 1) * sx  # outwards
			m = n - (n @ d)[:, None] * d
			m = unit_rows(m)
			if look in ("tail", "sting"):
				s = np.abs(m @ w) * 0.80 + (m @ z) * 0.60
			else:
				s = m @ unit(z + 0.30 * w)
			r = p - a
			turn = np.arctan2(r @ w, r @ z) / TAU
			c = self.etch(c, turn * (24 if q["name"].startswith("palm") else 14) + 0.5, t * L * 13, vein, cloud, smoothstep(0.06, 0.09, t) if q["name"].startswith(("palm", "finger")) else smoothstep(0.12, 0.16, t) * smoothstep(0.96, 0.93, t))
			ends = smoothstep(0.10, 0.26, t) * smoothstep(0.985, 0.80, t)
			broad, core, low = smoothstep(0.50, 1.0, s) * (0.35 + 0.65 * ends), (0.9 * smoothstep(0.945, 1.0, s) if q["name"].startswith("palm") else smoothstep(0.90, 0.99, s)) * ends, smoothstep(0.15, -0.75, m @ z)
		c = c * (1 - 0.42 * low)[:, None]
		c = mix(c, mix(np.minimum(c * 1.75, 1), C["sheen"], 0.35), np.clip(0.42 * broad, 0, 1))  # a deeper colour of its own first, then the light
		return mix(c, C["sheen"], np.clip(0.40 * core * streak, 0, 1))

	@staticmethod
	def growth(v, vein, broad=2.0, fine=9.0):
		"""1 +- soft bands along v (0..1 over the piece)."""
		v = v + 0.09 * (vein - 0.5)
		return 1 + 0.075 * np.sin(TAU * broad * v) + 0.022 * np.sin(TAU * fine * v) + 0.008 * np.sin(TAU * 2.7 * fine * v + 5 * vein)

	def segment(self, C, base, p, n, vein, t, broad=1.5, fine=8, wear=0.45, pale=0.10):
		"""One tube of shell: pale soft joint in front, deeper towards the far end, a worn rim."""
		c = base * self.growth(t, vein, broad, fine)[:, None]
		c = c * (1.06 - 0.16 * smoothstep(0.35, 0.95, t))[:, None]
		c = c * (1 - 0.45 * np.exp(-((t - pale * 1.12) / 0.018) ** 2))[:, None]  # a crisp dark edge against the soft joint
		c = mix(c, C["joint"], 0.8 * smoothstep(pale, pale * 0.86, t))
		return mix(c, C["joint"], 0.5 * wear * smoothstep(0.968, 0.98, t))

	def look_limb(self, C, p, n, cloud, vein, t, q):
		c = mix(np.tile(C["limb"], (len(p), 1)), C["belly"], 0.45 * smoothstep(0.1, -0.8, n[:, 2]))
		return self.segment(C, c, p, n, vein, t, 1.2, 6)

	def look_claw(self, C, p, n, cloud, vein, t, q):
		c = mix(np.tile(C["claw"], (len(p), 1)), C["limb"], 0.35 * smoothstep(0.0, -0.8, n[:, 2]))
		tip = q["name"].startswith(("palm", "finger"))
		c = self.segment(C, c, p, n, vein, t, 1.6, 9, 0 if tip else 0.45, 0.05 if tip else 0.12)
		if tip:  # fingers darken to the tip
			c = mix(c, C["tip"], 0.75 * (smoothstep(0.78, 1.0, t) if q["name"].startswith("palm") else smoothstep(0.55, 1.0, t)))
		return c

	def look_tip(self, C, p, n, cloud, vein, t, q):
		return mix(np.tile(C["claw"], (len(p), 1)), C["tip"], smoothstep(0, 0.6, t))

	def look_jaw(self, C, p, n, cloud, vein, t, q):
		c = mix(np.tile(C["limb"], (len(p), 1)), C["claw"], 0.4)
		c = c * self.growth(t, vein, 1.2, 6)[:, None]
		return mix(c, C["tip"], 0.85 * smoothstep(0.62, 0.9, t))

	def look_median(self, C, p, n, cloud, vein, t, q):
		c = np.tile(rgb(22, 17, 20), (len(p), 1))
		return mix(c, rgb(250, 248, 244), smoothstep(0.90, 0.95, n @ unit((0.25, 0.55, 0.8))))

	def look_tail(self, C, p, n, cloud, vein, t, q):
		a, b = np.asarray(q["a"]), np.asarray(q["b"])
		d = unit(b - a)
		z = np.cross((-1, 0, 0), d)  # away from the inside of the arch
		x, v = p[:, 0] / 0.29, (p - a) @ z / 0.29
		c = mix(np.tile(C["shell"], (len(p), 1)), C["back"], 0.6 * smoothstep(-0.2, 0.9, v))
		c = self.segment(C, c, p, n, vein, t, 1.3, 8)
		keel = np.exp(-((np.abs(x) - np.abs(v)) / 0.10) ** 2) * smoothstep(0.12, 0.25, t) * smoothstep(0.95, 0.82, t)
		return mix(c, C["sheen"], 0.16 * keel)

	def look_sting(self, C, p, n, cloud, vein, t, q):
		s = _len(p - np.asarray(q["a"])) / _len(np.asarray(q["b"]) - q["a"])
		c = mix(np.tile(C["shell"], (len(p), 1)), C["sting"], 0.65 * smoothstep(0.05, 0.6, s))
		c = c * self.growth(s, vein, 1.4, 7)[:, None]
		c = mix(c, C["joint"], 0.7 * smoothstep(0.10, 0.03, s))
		return mix(c, C["tip"], smoothstep(0.62, 0.92, s))

	def look_belly(self, C, p, n, cloud, vein, t, q):
		c = np.tile(C["belly"], (len(p), 1))
		if q["name"] == "skin":  # soft folds in the side skin, one to each tergite
			ys = np.array([b[0] for b in BACK])
			d = np.abs(p[:, 1, None] - ys[None] + 0.03 * (vein[:, None] - 0.5)).min(1)
			c = c * (1 - 0.20 * smoothstep(0.09, 0.0, d))[:, None]
			c = mix(c, C["joint"], 0.35 * smoothstep(0.6, 0.1, np.abs(n[:, 2])))
		return c * self.growth(t, vein, 1, 7)[:, None]

	def look_back(self, C, p, n, cloud, vein, t, q):
		i = int(q["name"][-1]) - 1
		x = np.abs(p[:, 0]) / max(BACK[i][1], BACK[i + 1][1])
		y = (BACK[i][0] - p[:, 1] + 0.10 * x ** 3 * smoothstep(0.3, 1, t)) / (BACK[i][0] - BACK[i + 1][0])
		c = mix(np.tile(C["back"], (len(p), 1)), C["shell"], 0.55 * smoothstep(0.5, 1.0, x))
		c = c * self.growth(y, vein, 1.0, 6)[:, None]
		c = c * (1 - 0.22 * smoothstep(0.30, 0.0, y))[:, None]  # in the shade of the plate before it
		c = mix(c, C["shell"], 0.45 * smoothstep(0.62, 0.86, y))
		edge = smoothstep(0.965, 0.98, y)
		c = c * (1 - 0.40 * np.exp(-((y - 0.95) / 0.022) ** 2))[:, None]
		return mix(c, C["joint"], np.maximum(0.30 * edge, 0.25 * smoothstep(0.95, 1.0, x)))

	def look_carapace(self, C, p, n, cloud, vein):
		x, y = np.abs(p[:, 0]), p[:, 1]
		c = mix(np.tile(C["back"], (len(p), 1)), C["shell"], 0.75 * smoothstep(1.0, 1.9, y + 0.35 * x + 0.3 * (cloud - 0.5)))
		# Growth bands run round the plate, parallel to its edge.
		r = _len(np.stack([x / 0.95, (y - 1.35) / 0.86], 1))
		c = c * self.growth(r, vein, 1.6, 5)[:, None]
		c = c * (1 - 0.30 * np.exp(-(p[:, 0] / 0.035) ** 2) * smoothstep(1.42, 1.2, y) * smoothstep(0.55, 0.75, y))[:, None]
		c = mix(c, C["joint"], 0.30 * smoothstep(1.50, 1.40, p[:, 2] + 0.05 * (vein - 0.5)) * smoothstep(1.8, 1.5, y))
		c = mix(c, C["belly"], 0.6 * smoothstep(-0.2, -0.8, n[:, 2]))
		for e in self.eyes.values():  # a pale rim round the large eye, dark right against it
			d = _len(p - e["c"]) / e["r"]
			c = mix(c, C["lid"], 0.32 * smoothstep(1.9, 1.25, d))
			c = mix(c, C["tip"], 0.7 * smoothstep(1.13, 1.04, d))
		return c

	# -- weights: each piece on its own bone --
	def skin(self, ob, arm):
		P = np.array([v.co[:] for v in ob.data.vertices])
		groups = {b: ob.vertex_groups.new(name=b) for b in self.B}
		groups["Head"].add([int(i) for i in np.nonzero((self.kind == Z.BODY) | (self.kind == Z.EYE))[0]], 1.0, "REPLACE")
		for s in SIDES:
			for kind, b in ((Z.LID_UP, "Lid"), (Z.LID_LOW, "LidLow")):
				groups[b + s].add([int(i) for i in np.nonzero((self.kind == kind) & (self.side == s))[0]], 1.0, "REPLACE")
		for k, p in enumerate(self.pieces):
			idx = np.nonzero(self.kind == PIECE + k)[0]
			if isinstance(p["bone"], str):
				groups[p["bone"]].add([int(i) for i in idx], 1.0, "REPLACE")
				continue
			for b, w in p["bone"](P[idx]).items():
				for i, v in zip(idx, w):
					if v > 0.005:
						groups[b].add([int(i)], float(v), "REPLACE")
		mod = ob.modifiers.new("Armature", "ARMATURE")
		mod.object = arm
		ob.parent = arm

	# -- movement --
	def solve_limb(self, basis, P, leg, F, R):
		"""Two-bone IK: the joint at F, bending the way it does at rest; the last bone turned by R (world) from its rest."""
		rig = self.rig
		M0 = rig.frame0(P, leg["up"])
		S = M0.translation.copy()
		L1, L2 = rig.length[leg["up"]], rig.length[leg["lo"]]
		v = F - S
		d = max(min(v.length, (L1 + L2) * 0.998), abs(L1 - L2) + 0.02)
		self.short = max(self.short, v.length - d)
		n = v.normalized()
		a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		pole = leg["pole"] - leg["pole"].dot(n) * n
		K, F = S + n * L1 * math.cos(a) + pole.normalized() * L1 * math.sin(a), S + n * d
		for b, M, to in ((leg["up"], M0, K - S), (leg["lo"], None, F - K)):
			M = M or rig.frame0(P, b)
			r3 = M.to_3x3()
			q = (r3 @ Vector((0, 1, 0))).rotation_difference(to.normalized())
			basis[b] = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
			P[b] = M @ basis[b]
		M2 = rig.frame0(P, leg["ho"])
		basis[leg["ho"]] = (M2.to_3x3().inverted() @ R @ rig.rest[leg["ho"]].to_3x3()).to_4x4()
		P[leg["ho"]] = M2 @ basis[leg["ho"]]

	def step(self, g, leg, t):
		"""Where the ankle is in a gait, and how far the foot is folded (degrees)."""
		u = (t - g["phase"][leg["key"]]) % 1.0
		i, out = int(leg["key"][0]) - 1, 1 if leg["fet"].x > 0 else -1
		k = g.get("spread", 1.0)  # neighbours swing past each other: first and last further apart, the third further out
		at = leg["fet"] + Vector((out * k * (0.04, -0.08, 0.10, -0.02)[i], k * (0.07, 0.01, -0.06, -0.15)[i], 0))
		if u < g["duty"]:
			return at + Vector((0, g["exc"] * (0.5 - u / g["duty"]), 0)), 0.0
		s = (u - g["duty"]) / (1 - g["duty"])
		# The foot leaves and meets the ground at the speed of the ground.
		e = Z.ease(s) if s in (0, 1) else spline(s, [(0, 0), (0.12, 0.03), (0.5, 0.5), (0.88, 0.97), (1, 1)])
		up = math.sin(math.pi * s) ** 1.3
		return at + Vector((0.10 * out * up, g["exc"] * (e - 0.5), g["lift"] * up)), 26 * up

	def pose(self, clip, f):
		if clip == "Squint":
			return Z.Animal.pose(self, clip, f)
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		self.short = 0.0
		A, legs, arms = self.act(clip, t, t * n)
		rig = self.rig
		basis = {b: rig.basis(b, *v) for b, v in A.items()}
		P = rig.fk(basis)
		for key, leg in self.legs.items():
			sx = 1 if leg["fet"].x > 0 else -1
			if clip in self.GAITS:
				F, fold = self.step(self.GAITS[clip], leg, t)
			else:
				off, fold = legs.get(key, ((0, 0, 0), 0))
				F = leg["fet"] + Vector((sx * off[0], off[1], off[2]))
			axis = Vector((leg["ground"].y - leg["fet"].y, -(leg["ground"].x - leg["fet"].x), 0)).normalized()  # folds the foot under
			self.solve_limb(basis, P, leg, F, Matrix.Rotation(math.radians(fold), 3, axis))
		M = P["Chest"] @ rig.rest["Chest"].inverted()
		for s, arm in self.arms.items():
			sx = SIDES[s]
			(x, y, z), (turn, pitch, roll), gap = arms[s]  # wrist moved out, forward, up; claw turned in, up, rolled out
			R = M.to_3x3() @ Rz(sx * turn) @ Rx(pitch) @ Ry(sx * roll)
			self.solve_limb(basis, P, arm, M @ (arm["fet"] + Vector((sx * x, y, z))), R)
			axis = Vector(self.claw_frame(sx)[0][:, 2])
			basis[f"Claw{s}_Finger"] = rig.basis(f"Claw{s}_Finger", Matrix.Rotation(math.radians(-sx * (max(gap, 0) - FINGER_GAP)), 3, axis))
		return basis

	def tail(self, A, curl=(0, 0, 0, 0, 0, 0), lean=(0, 0, 0, 0, 0, 0), turn=0.0):
		"""curl: degrees each joint bends further over the back; lean: to the animal's right."""
		for i, (c, l) in enumerate(zip(curl, lean)):
			A["Sting" if i == 5 else f"Tail{i + 1}"] = (Rz(turn if i == 0 else 0) @ Ry(l) @ Rx(-c), None)

	def act(self, clip, t, f):
		"""One frame: {bone: (rotation, translation)}, {leg: ((out, forward, up), fold)}, {arm: (wrist, claw, gap)}."""
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		q = lambda *p: spline(f, p)
		A, legs, still = {}, {}, ((0, 0, 0), (0, 0, 0), FINGER_GAP)
		arms = {"L": still, "R": still}
		wave = lambda size, n=1, ph=0.0: [size * s(n, ph - 0.07 * i) for i in range(6)]
		if clip == "Idle":
			br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
			A["Hips"] = (Rx(0.5 * s(1)) @ Ry(0.8 * s(1, 0.2)), (0.03 * s(1), 0, 0.02 * br))
			A["Spine"] = (Rx(-0.5 * br), (0, 0, 0.012 * br))
			A["Head"] = (Rx(1.2 * s(1, 0.3)) @ Rz(1.5 * s(1, 0.1)), None)
			nib = max(pulse(t, 0.25, 0.05), pulse(t, 0.36, 0.05), pulse(t, 0.8, 0.05))
			A["Jaw"] = (Rx(-13 * nib), None)
			self.tail(A, [1.5 * s(1, 0.1 - 0.06 * i) for i in range(6)], wave(1.8))
			for d, ph, at in (("L", 0.0, 0.58), ("R", 0.35, 0.12)):
				arms[d] = ((0.04 * s(1, ph), 0.05 * s(1, ph + 0.2), 0.05 * s(1, ph + 0.4)), (3 * s(1, ph), 3 * s(1, ph + 0.3), 0), FINGER_GAP + 9 * pulse(t, at, 0.09) - 10 * pulse(t, at + 0.14, 0.07))
			legs["1R"] = ((0, 0.10 * pulse(t, 0.52, 0.07), 0.16 * pulse(t, 0.52, 0.07)), 10 * pulse(t, 0.52, 0.07))
		elif clip in self.GAITS:
			k = dict(Walk=0, Run=1, Flee=2)[clip]
			A["Hips"] = (Rx((0, -1, -1.5)[k] + 0.6 * s(2)) @ Rz((1.6, 1.8, 2.0)[k] * s(1)) @ Ry((1.0, 1.4, 1.6)[k] * s(1, 0.25)), (0.03 * s(1), 0, (0, -0.06, -0.10)[k] + (0.018, 0.03, 0.035)[k] * s(2)))
			A["Chest"] = (Rz((-1.4, -1.6, -1.8)[k] * s(1)), None)
			A["Head"] = (Rx((0, 1, 2)[k]) @ Rz(0.6 * s(1)), None)
			A["Jaw"] = (Rx((0, -4, -14)[k]), None)
			if k == 0:
				self.tail(A, [1.2 * s(2, -0.06 * i) for i in range(6)], wave(2.6))
				arm = lambda ph: ((0.02 * s(1, ph), 0.06 * s(1, ph), 0.10 + 0.04 * s(2, ph)), (2 * s(1, ph), 4 + 2 * s(2, ph), 0), 24)
			elif k == 1:
				self.tail(A, [c + 1.6 * s(2, -0.06 * i) for i, c in enumerate((3, 2, 0, 0, 0, 0))], wave(2.8))
				arm = lambda ph: ((-0.10, -0.08 + 0.05 * s(1, ph), 0.16 + 0.05 * s(2, ph)), (9, 6 + 2 * s(2, ph), 0), 14)
			else:  # the tail stands higher, the sting ready
				self.tail(A, [c + 1.8 * s(2, -0.06 * i) for i, c in enumerate((22, 8, -6, -12, -8, 0))], wave(3.0))
				arm = lambda ph: ((-0.14, -0.12 + 0.05 * s(1, ph), 0.24 + 0.05 * s(2, ph)), (13, 8 + 2 * s(2, ph), 0), 22)
			arms = {"L": arm(0.0), "R": arm(0.5)}
		elif clip == "Graze":
			# The front sinks; the right claw picks something up, holds it at the chelicerae, and goes for more.
			low = 0.5 + 0.5 * pulse(t, 0.12, 0.35)
			A["Hips"] = (Rx(-6 - 2.5 * low), (0, 0.05, -0.16 - 0.05 * low))
			A["Head"] = (Rx(-3 * low + 1.2 * s(4)), None)
			eat = smoothstep(0.34, 0.42, t) * smoothstep(0.93, 0.84, t)
			A["Jaw"] = (Rx(-(4 + 20 * eat * (0.5 + 0.5 * s(12)))), None)
			self.tail(A, [4 + 1.5 * s(1, -0.06 * i) for i in range(6)], wave(2.2))
			held = smoothstep(0.20, 0.38, t) * smoothstep(1.0, 0.82, t)
			dip = pulse(t, 0.12, 0.11)
			lerp = lambda a, b: tuple(x + (y - x) * held for x, y in zip(a, b))
			tug = eat * s(6)
			arms["R"] = (lerp((-0.05, 0.06, 0.08 - 0.10 * dip), (0.02, 0.23 + 0.02 * tug, -0.02)), lerp((2, 9 - 3 * dip, 0), (76 + 3 * tug, 4, 0)), FINGER_GAP + 14 * pulse(t, 0.05, 0.08) - 13 * smoothstep(0.08, 0.14, t) * smoothstep(0.97, 0.84, t))
			arms["L"] = ((0.05, 0.03, 0.07 + 0.02 * s(1)), (-3, 9 + 1.5 * s(1), 0), FINGER_GAP + 4 * s(1))
		elif clip == "Startle":
			up = q((0, 0), (3, -0.18), (8, 1), (12, 1.04), (20, 0.98), (27, 0.25), (33, 0))
			A["Hips"] = (Rx(17 * up), (0, -0.10 * up, 0.06 * up))
			A["Chest"] = (Rx(5 * up), None)
			A["Head"] = (Rx(5 * up) @ Rz(4 * math.sin(f * 0.9) * max(up, 0) ** 2), None)
			A["Jaw"] = (Rx(-26 * max(up, 0)), None)
			shake = 2.5 * math.sin(f * 1.7) * max(up, 0)
			calm = 1 - smoothstep(0, 6, f) * smoothstep(33, 26, f)  # it starts from the first frame of Idle and ends in it
			A["Hips"] = (A["Hips"][0] @ Ry(0.8 * calm * s(0, 0.2)), A["Hips"][1])
			A["Head"] = (A["Head"][0] @ Rx(1.2 * calm * s(0, 0.3)) @ Rz(1.5 * calm * s(0, 0.1)), None)
			self.tail(A, [c * up + shake + 1.5 * calm * s(0, 0.1 - 0.06 * i) for i, c in enumerate((12, 4, -6, -14, -12, -22))], [0.8 * shake + calm * w for w in wave(1.8, 0)])
			idle = self.act("Idle", 0.0, 0.0)[2]
			snap = q((0, 0), (8, 1), (13, 1), (15, 0.2), (17, 1), (21, 0.9), (26, 0), (33, 0))
			for d in SIDES:
				move, turn = (tuple(a * up + b * calm for a, b in zip(*p)) for p in (((0.32, -0.16, 0.58), idle[d][0]), ((-16, 20, -14), idle[d][1])))
				arms[d] = (move, turn, FINGER_GAP + 27 * snap)
			for i, k in ((1, 1.0), (2, 0.35)):
				for d, ph in (("L", 0.0), ("R", 1.3)):
					h = max(up, 0) * k
					legs[f"{i}{d}"] = ((0.10 * h, 0.25 * h + 0.05 * h * math.sin(f * 0.8 + ph), (0.85 + 0.08 * math.sin(f * 0.9 + ph)) * h), 18 * h)
		elif clip == "Struggle":
			tug = 0.5 + 0.5 * s(2)
			A["Hips"] = (Rx(5 * tug - 2) @ Rz(5 * s(1)) @ Ry(3.5 * s(1, 0.2)), (0.10 * s(1), -0.12 - 0.17 * tug, -0.06 + 0.06 * tug))
			A["Chest"] = (Rx(3 * tug) @ Rz(-3 * s(1)), None)
			A["Head"] = (Rx(4 * tug) @ Rz(5 * s(1, 0.12)), None)
			A["Jaw"] = (Rx(-12 - 10 * s(3)), None)
			self.tail(A, [c + 5 * s(2, -0.05 * i) for i, c in enumerate((8, 4, 0, -5, -6, -6))], [9 * s(1, 0.15 - 0.05 * i) for i in range(6)], 7 * s(1, 0.1))
			for d, ph in (("L", 0.0), ("R", 0.5)):
				arms[d] = ((0.05 + 0.08 * s(1, ph), -0.05 + 0.08 * s(1, ph + 0.25), 0.24 + 0.18 * s(1, ph)), (-6 + 9 * s(1, ph + 0.1), 6 + 9 * s(1, ph), 0), 24 - 20 * math.cos(TAU * (3 * t + ph)))
			for i in LEGS:  # small steps to hold its ground
				for d in SIDES:
					h = pulse(t, (0.5 * ((i + (d == "R")) % 2) + 0.06 * i) % 1, 0.13)
					legs[f"{i}{d}"] = ((0, 0, 0.13 * h), 10 * h)
		elif clip == "Exhausted":
			br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
			A["Hips"] = (Rx(-1.5 + 0.5 * s(1)), (0.02 * s(1), 0, -0.72 + 0.05 * br))
			A["Spine"] = (Rx(-1.2 * br), (0, 0, 0.05 * br))
			A["Head"] = (Rx(-3 + 2 * br), None)
			A["Jaw"] = (Rx(-7 - 7 * br), None)
			self.tail(A, [c + 0.8 * br for c in (-34, -28, -22, -20, -16, -14)], [2, 5, 6, 6, 5, 4], -10 + 2 * s(1))
			legs = {f"1{d}": ((0.05, 0.20, 0), 0) for d in SIDES}
			for d, ph in (("L", 0.0), ("R", 0.2)):
				arms[d] = ((0.06, 0.04, -0.03 - 0.03 * br), (6, 6 + 1.5 * br, 0), 9 + 4 * br)
		else:
			raise KeyError(clip)
		return A, legs, arms

	# -- checks --
	def pose_verts(self, clip, f):
		b = self.pose(clip, f)
		for pb in self.arm.pose.bones:
			pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))
		bpy.context.view_layer.update()
		return Z.eval_verts(self.ob)

	def self_check(self, clips=None, every=1, tol=0.05):
		"""Pieces that enter each other in a clip and don't at rest; limbs that fall short; the sting's height over the back."""
		F = [tuple(p.vertices) for p in self.ob.data.polygons]
		family = lambda n: ("leg" + "".join(c for c in n if c.isdigit()) + n[-1] if n.startswith(("coxa", "femur", "patella", "tibia", "tarsus", "toe")) else
			"arm" + n[-1] if n.startswith(("palp", "palm", "finger")) else "tail" if n.startswith(("tail", "telson")) else "mouth" if n.startswith("chel") else "trunk")
		groups = {}
		for name, v0, v1, f0, f1 in self.shells:
			if name == "median":
				continue
			g = groups.setdefault(family(name), [[], [], []])
			moving = not name.startswith(("coxa", "palpcoxa", "tail1", "tail2", "femur", "palpfemur"))
			g[0] += list(range(v0, v1)) if moving else []
			g[1].append((v0, v1, f0, f1))
		pairs = [(a, b) for a in groups for b in groups if a != b and a != "trunk" and not {a, b} == {"mouth", "trunk"}]

		def clashes(V):
			lo = {g: np.min([V[a:b].min(0) for a, b, *_ in x[1]], 0) for g, x in groups.items()}
			hi = {g: np.max([V[a:b].max(0) for a, b, *_ in x[1]], 0) for g, x in groups.items()}
			trees, out = {}, {}
			for a, b in pairs:
				idx = np.array(groups[a][0])
				idx = idx[np.all((V[idx] > lo[b]) & (V[idx] < hi[b]), 1)]
				for shell in groups[b][1] if len(idx) else ():
					v0, v1, f0, f1 = shell
					near = idx[np.all((V[idx] > V[v0:v1].min(0)) & (V[idx] < V[v0:v1].max(0)), 1)]
					if not len(near):
						continue
					if shell not in trees:
						trees[shell] = BVHTree.FromPolygons(V[v0:v1].tolist(), [tuple(i - v0 for i in f) for f in F[f0:f1]])
					for i in near:
						at, nrm, _, d = trees[shell].find_nearest(Vector(V[i]))
						if at is not None and (Vector(V[i]) - at).dot(nrm) < 0 and d > out.get((a, b), 0):
							out[a, b] = d
			return out
		bad = []
		# One entry of the vertex list per mesh vertex: validate() must not have dropped any.
		assert len(self.ob.data.vertices) == self.shells[-1][2] and len(F) == self.shells[-1][4], "the mesh lost vertices or faces"
		rest = clashes(np.array([v.co[:] for v in self.ob.data.vertices]))
		for (a, b), d in rest.items():
			if d > tol:
				bad.append(f"rest: {a} is {d:.2f} inside {b}")
		back = max(b[2] for b in BACK)
		sting = np.arange(*next(x[1:3] for x in self.shells if x[0] == "telson"))
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			worst, short, high = {}, 0.0, 99.0
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				short = max(short, self.short)
				if V[:, 2].min() < -0.03:
					i = int(V[:, 2].argmin())
					name = next(x[0] for x in self.shells if x[1] <= i < x[2]) if i >= self.shells[1][1] else "carapace"
					worst["ground", name] = max(worst.get(("ground", name), (0, 0)), (float(-V[i, 2]), f))
				for k, d in clashes(V).items():
					if d > max(tol, rest.get(k, 0) + 0.02):
						worst[k] = max(worst.get(k, (0, 0)), (d, f))
				M = np.array(self.arm.pose.bones["Spine"].matrix @ self.rig.rest["Spine"].inverted())
				q = np.c_[V[sting], np.ones(len(sting))] @ np.linalg.inv(M).T
				over = (q[:, 1] > -2.2) & (np.abs(q[:, 0]) < 1.2)
				if over.any():
					high = min(high, float(q[over, 2].min()) - back)
			if high < 0.5:
				bad.append(f"{clip}: the sting comes within {high:.2f} of the back")
			if short > 0.03 and clip != "Startle":
				bad.append(f"{clip}: a limb falls {short:.2f} short")
			bad += [f"{clip}: {a} is {d:.2f} inside {b} at frame {f}" for (a, b), (d, f) in worst.items()]
			print(f"  {clip}: sting {'behind the back' if high > 90 else f'{high:.2f} over the back'}, limbs at most {short:.3f} short", flush=True)
		print("\n".join("  WRONG " + b for b in bad) if bad else "  nothing cuts in, goes into the ground or falls short", flush=True)
		return bad

	def export_all(self):
		if self.self_check():
			raise SystemExit("fix these first")
		paths = super().export_all()
		for p in paths:
			jpeg_images(p)
		return paths

	def motion_checks(self, arm, ob, errors):
		super().motion_checks(arm, ob, errors)
		# Every foot on its own: while its lowest point is down it moves back with the ground.
		rest = np.array([v.co[:] for v in ob.data.vertices])
		for clip, g in self.GAITS.items():
			assign(arm, find_action(clip))
			V = []
			for f in range(self.CLIPS[clip] + 1):
				bpy.context.scene.frame_set(f)
				V.append(Z.eval_verts(ob))
			v, slip, side, down = ground_speed(g, self.CLIPS[clip]) / FPS, 0.0, 0.0, []
			for leg in self.legs.values():
				own = np.nonzero((rest[:, 2] < 0.04) & (_len(rest[:, :2] - np.array(leg["ground"][:2])) < 0.3))[0]
				down.append(0)
				for a, b in zip(V, V[1:]):
					i = own[(a[own, 2] < 0.012) & (b[own, 2] < 0.012)]
					down[-1] += len(i) > 0
					if len(i):
						slip, side = max(slip, float(np.abs(b[i, 1] - a[i, 1] + v).max())), max(side, float(np.abs(b[i, 0] - a[i, 0]).max()))
			print(f"Pulmonoscorpius {clip}: {v * FPS:.2f} studs/s, planted feet slip {slip:.4f} along and {side:.4f} across a frame; frames down per foot {min(down)} to {max(down)}", flush=True)
			if max(slip, side) > 0.03:
				errors.append(f"{clip}: feet slide ({slip:.3f}, {side:.3f})")

	def draft(self, args):
		super().draft(args)
		if "--check" in args:
			self.self_check(every=3 if "--fast" in args else 1)

	def view(self, name):
		c = np.array([0, 0.45, 1.6])
		d = unit(dict(side=(1, 0.02, 0.12), q=(0.72, 0.75, 0.38), front=(0.02, 1, 0.16), top=(0.03, 0.03, 1), back=(0.6, -0.75, 0.42))[name])
		return Z.camera(tuple(c + d * 24), tuple(c), lens=85)


def diamond():
	"""finishes.py with more facets: its usual number, spread over forty pieces, leaves the legs as needles."""
	import finishes
	finishes.FACETS, finishes.MOST_FACETS, finishes.FACE_FACETS = 3300, 5200, 500
	finishes.bake_animal("Pulmonoscorpius_Black")
	finishes.export_stone("Pulmonoscorpius_Black", "Pulmonoscorpius")


if __name__ == "__main__":
	if "--diamond" in sys.argv:  # after the export
		diamond()
	else:
		gem_common.main(Pulmonoscorpius)
