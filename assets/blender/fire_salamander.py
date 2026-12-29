"""Farmerville fire salamander generator (Blender 5.x, run as a Python module): a legend of World 2's Lava Fields.

    /tmp/bvenv/bin/python assets/blender/fire_salamander.py --preview     # options in zone6_common.py, --mouth and --near

A legend-sized Salamandra salamandra, about 9 studs long and 1.75 high. Measured from walking animals (Org. Biol.
obaa015) and photos of S. algira: head 1/6 of the length (here nearly 1/5), 1.2 times as long as wide, 0.45 as deep as
long, snout half as deep as the head at the eyes, eyes 0.3 of the head behind the snout's tip and a third out of its upper
side; belly a quarter of the trunk's depth above the ground; tail 0.44 of the length; front to hind legs 0.34 of it.

The body from tail tip to snout is one loft (BODY_LINE), the mouth is cut open along the lips with dino_common.py's
cut_mouth. The skin is an amphibian's: moist and rubbery, with irregular creases, grooves down the flanks and tail, loose
folds at throat, neck and limbs and a leathery grain (relief()). Molten lava breaks out of it: wide jagged stripes
(STRIPES), few and long branching cracks (cracks()) and a glow under belly and throat. The eyes are the
real animal's: big, bulging and glossy, nearly black, with a large round pupil, a thin dark rim and fleshy lids.
No scales, pores, warts or spots.

Besides the colour it writes one normal, one shine (roughness) and one glow picture for all colours into assets/textures
(FireSalamander_normal, _mr, _glow) and puts them into the four files. fire_finishes.py packs those together
(combine_variants.py would leave them out) and makes the gold and the diamond.

Clips (24 fps): Idle 72 (the throat pumps), Walk 34 and Run 18 (diagonal pairs, the body bending in an S), Graze 96,
Startle 33 (rises on its front legs, tail lifted, mouth open), Flee 13, Struggle 24, Exhausted 72 (flat on its
belly), Squint 48.
"""

from __future__ import annotations

import math
import os
import sys
import io
import json
import struct
from collections import defaultdict

import bpy  # first: it brings mathutils
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dino_common as D  # noqa: E402
import zone6_common as Z  # noqa: E402
from dino_common import MOUTH, PIECE, fbm, monotone  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, main, mix, rgb, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402
from w2z8_common import close_mouth  # noqa: E402

# The outline: y, half width, top, bottom, squareness (2: an ellipse).
SNOUT = 3.93
BODY_LINE = [
	(-5.08, 0.075, 0.25, 0.1, 2), (-4.5, 0.15, 0.39, 0.09, 2), (-3.7, 0.25, 0.63, 0.13, 2), (-2.9, 0.355, 0.89, 0.19, 2),
	(-2.1, 0.465, 1.17, 0.27, 2), (-1.6, 0.56, 1.37, 0.34, 2), (-1.1, 0.69, 1.55, 0.35, 2.1), (-0.4, 0.84, 1.68, 0.32, 2.15),
	(0.4, 0.88, 1.72, 0.31, 2.15), (1.1, 0.82, 1.7, 0.35, 2.15), (1.7, 0.7, 1.64, 0.47, 2.1), (2.05, 0.65, 1.61, 0.57, 2.1),
	(2.45, 0.745, 1.62, 0.66, 2.2), (2.8, 0.785, 1.62, 0.74, 2.3), (3.15, 0.745, 1.57, 0.8, 2.3), (3.5, 0.635, 1.48, 0.85, 2.25),
	(3.75, 0.47, 1.39, 0.9, 2.15), (3.88, 0.265, 1.285, 0.985, 2.05), (3.925, 0.083, 1.183, 1.091, 2)]
FRONT = dict(top=(0.5, 1.62, 0.84), joint=(1.24, 1.42, 0.8), foot=(1.36, 1.72, 0.2), ground=(1.42, 1.9))
BACK = dict(top=(0.46, -1.14, 0.82), joint=(1.24, -0.8, 0.82), foot=(1.34, -1.16, 0.2), ground=(1.4, -0.98))
TAIL_Y = (-1.35, -1.97, -2.59, -3.21, -3.83, -4.45, -5.05)
FINGERS = ((-44, 0.36), (-10, 0.45), (24, 0.46), (62, 0.36))
TOES = ((-54, 0.34), (-24, 0.44), (4, 0.49), (33, 0.47), (66, 0.36))
# Glowing stripes: side (0: both), radius, [(y, degrees from the top of the body)].
STRIPES = [
	(-1, 0.15, [(3.5, 50), (3.28, 53), (3.0, 53), (2.62, 53), (2.25, 47), (1.8, 39), (1.0, 35), (0.35, 36), (-0.7, 35), (-1.3, 30), (-1.75, 18), (-2.15, 0)]),
	(1, 0.15, [(3.5, 50), (3.28, 53), (3.0, 53), (2.62, 53), (2.25, 47), (1.8, 39), (0.9, 35), (0.0, 36), (-0.6, 35), (-1.4, 28), (-1.8, 16), (-2.15, 0)]),
	(1, 0.145, [(-2.15, 0), (-2.9, 0), (-3.7, 0), (-4.35, 0), (-4.9, 0)]),
]
# Cracks: radius at the root, [(y, degrees from the top)], branches [(where along it, sideways turn in degrees, length)].
CRACKS = [
	# down the flanks and tail, swept back; the two sides differ
	(0.05, [(1.05, -36), (0.8, -62), (0.72, -88), (0.42, -122)], [(0.42, 48, 0.55)]),
	(0.055, [(0.1, -36), (-0.12, -58), (-0.2, -84), (-0.42, -112)], [(0.35, 42, 0.5)]),
	(0.05, [(0.72, 36), (0.6, 60), (0.3, 82), (0.12, 124)], [(0.5, -45, 0.5)]),
	(0.05, [(-0.25, 36), (-0.4, 62), (-0.72, 80), (-0.7, 118)], [(0.3, 44, 0.45)]),
	(0.05, [(-1.6, -22), (-1.95, -52), (-2.1, -84), (-2.45, -118)], [(0.45, 42, 0.5)]),
	(0.045, [(-2.9, 0), (-3.1, -42), (-3.4, -78), (-3.5, -115)], [(0.5, -40, 0.35)]),
	(0.05, [(-2.2, 0), (-2.45, 38), (-2.75, 72), (-2.85, 112)], [(0.45, -42, 0.5)]),
	(0.04, [(-3.6, 0), (-3.85, 45), (-4.15, 85)], []),
	# between the stripes, along the back
	(0.045, [(1.5, -37), (1.15, -14), (0.75, 4), (0.2, -7), (-0.25, 6), (-0.75, -3)], [(0.45, 40, 0.42)]),
	# over the head
	(0.045, [(2.55, 53), (2.72, 28), (2.98, 9), (3.3, 14), (3.56, -4), (3.72, 6)], [(0.5, 42, 0.36)]),
	(0.045, [(2.42, -52), (2.4, -78), (2.48, -102), (2.75, -126)], [(0.5, 44, 0.32)]),
	(0.045, [(2.5, 53), (2.42, 82), (2.55, 106), (2.88, 128)], []),
	(0.04, [(3.5, -50), (3.62, -58), (3.74, -48)], []),
	(0.04, [(3.5, 50), (3.63, 60), (3.76, 62)], []),
]
COSTAL = (-0.98, -0.66, -0.31, 0.02, 0.35, 0.7, 1.03, 1.34)  # the grooves between its ribs
TAIL_FOLDS = (-1.62, -1.95, -2.26, -2.6, -2.9, -3.22, -3.5, -3.8, -4.06, -4.34)


def outline(y):
	"""half width, top, bottom and squareness at y; roomy curves that close as a dome at the snout."""
	L = np.array(BODY_LINE)
	q = -np.sqrt(np.maximum(SNOUT - np.clip(y, L[0, 0], L[-1, 0]), 0))
	k = -np.sqrt(SNOUT - L[:, 0])
	return [monotone(list(k), list(L[:, i]), q) for i in range(1, 5)]


def axis(y):
	_, t, b, _ = outline(np.atleast_1d(np.asarray(y, float)))
	return (t + b) / 2


def loft(P):
	def f(P):
		w, t, b, p = outline(P[:, 1])
		c, h = (t + b) / 2, (t - b) / 2
		return ((np.abs(P[:, 0]) / w) ** p + (np.abs(P[:, 2] - c) / h) ** p) ** (1 / p) - 1
	v = f(P)
	e = 2e-3
	g2 = sum(((f(P + e * d) - v) / e) ** 2 for d in np.eye(3))
	d = v / np.maximum(np.sqrt(g2), 0.6)
	over = np.maximum(P[:, 1] - BODY_LINE[-1][0], BODY_LINE[0][0] - P[:, 1])
	return np.where(over > 0, np.hypot(np.maximum(d, 0), over) + np.minimum(d, 0) * (over < 0.02), d)


def body_w(P):
	"""Weights along the body: tail bones, hips to head."""
	y = P[:, 1]
	names = [f"Tail{i}" for i in range(6, 0, -1)] + ["Hips", "Spine", "Spine2", "Chest", "Neck", "Head"]
	at = [(TAIL_Y[i], 0.28) for i in range(5, -1, -1)] + [(-0.5, 0.4), (0.35, 0.4), (1.15, 0.35), (1.85, 0.25), (2.2, 0.22)]
	s = [np.ones(len(P))] + [smoothstep(a - w, a + w, y) for a, w in at] + [np.zeros(len(P))]
	return {n: s[i] - s[i + 1] for i, n in enumerate(names)}


GLOW = 0.3  # how bright the glow picture is on top of the light that falls on it


def shine(colour, glow):
	"""The glow picture as glTF wants it, from the painting and how much each spot glows: in colour, as in spirit_pack.py."""
	c = colour.astype(np.float32) / 255
	return Image.fromarray((c / np.maximum(c.max(2, keepdims=True), 0.05) * glow[..., None]).clip(0, 255).astype(np.uint8))


def add_maps(path, normal, mr, glow):
	"""Puts the pictures into a .glb with one material: normal (or None), roughness and metal, glow."""
	raw = open(path, "rb").read()
	n = int.from_bytes(raw[12:16], "little")
	js, out = json.loads(raw[20:20 + n]), bytearray(raw[28 + n:])
	mat = js["materials"][0]
	name = js["images"][0]["name"]

	def add(kind, img, size):
		b = io.BytesIO()
		img = img.convert("RGB")
		img.resize((min(size, img.width),) * 2, Image.LANCZOS).save(b, "JPEG", quality=92, subsampling=0)
		out.extend(b"\0" * (-len(out) % 4))
		js["bufferViews"].append({"buffer": 0, "byteOffset": len(out), "byteLength": len(b.getvalue())})
		out.extend(b.getvalue())
		js["images"].append({"bufferView": len(js["bufferViews"]) - 1, "mimeType": "image/jpeg", "name": f"{name}_{kind}"})
		js["textures"].append({"sampler": 0, "source": len(js["images"]) - 1})
		return {"index": len(js["textures"]) - 1}
	if normal:
		mat["normalTexture"] = add("normal", normal, 2048)
	if mr:
		mat["pbrMetallicRoughness"].update(metallicRoughnessTexture=add("mr", mr, 1024), metallicFactor=1, roughnessFactor=1)
	mat["emissiveTexture"], mat["emissiveFactor"] = add("glow", glow, 1024), [GLOW] * 3
	out.extend(b"\0" * (-len(out) % 4))
	js["buffers"][0]["byteLength"] = len(out)
	head = json.dumps(js, separators=(",", ":")).encode()
	head += b" " * (-len(head) % 4)
	with open(path, "wb") as f:
		f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(out)) + struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(out), b"BIN\0") + out)


def ramp(colours, t):
	"""The colour of fire at heat t (0..1)."""
	k = np.linspace(0, 1, len(colours))
	return np.stack([np.interp(t, k, [c[i] for c in colours]) for i in range(3)], -1)


class FireSalamander(Zone9Animal):
	SPECIES = "FireSalamander"
	VARIANTS = ["Ember", "Lava", "Amber", "Blue"]
	CLIPS = {"Idle": 72, "Walk": 34, "Run": 18, "Graze": 96, "Startle": 33, "Flee": 13, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(duty=0.66, exc=1.15, lift=0.24, flex=28, wide=0.12, phase={"FL": 0.0, "BR": 0.08, "FR": 0.5, "BL": 0.58}),
		"Run": dict(duty=0.48, exc=1.45, lift=0.3, flex=38, wide=0.16, phase={"FL": 0.0, "BR": 0.05, "FR": 0.5, "BL": 0.55}),
		"Flee": dict(duty=0.4, exc=1.6, lift=0.34, flex=45, wide=0.2, phase={"FL": 0.0, "BR": 0.04, "FR": 0.5, "BL": 0.54}),
	}
	VOXEL = 0.026
	TRIS, MAX_TRIS = 6450, 9500
	symmetric = False  # mirrored thinning folds the narrow tail over along its middle
	TEX_RES = 768 if os.environ.get("FAST") else 2048
	MAX_KB = 7168
	LO, HI = (-2.15, -5.3, -0.06), (2.15, 4.1, 2.1)
	SIZE = ((3.2, 4.1), (8.7, 9.3), (1.55, 1.95))
	TOE, HEEL, SOLE, SHIFT_MAX = 0.5, -0.24, 0.5, 0.12
	START_AIR = 0  # it rises on its front legs instead of jumping
	EYE = dict(r=0.145, sink=0.5, origin=(0.25, 3.3, 1.26), aim=(0.88, 0.12, 0.44), gaze=(0.88, 0.4, 0.16))
	EYE_SEGS, LID_SEGS, EYE_UV = 18, 14, (3.4, 2.4)
	LID = dict(open=42, low=-38, close=38, low_close=26, angry=14)
	WIDE = 0.25
	HEAD_LOOK = (0, -0.35, -0.3, 2.3)
	NECK = dict(at=(0, 2.05, 1.09), axis=(0, 1, 0.05), reach=1.3)
	SNOUT_Y, SNOUT_MAX = 3.5, 0.2
	# The mouth, for cut_mouth: head coordinates are (x, y - HEAD_AT, z - HEAD_AT).
	HEAD_AT, HEAD_LONG = (2.15, 1.1), SNOUT - 2.15
	LIP = [(0.78, 0.005), (0.95, -0.02), (1.2, -0.022), (1.45, 0.0), (1.7, 0.03), (1.9, 0.04)]
	MOUTH_DEPTH, MOUTH_INSET, CHEEK, GAPE = (0.13, 0.12), 0.16, 0.3, 20
	THROAT = 0  # its mouth is too wide for a sheet in the middle, see close_mouth()
	NOSTRIL = (0.2, 3.79, 1.34)
	FACE_DETAIL = 0.42

	# dino_common.py's mouth, tongue and unwrapping
	hp, head_ab, lip, in_face = D.Dino.hp, D.Dino.head_ab, D.Dino.lip, D.Dino.in_face

	def cut_mouth(self, V, F):
		return close_mouth(self, *D.Dino.cut_mouth(self, V, F))

	piece, spike, tongue, once = D.Dino.piece, D.Dino.spike, D.Dino.tongue, D.Dino.once

	def __init__(self, voxel_scale=1.0):
		self.memo, self.pieces = {}, []
		self.H0 = np.array([0, *self.HEAD_AT], float)
		self.FWD, self.UP = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
		super().__init__(voxel_scale)

	# -- anatomy --
	def eye_mesh(self, e):
		"""The pipeline's, with thick, fleshy lids."""
		V, F, K = super().eye_mesh(e)
		for i, k in enumerate(K):
			q = V[i] - e["c"]
			if k in (Z.LID_UP, Z.LID_LOW) and _len(q[None])[0] > 1.02 * e["r"]:
				V[i] = e["c"] + unit(q) * e["r"] * (1.16 if k == Z.LID_UP else 1.12)
		return V, F, K

	def bones(self):
		at = lambda y: (0, y, float(axis(y)[0]))
		B = {"Root": ((0, 0, 0), (0, 0.4, 0), None)}
		cuts = [("Hips", -1.2), ("Spine", -0.5), ("Spine2", 0.35), ("Chest", 1.15), ("Neck", 1.85), ("Head", 2.2)]
		for i, (n, y) in enumerate(cuts):
			B[n] = (at(y), at(cuts[i + 1][1] if i < 5 else 3.7), cuts[i - 1][0] if i else "Root")
		B["Jaw"] = ((0, 2.6, 1.07), (0, 3.7, 1.02), "Head")
		B["Throat"] = ((0, 2.5, 0.95), (0, 2.5, 0.65), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				top, joint, foot = ((sx * q[0], q[1], q[2]) for q in (L["top"], L["joint"], L["foot"]))
				B[n + "Upper"] = (top, joint, par)
				B[n + "Lower"] = (joint, foot, n + "Upper")
				B[n + "Hoof"] = (foot, (sx * L["ground"][0], L["ground"][1], 0.0), n + "Lower")
		for i in range(6):
			B[f"Tail{i + 1}"] = (at(TAIL_Y[i]), at(TAIL_Y[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		return B

	def trunk_w(self, P):
		w = body_w(P)
		a, b = self.head_ab(P)
		jaw = smoothstep(0.03, -0.12, b - self.lip(a)) * smoothstep(0.42, 0.76, a) * w["Head"]
		puff = 0.7 * smoothstep(0.96, 0.74, P[:, 2]) * smoothstep(1.95, 2.25, P[:, 1]) * smoothstep(2.74, 2.45, P[:, 1])
		w["Jaw"] = jaw
		w["Head"] = w["Head"] - jaw
		w = {n: v * (1 - puff) for n, v in w.items()}
		w["Throat"] = puff
		return w

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, sdf, k, bones, region, tau=tau))
		ell = lambda c, r, rot=None: lambda P: sd_ellipsoid(P, c, r, rot)
		cone = lambda a, b, r1, r2: lambda P: sd_roundcone(P, a, b, r1, r2)
		add("body", loft, 0, self.trunk_w, "body")
		head = const_w(Head=1)
		for s, sx in SIDES.items():
			add("orbit" + s, ell((sx * 0.475, 3.3, 1.37), (0.19, 0.25, 0.185)), 0.1, head, "head")
			add("gland" + s, ell((sx * 0.6, 2.6, 1.38), (0.21, 0.42, 0.195), Z.rot_z(-sx * 7) @ Z.rot_x(3)), 0.09, self.trunk_w, "gland")
		for fb, L, par, r in (("F", FRONT, "Chest", (0.28, 0.205, 0.155)), ("B", BACK, "Hips", (0.33, 0.23, 0.17))):
			for s, sx in SIDES.items():
				n = f"Leg{fb}{s}_"
				a, b, c = ((sx * q[0], q[1], q[2]) for q in (L["top"], L["joint"], L["foot"]))
				g = L["ground"]

				def upper_w(P, a=a, b=b, par=par, n=n):
					t = seg_t(P, a, b)
					wp = 0.9 * np.clip(1 - t / 0.55, 0, 1)
					wl = 0.5 * np.clip((t - 0.75) / 0.25, 0, 1)
					return {par: wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
				low_w = Z.chain_w(b, c, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.25)
				add("upper" + fb + s, cone(a, b, r[0], r[1]), 0.2, upper_w, "leg")
				m = tuple(np.array(b) * 0.7 + np.array(c) * 0.3)
				add("muscle" + fb + s, ell(m, (r[1] * 1.03, r[1] * 1.06, 0.25)), 0.12, low_w, "leg")
				add("lower" + fb + s, cone(b, c, r[1], r[2]), 0.05, low_w, "leg")
				w = (lambda n: lambda P: (lambda q: {n + "Hoof": q, n + "Lower": 1 - q})(smoothstep(0.34, 0.2, P[:, 2])))(n)
				x0, y0 = sx * g[0], g[1] - 0.05
				add("pad" + fb + s, ell((x0, y0, 0.115), (0.175, 0.19, 0.115)), 0.08, w, "foot")
				for i, (deg, far) in enumerate(FINGERS if fb == "F" else TOES):  # short, round, no claws
					dx, dy = sx * math.sin(math.radians(deg)), math.cos(math.radians(deg))
					add(f"toe{fb}{s}{i}", cone((x0 + dx * 0.1, y0 + dy * 0.1, 0.1), (x0 + dx * far, y0 + dy * far, 0.068), 0.075, 0.064), 0.02, w, "foot", 0.02)
		return out

	def costal(self, P):
		"""Depth (0..1) of the grooves down flanks and tail and of the fold across the throat."""
		y, z = P[:, 1], P[:, 2]
		slow = 0.09 * (fbm(P, 1.7, 2, 31) - 0.5)
		lean = y + 0.12 * (z - 0.95) + slow
		side = smoothstep(1.52, 1.2, z) * smoothstep(0.38, 0.6, z) * smoothstep(0.42, 0.6, np.abs(P[:, 0])) * smoothstep(1.06, 0.95, np.abs(P[:, 0]))
		g = sum(np.exp(-((lean - c) / 0.036) ** 2) for c in COSTAL) * side
		tail = np.nonzero(y < -1.4)[0]
		if len(tail):
			w, t, b, _ = outline(y[tail])
			h = np.abs(z[tail] - (t + b) / 2) / ((t - b) / 2)
			on = smoothstep(0.86, 0.45, h) * smoothstep(-4.7, -4.0, y[tail]) * (np.abs(P[tail, 0]) < 0.6)
			at = lean[tail] - 0.1 * h * h
			g[tail] += 0.8 * on * sum(np.exp(-((at - c) / 0.03) ** 2) for c in TAIL_FOLDS)
		throat = sum(np.exp(-((y - c + 0.25 * (0.9 - z) + slow) / 0.04) ** 2) for c in (2.13, 1.9)) * smoothstep(1.32, 1.0, z) * (np.abs(P[:, 0]) < 0.9)
		return g, throat

	def nostril(self, P):
		x, y, z = self.NOSTRIL
		return _len((np.stack([np.abs(P[:, 0]) - x, P[:, 1] - y, P[:, 2] - z], 1)) / np.array([0.034, 0.038, 0.032]))

	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.2)[0]
		if len(m):
			g, throat = self.costal(P[m])
			d[m] += 0.012 * g + 0.018 * throat * smoothstep(1.2, 0.9, P[m, 2]) * (P[m, 1] > 2.0) + 0.008 * smoothstep(1.4, 0.4, self.nostril(P[m]))
		return np.maximum(d, -P[:, 2])

	def body_mesh(self):
		"""dino_common.py's, then triangles that thinning out folded over are smoothed back onto the surface (as in
		w2z8_common.py), and holes are closed."""
		ob = D.Dino.body_mesh(self)
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if self.kind[f[0]] != Z.BODY]
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01)
		bad = folded()
		print(f"body: {int(bad.sum())} folded triangles", end="")
		beside = defaultdict(set)
		for f in F.tolist():
			for i in f:
				beside[i].update(f)
		for _ in range(12):
			move = [i for i in np.unique(F[bad]) if V[i, 2] > 0.004]
			if not move:
				break
			P = np.array([V[[j for j in beside[i] if j != i]].mean(0) for i in move])
			g = slope(P)
			V[move] = P - (self.sdf(P) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
			bad = folded()
		V[:, 2] = np.maximum(V[:, 2], 0)
		edges = {(i, j) for f in F.tolist() for i, j in zip(f, f[1:] + f[:1])}
		after = {j: i for i, j in edges if (j, i) not in edges}  # round each hole, against the faces beside it
		faces, holes = [tuple(f) for f in F.tolist()], 0
		while after:
			loop = [next(iter(after))]
			while loop[-1] in after:
				n = after.pop(loop[-1])
				if n == loop[0]:
					break
				loop.append(n)
			if len(loop) >= 3:
				holes += 1
				faces += [(loop[0], loop[i], loop[i + 1]) for i in range(1, len(loop) - 1)]
		print(f", {int(bad.sum())} left; {holes} holes closed", flush=True)
		faces += rest
		keep = np.unique([i for f in faces for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in faces])
		ob.data = me
		return ob

	def build_mesh(self):
		"""The shut lips are lit as one skin: where the cut left two points in one place, both get the same normal."""
		ob = D.Dino.build_mesh(self)
		me = ob.data
		N = np.array([n.vector[:] for n in me.vertex_normals])
		at = defaultdict(list)
		for i in np.nonzero(self.kind == Z.BODY)[0]:
			at[tuple(np.round(me.vertices[i].co, 5))].append(i)
		for two in at.values():
			if len(two) > 1:
				N[two] = unit(N[two].sum(0))
		me.normals_split_custom_set_from_vertices(N.tolist())
		return ob

	def extras(self):
		self.tongue(0.8, 1.52, 0.3, 0.16, 0.62, n=10)

	def detail(self, P):
		face = _len((P - np.array([0, 3.2, 1.2])) / np.array([1, 1.15, 0.8]))
		give = self.FACE_DETAIL + (1 - self.FACE_DETAIL) * smoothstep(0.7, 1.1, face)
		give = np.where(P[:, 1] > 3.6, 0.2, give)
		limb = np.abs(P[:, 0]) > 0.94
		return np.minimum(give, np.where(limb, np.where(P[:, 2] < 0.24, 0.22, 0.55), np.where(P[:, 1] < -2.4, 0.6, 1.0)))

	def unwrap(self, ob):
		"""The trunk and each piece of a leg are laid out on their own: the legs stick out so far that they would land on top
		of the flank behind them."""
		me = ob.data
		c = np.array([p.center[:] for p in me.polygons])
		kinds = np.array([max(self.kind[i] for i in p.vertices) for p in me.polygons])
		region = np.asarray(self.regions(c))
		long = np.where(c[:, 1] > 0.3, *(np.linalg.norm(np.subtract(L["joint"], L["top"])) for L in (FRONT, BACK)))
		part = np.where(region == "foot", 3, np.where(region == "leg", np.where(self.limb(c, region)[0] < long, 1, 2), 0))
		part = np.where((part > 0) & (kinds == Z.BODY), part + 3 * (c[:, 0] > 0) + 6 * (c[:, 1] > 0.3), 0)
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		me.uv_layers.new(name="UVMap")
		for g in np.unique(part):
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.mesh.select_all(action="DESELECT")
			bpy.ops.object.mode_set(mode="OBJECT")
			me.polygons.foreach_set("select", part == g)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.008, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		for g in np.unique(part):  # one scale for all, then more for the face and the eyes
			faces = [me.polygons[i] for i in np.nonzero(part == g)[0]]
			size = lambda p: abs(sum((uv[a].uv.x * uv[b].uv.y - uv[b].uv.x * uv[a].uv.y) for a, b in zip(p.loop_indices, [*p.loop_indices][1:] + [p.loop_start]))) / 2
			k0 = 0.1 / math.sqrt(np.median([size(p) / max(p.area, 1e-9) for p in faces]))
			for p in faces:
				k = kinds[p.index]
				s = self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k in (Z.LID_UP, Z.LID_LOW) else 0.8 if k == MOUTH else \
					self.pieces[k - PIECE]["uv"] if k >= PIECE else self.uv_scale(c[p.index])
				for li in p.loop_indices:
					uv[li].uv = uv[li].uv * (s * k0) + Vector((3.0 * g, 0))
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")
		self.uv_overlap(me)

	def uv_overlap(self, me, res=1024):
		"""Prints how much of the texture is claimed by two faces at once: there one would wear the other's pattern."""
		me.calc_loop_triangles()
		uv = me.uv_layers.active.data
		n = np.zeros((res, res), int)
		for t in me.loop_triangles:
			a, b, c = (np.array(uv[i].uv) * res for i in t.loops)
			lo, hi = np.floor(np.minimum(np.minimum(a, b), c)).astype(int), np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
			x, y = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
			d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
			if abs(d) < 1e-9 or not x.size:
				continue
			u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d
			v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
			n[lo[1]:hi[1], lo[0]:hi[0]][:x.shape[0], :x.shape[1]] += (u > 1e-6) & (v > 1e-6) & (u + v < 1 - 1e-6)
		self.twice = (n > 1)
		print(f"texture: {(n > 0).mean():.0%} used, {(n > 1).sum() / max((n > 0).sum(), 1):.2%} of that claimed twice", flush=True)

	def uv_scale(self, c):
		return 1.7 if c[1] > 2.15 else 1.0

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore", divide="ignore"):
			super().skin(ob, arm)
		for i, w in self.fixed.items():
			for g in ob.vertex_groups:
				if g.name not in w:
					g.remove([i])
			for n, v in w.items():
				ob.vertex_groups[n].add([i], v, "REPLACE")

	# -- skin --
	COATS = {  # skin, its warm tone, belly, lids; fire: from the skin's edge to the white-hot middle
		"Ember": dict(tongue=rgb(196, 70, 44), skin=rgb(31, 27, 28), warm=rgb(50, 37, 34), belly=rgb(58, 42, 38), lid=rgb(74, 50, 42),
			fire=(rgb(74, 7, 3), rgb(170, 24, 3), rgb(247, 88, 4), rgb(255, 184, 26), rgb(255, 246, 186))),
		"Lava": dict(tongue=rgb(186, 52, 46), skin=rgb(29, 24, 27), warm=rgb(48, 31, 32), belly=rgb(54, 36, 37), lid=rgb(72, 40, 40),
			fire=(rgb(62, 2, 6), rgb(132, 4, 8), rgb(222, 16, 8), rgb(255, 84, 22), rgb(255, 206, 128))),
		"Amber": dict(tongue=rgb(198, 104, 54), skin=rgb(34, 29, 24), warm=rgb(54, 43, 30), belly=rgb(64, 50, 34), lid=rgb(80, 62, 38),
			fire=(rgb(84, 32, 2), rgb(176, 82, 2), rgb(248, 158, 4), rgb(255, 218, 42), rgb(255, 252, 214))),
		"Blue": dict(tongue=rgb(96, 104, 176), skin=rgb(22, 24, 34), warm=rgb(28, 33, 52), belly=rgb(32, 40, 64), lid=rgb(42, 56, 92),
			fire=(rgb(6, 12, 92), rgb(8, 44, 190), rgb(14, 118, 255), rgb(104, 212, 255), rgb(242, 253, 255))),
	}

	def limb(self, P, region):
		"""Length along the limb a point lies on (0 off the limbs) and distance to the elbow or knee."""
		Q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		at, near = np.zeros(len(P)), np.full(len(P), 9.0)
		for L, m in ((FRONT, P[:, 1] > 0.3), (BACK, P[:, 1] <= 0.3)):
			a, b, c = (np.array(L[k], float) for k in ("top", "joint", "foot"))
			t1, t2 = seg_t(Q[m], a, b), seg_t(Q[m], b, c)
			d1, d2 = _len(Q[m] - a - t1[:, None] * (b - a)), _len(Q[m] - b - t2[:, None] * (c - b))
			h = smoothstep(-0.08, 0.08, d1 - d2)
			long = np.linalg.norm(b - a)
			at[m] = (1 - h) * t1 * long + h * (long + t2 * np.linalg.norm(c - b))
			near[m] = _len(Q[m] - b)
		return at, near

	def on_body(self, y, q):
		q = math.radians(q)
		return self.march((0, y, float(axis(y)[0])), (math.sin(q), 0, math.cos(q)))

	def snap(self, Q):
		"""Points near the skin, moved onto it."""
		step = 2e-3 * np.eye(3)
		for _ in range(4):
			g = np.stack([self.sdf(Q + e) - self.sdf(Q - e) for e in step], 1) / 4e-3
			Q = Q - (self.sdf(Q) / np.maximum((g * g).sum(1), 0.3))[:, None] * g
		return Q

	def cracks(self):
		"""The lava's middle lines as points on the skin, how wide it is at each, and how wide its stripe or crack is in all."""
		rng = np.random.default_rng(23)
		C, R, W = [], [], []

		def line(pts, r0, r1, kink, width, gap=0.13):
			"""A crack through rough points: jagged, on the skin, r0 wide (half) at the start and r1 at the end."""
			pts = np.asarray(pts, float)
			at = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
			long = at[-1]
			knots = np.cumsum(rng.uniform(0.6, 1.5, int(long / gap) + 2))
			knots = np.concatenate([[0], knots / knots[-1]]) * long
			K = self.snap(np.stack([monotone(list(at), list(pts[:, i]), knots) for i in range(3)], 1))
			away = rng.normal(0, 1, K.shape) * kink
			away[0] = 0
			K = self.snap(K + away)
			n = max(int(long / 0.012), 8)
			u = np.linspace(0, long, n)
			Q = self.snap(np.stack([np.interp(u, knots, K[:, i]) for i in range(3)], 1))
			t = u / long
			rough = np.interp(u, knots, rng.uniform(*((0.62, 1.38) if width > 0.1 else (0.85, 1.15)), len(knots)))
			r = (r0 + (r1 - r0) * t ** 0.8) * rough
			C.append(Q)
			R.append(r)
			W.append(np.full(n, width))
			return Q
		for side, r, pts in STRIPES:
			ys, qs = np.array(pts, float).T
			o = np.argsort(ys)
			y = np.linspace(ys[0], ys[-1], 60)
			q = monotone(list(ys[o]), list(qs[o]), y)
			Q = line([self.on_body(a, side * b) for a, b in zip(y, q)], r, r * (0.35 if ys[-1] < -4 else 0.95), 0.016, r, 0.17)
			del Q
		def branch(Q, t, turn, long, r):
			i = int(t * (len(Q) - 1))
			d = unit(Q[min(i + 12, len(Q) - 1)] - Q[max(i - 12, 0)])
			step = 2e-3 * np.eye(3)
			n = unit(np.array([(self.sdf(Q[i:i + 1] + e) - self.sdf(Q[i:i + 1] - e))[0] for e in step]))
			a = math.radians(turn)
			d = unit(math.cos(a) * d + math.sin(a) * np.cross(n, d))
			line([Q[i] + d * long * u for u in (0, 0.33, 0.66, 1)], r, 0.009, 0.02, r)
		for r, pts, more in CRACKS:
			y, q = np.array(pts, float).T
			u = np.linspace(0, 1, 14)
			k = np.linspace(0, 1, len(y))
			Q = line([self.on_body(a, b) for a, b in zip(np.interp(u, k, y), np.interp(u, k, q))], r, 0.009, 0.026, r)
			for t, turn, long in more:
				branch(Q, t, turn, long, 0.62 * r)
		for fb, L in (("F", FRONT), ("B", BACK)):  # from the stripe over the shoulder or hip down to the foot, and one behind it
			a, b, c = (np.array(L[k], float) for k in ("top", "joint", "foot"))
			for sx in (-1, 1):
				m = np.array([sx, 1, 1])
				y0 = a[1] + 0.1 * sx
				start = self.on_body(y0, sx * 37)
				fore = 0.08 * sx
				Q = line([start, (0.5 * (a + b) + (0, fore, 0.3)) * m, (b + (0.1, fore, 0.22)) * m, (0.55 * b + 0.45 * c + (0.24, 0.03, 0)) * m, (c + (0.17, 0.06, 0.05)) * m], 0.085, 0.016, 0.022, 0.085)
				branch(Q, 0.5, -48 * sx, 0.42, 0.045)
		R = [r * (0.4 + 0.6 * smoothstep(3.52, 2.95, q[:, 1])) if w[0] > 0.1 else r for q, r, w in zip(C, R, W)]  # a point on the brow
		on = np.concatenate([np.arange(len(q)) < len(q) - 1 for q in C])  # joined to the next point
		return np.concatenate(C), np.concatenate(R), np.concatenate(W), on

	def lava(self, P, N):
		"""For the stripes and for the cracks: how deep inside each point lies, in studs (negative: outside), and how wide that one is."""
		if not hasattr(self, "lines"):
			C, R, W, on = self.cracks()
			self.lines = [(cKDTree(C[m]), C[m], R[m], W[m], on[m]) for m in (W > 0.1, W <= 0.1)]
		# Torn edges: the points are moved a little before measuring, with kinks. So a stripe stays in one piece, without islands.
		near = np.nonzero(np.min([line[0].query(P, workers=2, distance_upper_bound=0.8)[0] for line in self.lines], 0) < 0.8)[0]
		all_, P, N = len(P), P[near], N[near]
		bent = lambda f, seed: np.abs(2 * fbm(P, f, 2, seed) - 1) - 0.25
		move = 0.17 * np.stack([bent(3.1, 50 + i) for i in range(3)], 1) + 0.075 * np.stack([bent(8.5, 60 + i) for i in range(3)], 1)
		move *= (1 - 0.65 * smoothstep(2.0, 2.4, P[:, 1]))[:, None]
		out = []
		for (tree, C, R, W, on), share in zip(self.lines, (1, 0.35)):  # a narrow crack is jagged enough by itself
			Q = P + share * move
			_, i = tree.query(Q, k=6, workers=2)
			best, wide = np.full(len(P), -9.0), np.full(len(P), 0.05)
			for k in range(6):
				for j in (i[:, k] - 1, i[:, k]):  # the two pieces of line that meet there
					ok = (j >= 0) & (j < len(C) - 1)
					j = np.clip(j, 0, len(C) - 2)
					ok &= on[j]
					D = C[j + 1] - C[j]
					t = np.clip(((Q - C[j]) * D).sum(1) / np.maximum((D * D).sum(1), 1e-12), 0, 1)
					away = Q - C[j] - t[:, None] * D
					up = (away * N).sum(1)  # the mesh lies a little above or below the smooth surface
					away -= (up - np.sign(up) * np.maximum(np.abs(up) - 0.06, 0))[:, None] * N
					d = np.where(ok, R[j] + t * (R[j + 1] - R[j]) - _len(away), -9)
					wide = np.where(d > best, W[j], wide)
					best = np.maximum(best, d)
			s, r = np.full(all_, -9.0), np.full(all_, 0.05)
			s[near], r[near] = best, wide
			out.append((s, r))
		return out

	def around(self, P):
		"""Degrees from the top of the body."""
		return np.degrees(np.arctan2(np.abs(P[:, 0]), P[:, 2] - axis(P[:, 1])))

	def relief(self, P, region):
		"""Height of the skin's relief, in studs: loose folds where the body bends, irregular creases, a leathery grain."""
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		slow, mid, quick = fbm(P, 1.6, 2, 5) - 0.5, fbm(P, 4.2, 2, 6) - 0.5, fbm(P, 11, 2, 14) - 0.5

		def wrinkles(at, gap, seed, some=0.36):
			"""Long thin creases across `at`, each fading in and out."""
			w = np.abs(((at + gap * (2.6 * mid + 0.7 * quick) + 0.5 * slow) / gap) % 1.0 - 0.5) * 2
			return smoothstep(0.45, 1.0, w) * smoothstep(some, some + 0.22, fbm(P * np.array([1, 1.3, 1]), 2.6, 2, seed))
		body, foot, leg = np.isin(region, ["body", "gland", "head"]), region == "foot", region == "leg"
		face = smoothstep(2.35, 2.8, y) * body
		calm = (1 - 0.6 * face) * body
		h = 0.011 * wrinkles(y + 0.12 * z, 0.135, 7) * calm
		h += 0.005 * wrinkles(y - 0.25 * z, 0.062, 8, 0.3) * calm
		h += 0.007 * wrinkles(0.6 * y + z - 0.4 * np.abs(x), 0.17, 15, 0.44) * calm
		# Loose skin round the neck and under the throat, and where the limbs join the flanks.
		h += 0.019 * wrinkles(y - 0.3 * z, 0.15, 9, 0.28) * body * smoothstep(1.5, 1.15, z) * smoothstep(1.55, 1.85, y) * smoothstep(3.0, 2.45, y) * (1 - 0.6 * smoothstep(125, 150, self.around(P)))
		for L in (FRONT, BACK):
			d = _len(np.stack([np.abs(x), y, z], 1) - np.array(L["top"], float) - np.array([0.25, 0, 0]))
			h += 0.015 * wrinkles(d, 0.105, 16, 0.3) * (body | leg) * smoothstep(0.2, 0.34, d) * smoothstep(0.72, 0.5, d)
		at, near = self.limb(P, region)
		h += 0.015 * wrinkles(at, 0.085, 10, 0.26) * leg * (0.35 + 0.65 * smoothstep(0.46, 0.2, near))
		h += 0.005 * wrinkles(at + 0.8 * x, 0.05, 17, 0.36) * leg
		knuckle = np.min([_len(P[:, :2] - np.array([sx * L["ground"][0], L["ground"][1] - 0.12])) for L in (FRONT, BACK) for sx in (-1, 1)], 0)
		h += 0.011 * wrinkles(knuckle, 0.075, 11, 0.26) * foot
		# Leather: a mesh of hair-thin creases without edges of their own, finer on the face.
		grain = np.abs(2 * fbm(P * np.array([1, 0.8, 1]), 13, 2, 12) - 1)
		h += 0.0034 * smoothstep(0.24, 0.0, grain) + 0.0016 * (fbm(P, 38, 2, 13) - 0.5) + 0.003 * quick
		return -h

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		y, z, nz = P[:, 1], P[:, 2], N[:, 2]
		a, b = self.head_ab(P)
		trunk = np.isin(region, ["body", "head", "gland"])
		face = trunk & self.in_face(P)

		def shade():
			L = unit((0.15, 0.45, 0.9))
			T = L - (N @ L)[:, None] * N
			e = 0.005
			return np.clip((self.relief(P - e * T, region) - self.relief(P + e * T, region)) / (2 * e) * 2.0, -1, 1), self.relief(P, region)
		lit, height = self.once("shade", P, shade)
		wide, cloud, soft = (self.once(k, P, lambda f=f, s=s: fbm(P, f, 3, s) - 0.5) for k, f, s in (("wide", 0.9, 21), ("cloud", 2.6, 22), ("soft", 7, 23)))
		col = np.tile(C["skin"], (len(P), 1))
		col = mix(col, C["warm"], 0.8 * smoothstep(-0.12, 0.2, wide + 0.5 * cloud))
		col = mix(col, C["belly"], 0.7 * smoothstep(-0.2, -0.85, nz + 0.4 * cloud) * (region != "foot"))
		col = col * (1 + 0.35 * cloud + 0.2 * soft)[:, None]
		# Folds and creases are darker, their crests catch the light: the skin shows its shape in flat light too.
		g, throat = self.once("costal", P, lambda: self.costal(P))
		g = np.minimum(g + throat, 1)
		crease = np.clip(0.75 * g + 52 * np.maximum(-height - 0.001, 0), 0, 0.85)
		col = col * (1 + 0.75 * lit)[:, None] * (1 - crease)[:, None]
		occ = self.once("occ", P, lambda: self.occlusion(P, N) * smoothstep(3.6, 3.2, y))
		col = col * (1 - 0.45 * smoothstep(0.1, 0.9, occ))[:, None]
		# Wet: broad light from above, a sheen along the shoulders of the body, and thin glints on the crests.
		up = N @ unit((0.0, 0.25, 0.97))
		sheen = np.maximum(N @ unit((0.5, 0.3, 0.8)), N @ unit((-0.5, 0.3, 0.8)))
		damp = np.clip(0.55 + 1.6 * (cloud + 0.4 * soft) + 1.1 * lit, 0, 1.6)
		wet = 0.07 * smoothstep(-0.1, 1.0, up) + 0.2 * smoothstep(0.82, 0.995, sheen) * damp + 0.2 * smoothstep(0.35, 0.95, lit) * smoothstep(-0.3, 0.6, up)
		light = 0.25 * C["fire"][3] + 0.75 * rgb(190, 196, 212)
		col = mix(col, light, np.clip(wet, 0, 0.42) * (1 - 0.7 * crease))

		# Lava: white-yellow in the middle, orange, deep red at the torn edge, and its light on the skin round it.
		both = self.once("lava", P, lambda: self.lava(P, N))
		flow = self.once("flow", P, lambda: fbm(P * np.array([1, 0.35, 1]), 5.5, 3, 25) - 0.5)
		s = np.maximum(both[0][0], both[1][0])
		on = smoothstep(-0.004, 0.005, s)
		heat, halo = np.zeros(len(P)), np.zeros(len(P))
		for depth, r in both:
			big = smoothstep(0.02, 0.13, r)
			deep = depth / np.maximum(r, 1e-3) + 0.4 * flow
			t = np.interp(deep, [0, 0.12, 0.42, 0.78, 1.15], [0.22, 0.44, 0.6, 0.82, 1.0])
			heat = np.maximum(heat, np.where(depth > -0.01, np.clip(t - 0.06 * (1 - big) + 0.1 * flow, 0.16, 1), 0))
			halo = np.maximum(halo, np.exp(np.minimum(depth, 0) / (0.05 + 0.11 * big)) * (0.62 + 0.38 * big))
		wash = np.clip(halo * (0.82 + 0.5 * lit) * (1 - 0.35 * crease), 0, 1)
		# Belly and throat glow from within, brightest in the folds, where the skin is thinnest.
		q = self.once("around", P, lambda: self.around(P))
		under = trunk * smoothstep(112, 158, q + 40 * cloud) * smoothstep(-2.4, -0.9, y) * smoothstep(3.55, 3.0, y) * (0.75 + 0.9 * wide)
		under = np.clip(under * (0.85 + 0.25 * lit + 0.3 * np.minimum(crease, 0.4)), 0, 0.95)
		glow = np.maximum(0.78 * wash ** 1.25, under)
		col = col * (1 - 0.55 * glow)[:, None] + ramp(C["fire"], 0.24 + 0.4 * glow) * (glow ** 1.1)[:, None]
		col = mix(col, ramp(C["fire"], heat), on)
		# The face: nostrils, the lip line, the skin round the eyes.
		col = mix(col, C["skin"] * 0.25, 0.92 * smoothstep(1.0, 0.6, self.nostril(P)) * face)
		gap = np.abs(b - self.lip(a))
		lips = 0.85 * smoothstep(0.028, 0.008, gap) * smoothstep(0.74, 0.86, a) * face
		col = mix(col, C["skin"] * 0.35, lips)
		col = mix(col, light, 0.12 * smoothstep(0.03, 0.05, b - self.lip(a)) * smoothstep(0.11, 0.06, b - self.lip(a)) * smoothstep(0.86, 1.05, a) * face)
		socket = np.zeros(len(P))
		for e in self.eyes.values():
			socket = np.maximum(socket, smoothstep(1.5, 1.15, _len(P - e["c"]) / e["r"]) * face)
		col = mix(col, C["skin"] * 0.5, 0.85 * socket)
		self.skin_maps = dict(height=height - 0.03 * g - 0.022 * on * smoothstep(0.0, 0.03, s) + 0.012 * np.exp(-(np.minimum(s, 0) / 0.035) ** 2) * (1 - on),
			glow=np.maximum(on * (0.35 + 0.65 * heat), np.maximum(0.55 * glow ** 1.4, 0.8 * under ** 1.2) * (1 - on)) * (1 - lips) * (1 - socket),
			rough=np.where(on > 0.5, 0.62, 0.3 + 0.35 * crease - 0.12 * soft))
		return np.clip(col, 0, 1)

	def eye_look(self, variant):
		return dict(iris=rgb(58, 34, 25), pupil=39, ring=56, slit=1.0, ball=rgb(17, 11, 10))

	maps = {}

	def paint_all(self, raster, variant):
		"""The skin, then the lids, the dark eyes, the lining of the mouth, the tongue, and the three pictures all
		colours share: normal, shine and glow."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S = raster
		C = self.COATS[variant]
		skin = M & (K != Z.EYE)
		H, glow, rough = np.zeros(M.shape), np.zeros(M.shape), np.full(M.shape, 0.4)
		H[skin], glow[skin], rough[skin] = (self.skin_maps[k] for k in ("height", "glow", "rough"))
		other = M & (K != Z.BODY)
		H[other], glow[other] = 0, 0
		for e in self.eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			edge = np.where(K[lid] == Z.LID_UP, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)
			c = np.tile(C["lid"], (len(edge), 1)) * (1.1 - 0.35 * smoothstep(10, 60, edge))[:, None]
			for at in (22, 40):
				c = mix(c, c * 0.6, smoothstep(5, 1, np.abs(edge - at)))
			img[lid] = np.clip(mix(c, rgb(16, 11, 11), 0.9 * smoothstep(7, 4, edge)), 0, 1)
			ball = M & (K == Z.EYE) & (S == e["sx"])
			q = P[ball] - e["c"]
			q /= _len(q)[:, None]
			ang = np.degrees(np.arccos(np.clip(q @ e["f"], -1, 1)))
			was = img[ball]
			keep = was.mean(1) > 0.6  # the glint
			c = mix(was, 0.55 * rgb(58, 34, 25) + 0.45 * C["fire"][1], 0.6 * smoothstep(6, 1, np.abs(ang - 47)) * ~keep)
			sky = unit(0.62 * e["f"] + 0.78 * e["u"])  # wet: the sky in its upper half
			img[ball] = mix(c, rgb(120, 128, 142), 0.3 * smoothstep(40, 12, np.degrees(np.arccos(np.clip(q @ sky, -1, 1)))) * ~keep)
			glow[ball] = 0
			rough[ball] = 0.12
		m = M & (K == MOUTH)
		if m.any():
			a, b = self.head_ab(P[m])
			g = np.abs(b - self.lip(a))
			flesh = mix(ramp(C["fire"], np.array([0.52])), rgb(96, 34, 32), smoothstep(self.LIP[0][0] + 0.05, 1.35, a))
			img[m] = mix(flesh, C["skin"] * 0.6, 0.8 * smoothstep(0.035, 0.006, g))
			glow[m] = 0.45 * smoothstep(1.5, 0.8, a)
		for k, p in enumerate(self.pieces):
			m = M & (K == PIECE + k)
			if m.any():
				img[m] = np.clip(p["paint"](P[m], N[m], C), 0, 1)
		if variant == self.VARIANTS[0]:
			full = lambda a: Z.dilate(np.where(M[..., None], a, 0), M)
			self.maps = dict(normal=full(self.normals(raster, H) * 0.5 + 0.5), glow=full(np.repeat(glow[..., None], 3, 2)),
				mr=full(np.stack([np.ones(M.shape), np.clip(rough, 0.05, 1), np.zeros(M.shape)], -1)))
		return Z.dilate(np.where(M[..., None], img, 0), M)

	def normals(self, raster, H):
		"""The heights as a normal map on the mesh's own texture (green up)."""
		P, N, M, K, _ = raster
		step = np.median(_len((P[1:] - P[:-1])[M[1:] & M[:-1]])) * 5

		def slope(ax):
			"""Along the texture: how far the surface moves and how much it rises, from the neighbours on the same patch."""
			dP, dH, n = np.zeros_like(P), np.zeros_like(H), np.zeros_like(H)
			for way in (1, -1):
				Q, G, on = (np.roll(q, -way, ax) for q in (P, H, M))
				on = on & M & (np.linalg.norm(Q - P, axis=-1) < step)
				dP[on] += way * (Q - P)[on]
				dH[on] += way * (G - H)[on]
				n += on
			n = np.maximum(n, 1)
			return dP / n[..., None], dH / n
		(Px, Hx), (Py, Hy) = slope(1), slope(0)
		dot = lambda a, b: (a * b).sum(-1)
		T = Px - dot(Px, N)[..., None] * N
		T /= np.maximum(np.linalg.norm(T, axis=-1), 1e-9)[..., None]
		B = np.cross(N, T)
		xx, yx, yy = np.maximum(dot(Px, T), 1e-6), dot(Py, T), dot(Py, B)
		a = Hx / xx
		b = (Hy - a * yx) / np.where(np.abs(yy) < 1e-6, 1e-6, yy)
		out = np.stack([np.clip(-a, -1.2, 1.2), np.clip(-b * np.sign(yy), -1.2, 1.2), np.ones_like(H)], -1)
		out[~M | (np.abs(yy) < 1e-6)] = (0, 0, 1)
		return out / np.linalg.norm(out, axis=-1, keepdims=True)

	def rasterize(self, ob, res):
		me = ob.data
		me.calc_loop_triangles()
		uv = me.uv_layers.active.data
		flat = lambda t: abs((uv[t.loops[1]].uv - uv[t.loops[0]].uv).cross(uv[t.loops[2]].uv - uv[t.loops[0]].uv)) / 2
		q = [math.sqrt(flat(t) / max(t.area, 1e-9)) * res for t in me.loop_triangles if max(self.kind[i] for i in t.vertices) == Z.BODY]
		print(f"texture: {np.median(q):.0f} texels a stud (face {np.percentile(q, 95):.0f})", flush=True)
		return super().rasterize(ob, res)

	def make_material(self, path):
		mat = super().make_material(path)
		bsdf = mat.node_tree.nodes["Principled BSDF"]
		bsdf.inputs["Roughness"].default_value = 0.5  # moist
		if self.dressed:  # the drafts show the other pictures too, as in the finished files
			nt = mat.node_tree

			def tex(kind):
				t = nt.nodes.new("ShaderNodeTexImage")
				t.image = bpy.data.images.load(self.map_path(os.path.dirname(path), kind))
				t.image.colorspace_settings.name = "Non-Color"
				return t.outputs[0]
			bump, split, glow = (nt.nodes.new("ShaderNode" + n) for n in ("NormalMap", "SeparateColor", "Mix"))
			nt.links.new(tex("normal"), bump.inputs["Color"])
			nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
			nt.links.new(tex("mr"), split.inputs[0])
			nt.links.new(split.outputs[1], bsdf.inputs["Roughness"])
			glow.data_type, glow.blend_type = "RGBA", "MULTIPLY"
			glow.inputs[0].default_value = 1
			nt.links.new(nt.nodes["Tex"].outputs[0], glow.inputs[6])
			nt.links.new(tex("glow"), glow.inputs[7])
			nt.links.new(glow.outputs[2], bsdf.inputs["Emission Color"])
			bsdf.inputs["Emission Strength"].default_value = GLOW if "--dull" not in sys.argv else 0
		return mat

	dressed = False

	def map_path(self, folder, kind):
		return os.path.join(folder, f"{self.SPECIES}_{kind}.png")

	def make_texture(self, raster, variant, folder):
		path = super().make_texture(raster, variant, folder)
		for kind, img in self.maps.items():
			Image.fromarray(np.clip(img[::-1] * 255 + 0.5, 0, 255).astype(np.uint8)).save(self.map_path(folder, kind))
		self.maps = {}
		return path

	# -- clips --
	def body_basis(self, clip, t):
		"""The tail never sinks into the ground: each bone that would is turned up until it lies on it."""
		basis = super().body_basis(clip, t)
		P = self.rig.fk(basis)
		for i in range(1, 7):
			n = f"Tail{i}"
			M0 = self.rig.frame0(P, n)
			M = M0 @ basis.get(n, Matrix.Identity(4))
			d, L = M.to_3x3() @ Vector((0, 1, 0)), self.rig.length[n]
			_, top, bot, _ = outline(np.array([TAIL_Y[i]]))
			floor = float(top[0] - bot[0]) / 2 + 0.03
			need = max(-0.9, min(0.9, (floor - M.translation.z) / L))
			if need > d.z:
				flat = Vector((d.x, d.y, 0)).normalized() * math.sqrt(1 - need * need)
				q = d.rotation_difference(Vector((flat.x, flat.y, need)))
				M = Matrix.LocRotScale(M.translation, q @ M.to_quaternion(), None)
				basis[n] = M0.inverted() @ M
			P[n] = M
		return basis

	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		v = lambda x, y, z: Vector((x, y, z))

		def tail(amp, n, lag, rx=(0,) * 6, ph=0.0, grow=1.0):
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz(amp * grow ** i * s(n, ph - lag * i)) @ Rx(rx[i]), None)

		def throat(k):
			b["Throat"] = (None, v(0, 0, -0.07 * k))

		def jaw(k):
			b["Jaw"] = (Rx(-self.GAPE * k), None)
		if clip == "Idle":
			br = s(3)
			b["Spine"] = (Rx(0.4 * br), None)
			b["Spine2"] = (Rz(1.5 * s(1)), None)
			b["Chest"] = (Rz(2 * s(1, -0.02)) @ Rx(0.6 * br), v(0, 0, 0.01 * br))
			b["Neck"] = (Rz(5 * s(1, -0.05)) @ Rx(1.2 * s(2)), None)
			b["Head"] = (Rz(9 * s(1, -0.1)) @ Ry(-3 * s(1, 0.1)) @ Rx(1 + 1.5 * s(2, 0.15)), None)
			throat(0.4 + 0.6 * s(6))
			tail(4, 1, 0.08, grow=1.3)
		elif clip in ("Walk", "Run", "Flee"):
			A = {"Walk": 9, "Run": 11, "Flee": 13}[clip]
			fast = clip != "Walk"
			w = math.cos(TAU * t)  # +1 as the left fore and right hind feet land
			lag = lambda p: math.cos(TAU * (t - p))
			bob = math.cos(TAU * 2 * (t - 0.3))
			b["Hips"] = (Rz(1.15 * A * w) @ Ry(2 * s(1)), v(-0.05 * w, 0, 0.015 * bob if not fast else 0.02 + 0.035 * bob))
			b["Spine"] = (Rz(-0.75 * A * w), None)
			b["Spine2"] = (Rz(-0.75 * A * w), None)
			b["Chest"] = (Rz(-0.7 * A * w) @ Rx(0.5 if not fast else 2.5), None)
			b["Neck"] = (Rz(0.6 * A * lag(0.04)) @ Rx(1 if not fast else 2 + 1.5 * bob), None)
			b["Head"] = (Rz(0.5 * A * lag(0.09)) @ Rx(1 if not fast else -3 - 1.5 * bob), None)
			if fast:
				jaw(0.45 + 0.1 * bob if clip == "Flee" else 0.0)
			throat(0.4 + 0.5 * s(3))
			for i in range(6):  # a wave running back along the tail
				b[f"Tail{i + 1}"] = (Rz(-A * (1.0 + 0.14 * i) * lag(0.1 + 0.13 * i)) @ Rx((-2, -1, 0, 1, 1, 0)[i] if not fast else (-7, -4, -1, 1, 2, 3)[i]), None)
		elif clip == "Graze":
			bite = max(0.0, s(6)) ** 1.5 * (0.35 + 0.65 * (0.5 + 0.5 * s(1, -0.25)))
			b["Hips"] = (Rx(-2.8), v(0, 0, 0.03))
			b["Spine"] = (Rx(-2.8 + 0.3 * s(3)), None)
			b["Spine2"] = (Rz(1.5 * s(1)) @ Rx(-2.8), None)
			b["Chest"] = (Rz(2 * s(1, -0.02)) @ Rx(-3), None)
			b["Neck"] = (Rz(4 * s(1, -0.05)) @ Rx(-4.5 + 0.8 * s(2)), None)
			b["Head"] = (Rz(4 * s(1, -0.1)) @ Rx(5.5 + 1.4 * s(6, 0.1) + 3 * bite), None)
			jaw(0.45 * bite)
			throat(0.5 + 0.6 * s(6, -0.1))
			tail(5, 1, 0.08, grow=1.25)
		elif clip == "Startle":
			q = lambda *p: spline(f, p)
			up = q((0, 0), (4, -0.35), (9, 0.95), (12, 1), (20, 0.95), (26, 0.3), (33, 0))
			b["Hips"] = (Rx(3.2 * up), v(0, -0.05 * up, -0.1 * max(0, up) + 0.05 * min(0, up)))
			b["Spine"] = (Rx(3.2 * up), None)
			b["Spine2"] = (Rx(3.2 * up), None)
			b["Chest"] = (Rx(2.5 * up), None)
			sway = q((0, 0), (12, 0), (16, 9), (21, -8), (26, 4), (33, 0))
			b["Neck"] = (Rz(0.4 * sway) @ Rx(8 * up), None)
			b["Head"] = (Rz(sway) @ Rx(q((0, 0), (4, 3), (9, 7), (16, 2), (22, 5), (28, 1), (33, 0))), None)
			jaw(q((0, 0), (5, 0), (9, 0.9), (14, 1), (18, 0.75), (22, 0.95), (28, 0.1), (33, 0)))
			throat(q((0, 0), (9, 1), (22, 1.2), (28, 0.4), (33, 0)))
			lift = q((0, 0), (4, -2), (10, 14), (14, 16), (22, 15), (28, 4), (33, 0))
			whip = q((0, 0), (6, 5), (11, -11), (16, 11), (21, -9), (26, 5), (33, 0))
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz(whip * (0.5 + 0.18 * i)) @ Rx(-lift * (1.35, 0.75, 0.3, 0.1, -0.2, -0.4)[i]), None)
			w = q((0, 1), (6, 0), (27, 0), (33, 1))  # out of the first pose of Idle and back into it
			for n, (R, tr) in self.body("Idle", 0.0, 0.0).items():
				R1, tr1 = b.get(n, (None, None))
				still = Matrix.Identity(3)
				b[n] = ((R1 or still) @ still.lerp(R or still, w), (tr1 or v(0, 0, 0)) + w * (tr or v(0, 0, 0)))
		elif clip == "Struggle":
			tw = s(1)
			b["Hips"] = (Rz(8 * tw) @ Ry(6 * s(1, 0.2)) @ Rx(3 + 1.5 * s(2)), v(0, -0.05, -0.02 + 0.04 * s(2, 0.1)))
			b["Spine"] = (Rz(-9 * tw) @ Ry(4 * s(1, 0.1)) @ Rx(3 + 2 * s(2)), None)
			b["Spine2"] = (Rz(-8 * tw) @ Ry(4 * s(1, 0.08)) @ Rx(3 + 1.5 * s(2, 0.05)), None)
			b["Chest"] = (Rz(-7 * s(1, -0.05)) @ Ry(5 * s(1, 0.05)) @ Rx(3 + 2 * s(2, 0.1)), None)
			b["Neck"] = (Rz(12 * s(1, 0.3)) @ Rx(4 + 5 * s(2, 0.3)), None)
			b["Head"] = (Rz(19 * s(1, 0.2)) @ Ry(-11 * s(1, 0.2)) @ Rx(-2 + 6 * s(2, 0.45)), None)
			jaw(0.7 + 0.25 * s(3))
			throat(0.8 + 0.4 * s(2))
			tail(17, 2, 0.11, (-6, -4, -2, 0, 0, 0), grow=1.1)
		elif clip == "Exhausted":
			br = s(5) + 0.2 * s(10)
			b["Hips"] = (Rz(3) @ Rx(-0.4), v(0, 0, -0.29 + 0.004 * br))
			b["Spine"] = (Rz(-2) @ Rx(0.3 * br), v(0, 0, 0.014 + 0.014 * br))
			b["Spine2"] = (Rz(-2) @ Rx(-0.8 + 0.4 * br), None)
			b["Chest"] = (Rz(-2) @ Rx(-3 + 0.4 * br), None)
			b["Neck"] = (Rz(5 + 1.5 * s(1, -0.1)) @ Rx(-10 + 0.4 * br), None)
			b["Head"] = (Rz(6 + 2 * s(1, -0.15)) @ Ry(2 * s(1)) @ Rx(12 + 0.6 * s(5, -0.15)), None)
			jaw(0.22 + 0.1 * s(5, -0.1))
			throat(0.2 + 0.4 * s(5, -0.05))
			for i in range(6):
				b[f"Tail{i + 1}"] = (Rz((6, 8, 10, 11, 12, 13)[i] + 1.5 * s(1, -0.1 * i)), None)
		return b

	def solve_leg(self, basis, P, leg, F, theta):
		"""The toes never dip into the ground, however the foot is pitched."""
		ahead = leg["ground"].y - leg["fet"].y
		low = min(Z.rot2((ahead + dy, -leg["fet"].z), theta).y for dy in (self.TOE, self.HEEL))
		super().solve_leg(basis, P, leg, Vector((F.x, F.y, max(F.z, -low))), theta)

	def leg_target(self, clip, t, f, key, leg, P):
		front, side = leg["front"], (1 if leg["ground"].x > 0 else -1)
		if clip == "Struggle" and front:
			w = 0.5 + 0.5 * math.sin(TAU * (2 * t + (0.0 if key == "FL" else 0.5)))  # pawing, one after the other
			F, th = self.stance(P, leg, -0.1 + 0.35 * w, side * 0.08)
			return F + Vector((0, 0, 0.42 * w)), th - math.radians(28) * w
		if clip == "Exhausted":  # legs flopped outwards
			return self.stance(P, leg, -0.05 if front else -0.18, side * 0.2)
		return None

	# -- export and pictures --
	def export_all(self):
		paths = super().export_all()
		for p in paths:
			D.jpeg_images(p)
			if os.path.basename(os.path.dirname(p)) != "Clips":
				colour = np.asarray(Image.open(self.tex[os.path.basename(p)[:-4].split("_")[1]]).convert("RGB"))
				maps = {k: Image.open(self.map_path(Z.OUT_TEX, k)) for k in ("normal", "mr", "glow")}
				add_maps(p, maps["normal"], maps["mr"], shine(colour, np.asarray(maps["glow"].convert("L"))))
		return paths

	def head_view(self, name):
		if name == "head_top":
			return Z.camera((0, 2.9, 11), (0, 2.9, 1.2), lens=100)
		return super().head_view(name)

	def view(self, name):
		near = dict(flank=((6, 1.6, 3.4), (0.4, 0.2, 1.3)), tail=((2.5, -7, 5), (0, -2.9, 0.7)), hand=((3.2, 4.6, 2.2), (1.25, 1.95, 0.1)),
			foot=((3.4, 1.2, 2.2), (1.2, -1.0, 0.15)), neck=((2.6, 4.6, 3.9), (0.35, 2.3, 1.6)), under=((3, 5.6, 0.3), (0, 2.6, 1.1)))
		if name in near:
			return Z.camera(*near[name], lens=75)
		if name == "top":
			return Z.camera((0.01, -0.6, 22), (0, -0.6, 0), lens=70)
		return super().view(name)

	def draft(self, args):
		self.dressed = True
		super().draft(args)
		out = f"/tmp/z6/{self.SPECIES}"

		def poser(clip, jaw):
			for pb in self.arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			self.arm.pose.bones["Jaw"].matrix_basis = self.rig.basis("Jaw", Rx(-jaw))
		if "--mouth" in args:
			self.sheet([(v, "", j) for j in (0, self.GAPE) for v in ("head_side", "head_front", "head_q", "head_top")], 560, 500, 4, f"{out}/mouth.png", poser)
		if "--near" in args:
			self.sheet([(v, "", 0) for v in ("flank", "tail", "neck", "hand", "foot", "under")], 800, 600, 3, f"{out}/near.png", poser)


if __name__ == "__main__":
	main(FireSalamander)
