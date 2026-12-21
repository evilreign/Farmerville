"""Farmerville horse generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/horse.py              # textures + export + checks
    /tmp/bvenv/bin/python assets/blender/horse.py --preview    # ...and preview renders

Follows assets/blender/ANIMAL_SPEC.md.

Modelling: the horse is a signed distance field made of soft primitives
(ellipsoids and round cones, blended with smooth unions), laid out with real
horse anatomy in "design units" (metres of a 1.6 m horse) and scaled by
K = 4.7 / 1.6 into studs. Barrel and deep girth, defined withers, sloping
shoulder blades, rounded croup and quarters, a neck set high on the chest
that is deep at the base with an arched crest and a fine throatlatch, and a
long head built in its own frame (broad flat forehead, round jowls, straight
face, soft muzzle with nostril wings and carved nostrils, lips and chin, eyes
on the sides, ears on the poll). Long legs with forearm, knee, cannon,
fetlock, sloped pastern and hoof in front, and gaskin, hock, cannon, fetlock,
pastern and hoof behind. Chunky soft mane clumps falling to the right, a
forelock, a full tail. Meshed with surface nets, smoothed, decimated
(symmetric) to ~3,800 triangles and smart-UV unwrapped.

Size (rest pose): 4.7 studs at the withers, ears 6.55 studs up, 8.2 studs
nose to tail, 1.8 wide (an R15 player is about 5.2 studs tall).

Painting: every texel of the 512 x 512 texture is mapped back to its 3D rest
position and normal, and coloured from that: soft light-top / darker-belly
gradient, soft sheen on shoulder / quarters / crest, soft occlusion in creases
(from the SDF), painted mane and tail strands with a soft hair edge, almond
eyes with a highlight, muzzle, nostrils, mouth line, inner ears, hooves, and
the variant markings (bay black points, black's blaze and hind socks, grey's
soft dapples). Same mesh / rig / clips for every variant, only the texture
differs.

Rig: the 24-bone armature from the spec (the shared 23 plus `Jaw`). Weights
come from the primitives each bone owns (soft distance blend, 4 per vertex).
The neck pivots low in the chest so Graze can stretch it forward and down.

Clips are posed with an analytic 2-bone leg IK in the side plane (front
knees point forward so the cannon folds backwards; hocks point backwards so
the cannon folds forwards), planted hooves move backwards at exactly the
ground speed, and the body height follows from what the planted legs can
reach. All clips loop (first frame == last frame), in place. Graze stretches
the neck forward and down so the muzzle crops the grass well in front of the
front hooves.

Ground speeds (studs per second at normal playback):
    Walk   3.40 studs/s  (1.0 s cycle, four-beat lateral walk, duty 0.62)
    Run   16.00 studs/s  (0.5833 s cycle = 14 frames, transverse gallop with a
                          gathered suspension phase, duty 0.24)

Units: 1 m = 1 stud. Facing +Y in Blender (-Z in Roblox), ground at z = 0.
"""

from __future__ import annotations

import math
import os
import random
import sys
import time

import bpy  # noqa: I001  (bpy must come before bmesh)
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIM = os.path.join(ASSETS, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIM, "Clips")
OUT_TEX = os.path.join(ASSETS, "textures")
OUT_PREV = os.path.join(ASSETS, "previews")

SPECIES = "Horse"
FPS = 24
TEX = 512
SEED = 1907
VOXEL = 0.0115  # design units
TARGET_TRIS = 3300

WALK_SPEED = 3.4
WALK_FRAMES = 24
RUN_SPEED = 16.0
RUN_FRAMES = 14

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]
CLIPS = ["Idle", "Walk", "Run", "Graze"]

# Horse's left is -X (it faces +Y, so +X is its right).
SIDES = {"L": -1.0, "R": 1.0}

# The horse is modelled in "design units" (metres of a real horse, 1.60 at
# the withers) and scaled by K into studs, so it stands 4.7 studs at the
# withers next to a 5.2-stud R15 player.
K = 4.7 / 1.6


# ---------------------------------------------------------------------------
# Signed distance primitives
# ---------------------------------------------------------------------------

def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


class Prim:
	"""One soft primitive: distance function, blend radius, owning bones, label."""

	def __init__(self, fn, k, bones, label):
		self.fn = fn
		self.k = k
		self.bones = bones  # dict bone->weight, or callable(P)->dict of arrays
		self.label = label


def ellipsoid(c, r, R=None):
	c = np.array(c, float)
	r = np.array(r, float)

	def f(P):
		q = P - c
		if R is not None:
			q = q @ R  # into the ellipsoid's frame (R columns = its axes)
		q0 = q / r
		q1 = q / (r * r)
		k0 = np.linalg.norm(q0, axis=-1)
		k1 = np.maximum(np.linalg.norm(q1, axis=-1), 1e-9)
		return k0 * (k0 - 1.0) / k1
	return f


def cone(a, b, ra, rb):
	a = np.array(a, float)
	b = np.array(b, float)
	ba = b - a
	bb = ba.dot(ba)

	def f(P):
		pa = P - a
		t = np.clip(pa @ ba / bb, 0.0, 1.0)
		d = np.linalg.norm(pa - t[..., None] * ba, axis=-1)
		return d - (ra + (rb - ra) * t)
	return f


def hoof(cx, cy, h, rb, rt, rr):
	def f(P):
		z = P[..., 2]
		t = np.clip(z / h, 0.0, 1.0)
		r = rb + (rt - rb) * t
		dxy = np.sqrt((P[..., 0] - cx) ** 2 + (P[..., 1] - cy) ** 2) - r + rr
		dz = np.abs(z - h * 0.5) - h * 0.5 + rr
		out = np.sqrt(np.maximum(dxy, 0) ** 2 + np.maximum(dz, 0) ** 2)
		return out + np.minimum(np.maximum(dxy, dz), 0) - rr
	return f


def smin(a, b, k):
	if k <= 0:
		return np.minimum(a, b)
	h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
	return b * (1 - h) + a * h - k * h * (1 - h)


def ramp(x, a, b):
	return np.clip((x - a) / (b - a), 0.0, 1.0)


# ---------------------------------------------------------------------------
# Anatomy (design units = metres of a real 1.6 m horse; scaled by K later)
# ---------------------------------------------------------------------------

# Head frame: HEAD0 sits inside the cranium just in front of the poll, HD runs
# down the straight face to the muzzle, HF points out of the forehead.
HEAD_ANG = -50.0
HEAD0 = np.array([0.0, 1.26, 1.975])
HD = np.array([0.0, math.cos(math.radians(HEAD_ANG)), math.sin(math.radians(HEAD_ANG))])
HF = np.array([0.0, -math.sin(math.radians(HEAD_ANG)), math.cos(math.radians(HEAD_ANG))])
HR = rot_x(HEAD_ANG)


HS = 1.1  # head scale


def hp(t, f=0.0, x=0.0):
	"""Point in the head frame: t along the face, f out of the forehead."""
	return HEAD0 + (HD * t + HF * f + np.array([x, 0.0, 0.0])) * HS


def hs(*r):
	return tuple(np.array(r) * HS)


# Neck: rotation pivot low in the chest (where the neck vertebrae dive in front
# of the shoulder blades) up to the poll.
NECK_BASE = np.array([0.0, 0.70, 1.25])
POLL = np.array([0.0, 1.20, 2.00])
MUZZLE = hp(0.55)
NECK_ANG = math.degrees(math.atan2(POLL[2] - NECK_BASE[2], POLL[1] - NECK_BASE[1]))

# Legs (side plane): front x, hind x
FX = 0.165
BX = 0.160
FRONT_HOOF_Y = 0.645
HIND_HOOF_Y = -0.635
HOOF_H = 0.09


def body_weights(P):
	"""Barrel / chest / rump skin follows Hips -> Spine -> Chest along the body."""
	y = P[..., 1]
	wh = ramp(-y, 0.05, 0.50)
	wc = ramp(y, 0.05, 0.45)
	ws = 1.0 - wh - wc
	return {"Hips": wh, "Spine": ws, "Chest": wc}


def tail_root_weights(P):
	"""The dock blends into the croup so a raised tail doesn't crease."""
	w = ramp(-P[..., 1], 0.74, 0.84)
	return {"Tail1": w, "Hips": 1.0 - w}


def neck_weights(P):
	ax = POLL - NECK_BASE
	s = (P - NECK_BASE) @ ax / ax.dot(ax)
	w = ramp(s, 0.02, 0.42)
	return {"Neck": w, "Chest": 1.0 - w}


def build_prims():
	P = []
	add = lambda fn, k, bones, label: P.append(Prim(fn, k, bones, label))
	# ---- body: barrel, deep girth, chest, withers, shoulders, croup, quarters
	add(ellipsoid((0, -0.02, 1.21), (0.295, 0.55, 0.345)), 0.0, body_weights, "body")  # barrel
	add(ellipsoid((0, 0.04, 1.03), (0.285, 0.42, 0.20)), 0.12, body_weights, "body")  # belly / girth
	add(ellipsoid((0, 0.43, 1.19), (0.245, 0.31, 0.36)), 0.12, body_weights, "body")  # forehand
	add(ellipsoid((0, 0.65, 1.10), (0.20, 0.13, 0.20)), 0.10, body_weights, "body")  # breast
	add(ellipsoid((0, 0.33, 1.47), (0.10, 0.26, 0.13), rot_x(-12)), 0.08, body_weights, "body")  # withers
	add(ellipsoid((0, -0.44, 1.31), (0.285, 0.38, 0.27)), 0.12, body_weights, "body")  # croup
	add(ellipsoid((0, -0.655, 1.24), (0.235, 0.165, 0.24)), 0.10, body_weights, "body")  # buttocks
	for side, s in SIDES.items():
		fl = f"LegF{side}_"
		bl = f"LegB{side}_"
		add(ellipsoid((s * 0.165, 0.54, 1.28), (0.095, 0.15, 0.31), rot_x(36)), 0.10, {"Chest": 0.75, fl + "Upper": 0.25}, "body")  # shoulder blade
		add(ellipsoid((s * 0.165, 0.62, 0.99), (0.10, 0.13, 0.15)), 0.08, {"Chest": 0.5, fl + "Upper": 0.5}, "body")  # point of shoulder / elbow
		add(ellipsoid((s * 0.155, -0.53, 1.10), (0.155, 0.29, 0.34), rot_x(8)), 0.10, {"Hips": 0.55, bl + "Upper": 0.45}, "body")  # thigh
	# ---- neck: deep at the base, set high on the chest, arched crest, fine throat
	nr = rot_x(NECK_ANG)
	ax = (POLL - NECK_BASE) / np.linalg.norm(POLL - NECK_BASE)
	add(ellipsoid((0, 0.60, 1.37), (0.20, 0.31, 0.29), rot_x(44)), 0.12, neck_weights, "body")
	add(ellipsoid((0, 0.86, 1.62), (0.152, 0.28, 0.205), rot_x(46)), 0.10, neck_weights, "body")
	add(ellipsoid((0, 1.05, 1.84), (0.10, 0.22, 0.14), rot_x(48)), 0.08, neck_weights, "body")
	add(ellipsoid((0, 0.76, 1.74), (0.09, 0.42, 0.105), rot_x(34)), 0.10, neck_weights, "body")  # crest
	# ---- head: broad flat forehead, round jowls, long straight face, soft muzzle
	add(ellipsoid(hp(0.04, 0.0), hs(0.112, 0.13, 0.115), HR), 0.06, {"Head": 1.0}, "head")  # cranium / poll
	add(ellipsoid(hp(0.15, 0.04), hs(0.112, 0.16, 0.07), HR), 0.06, {"Head": 1.0}, "head")  # flat forehead
	for s in (-1, 1):
		add(ellipsoid(hp(0.12, -0.085, s * 0.068), hs(0.055, 0.125, 0.115), HR), 0.06, {"Head": 0.8, "Jaw": 0.2}, "head")  # jowl
		add(ellipsoid(hp(0.15, 0.075, s * 0.088), hs(0.04, 0.06, 0.03), HR), 0.04, {"Head": 1.0}, "head")  # brow
	add(ellipsoid(hp(0.27, -0.01), hs(0.085, 0.17, 0.098), HR), 0.07, {"Head": 1.0}, "head")  # face
	add(ellipsoid(hp(0.41, -0.015), hs(0.071, 0.14, 0.085), HR), 0.06, {"Head": 1.0}, "head")  # nose
	add(ellipsoid(hp(0.535, -0.03), hs(0.087, 0.088, 0.097), HR), 0.06, {"Head": 1.0}, "muzzle")  # muzzle
	add(ellipsoid(hp(0.585, -0.07), hs(0.068, 0.05, 0.055), HR), 0.04, {"Head": 1.0}, "muzzle")  # upper lip
	add(ellipsoid(hp(0.525, -0.118), hs(0.054, 0.075, 0.038), HR), 0.03, {"Jaw": 1.0}, "muzzle")  # lower lip / chin
	add(ellipsoid(hp(0.30, -0.105), hs(0.05, 0.20, 0.04), HR), 0.06, {"Head": 0.5, "Jaw": 0.5}, "head")  # jaw line
	for s in (-1, 1):
		add(ellipsoid(hp(0.545, 0.012, s * 0.05), hs(0.036, 0.05, 0.042), HR), 0.03, {"Head": 1.0}, "muzzle")  # nostril wing
		ear = "EarL" if s < 0 else "EarR"
		eb, et = ear_points(s)
		add(cone(eb, et, 0.04, 0.008), 0.03, {ear: 1.0}, "ear")
		mid = eb + (et - eb) * 0.42
		add(ellipsoid(mid, (0.047, 0.027, 0.085), ear_rot(s)), 0.025, {ear: 1.0}, "ear")
	# ---- legs: long, clean, with knees / hocks, fetlocks, sloped pasterns
	for side, s in SIDES.items():
		fl = f"LegF{side}_"
		bl = f"LegB{side}_"
		x = s * FX
		hy = FRONT_HOOF_Y
		add(ellipsoid((x, 0.57, 0.84), (0.078, 0.095, 0.16)), 0.08, {fl + "Upper": 1.0}, "leg")  # forearm muscle
		add(cone((x, 0.57, 0.92), (x, 0.59, 0.52), 0.078, 0.052), 0.05, {fl + "Upper": 1.0}, "leg")  # forearm
		add(ellipsoid((x, 0.595, 0.49), (0.056, 0.062, 0.066)), 0.03, {fl + "Upper": 0.5, fl + "Lower": 0.5}, "leg")  # knee
		add(cone((x, 0.592, 0.46), (x, 0.588, 0.19), 0.044, 0.042), 0.03, {fl + "Lower": 1.0}, "leg")  # cannon
		add(ellipsoid((x, 0.583, 0.165), (0.052, 0.062, 0.056)), 0.03, {fl + "Lower": 0.5, fl + "Hoof": 0.5}, "leg")  # fetlock
		add(cone((x, 0.592, 0.15), (x, hy - 0.012, 0.085), 0.044, 0.049), 0.025, {fl + "Hoof": 1.0}, "leg")  # pastern
		add(hoof(x, hy, HOOF_H, 0.07, 0.056, 0.014), 0.02, {fl + "Hoof": 1.0}, "hoof")
		x = s * BX
		hy = HIND_HOOF_Y
		add(cone((x, -0.475, 0.98), (x, -0.700, 0.58), 0.115, 0.062), 0.08, {bl + "Upper": 1.0}, "leg")  # gaskin
		add(ellipsoid((x, -0.720, 0.535), (0.054, 0.075, 0.07)), 0.03, {bl + "Upper": 0.5, bl + "Lower": 0.5}, "leg")  # hock
		add(ellipsoid((x, -0.770, 0.575), (0.032, 0.04, 0.045)), 0.03, {bl + "Upper": 0.5, bl + "Lower": 0.5}, "leg")  # point of hock
		add(cone((x, -0.715, 0.50), (x, -0.692, 0.19), 0.047, 0.043), 0.03, {bl + "Lower": 1.0}, "leg")  # cannon
		add(ellipsoid((x, -0.690, 0.165), (0.052, 0.062, 0.056)), 0.03, {bl + "Lower": 0.5, bl + "Hoof": 0.5}, "leg")  # fetlock
		add(cone((x, -0.683, 0.15), (x, hy - 0.012, 0.085), 0.044, 0.048), 0.025, {bl + "Hoof": 1.0}, "leg")  # pastern
		add(hoof(x, hy, HOOF_H, 0.068, 0.055, 0.014), 0.02, {bl + "Hoof": 1.0}, "hoof")
	# ---- tail: dock set high on the croup, then a full fall of soft hair
	add(cone((0, -0.74, 1.52), (0, -0.86, 1.38), 0.06, 0.068), 0.05, tail_root_weights, "tail")
	add(cone((0, -0.86, 1.38), (0, -0.95, 1.02), 0.08, 0.12), 0.04, {"Tail2": 1.0}, "tail")
	add(cone((0, -0.95, 1.02), (0, -0.98, 0.56), 0.12, 0.055), 0.04, {"Tail3": 1.0}, "tail")
	for (x, y, z, r, b) in ((-0.05, -0.92, 1.16, (0.07, 0.08, 0.17), "Tail2"), (0.055, -0.95, 1.00, (0.075, 0.085, 0.19), "Tail2"),
			(-0.045, -0.97, 0.80, (0.072, 0.078, 0.17), "Tail3"), (0.042, -0.98, 0.66, (0.06, 0.068, 0.13), "Tail3")):
		add(ellipsoid((x, y, z), r, rot_x(-6)), 0.04, {b: 1.0}, "tail")
	return P


def ear_points(s):
	base = hp(-0.025, 0.098, s * 0.062)
	d = np.array([s * 0.24, 0.16, 1.0])
	d = d / np.linalg.norm(d)
	return base, base + d * 0.165


def ear_rot(s):
	_, et = ear_points(s)
	eb, _ = ear_points(s)
	z = (et - eb) / np.linalg.norm(et - eb)
	y = np.array([0.0, 1.0, 0.0])
	x = np.cross(y, z)
	x /= np.linalg.norm(x)
	y = np.cross(z, x)
	return np.stack([x, y, z], axis=1)


def NOSTRIL_AT(s):
	return hp(0.555, 0.005, s * 0.085)


def carve_prims():
	"""Smooth subtractions: nostril openings."""
	out = []
	for s in (-1, 1):
		out.append(Prim(ellipsoid(NOSTRIL_AT(s), hs(0.018, 0.028, 0.026), HR), 0.02, {}, "carve"))
	return out


def mane_prims(sdf_body):
	"""Chunky clumps along the neck crest, found on the actual surface."""
	out = []
	a = np.array([0.0, 0.40, 1.60])  # withers end
	b = POLL + np.array([0.0, -0.01, 0.02])  # poll end
	n = 13
	for i in range(n):
		t = i / (n - 1)
		o = a + (b - a) * t
		ang = math.degrees(math.atan2(b[2] - a[2], b[1] - a[1]))
		dors = np.array([0, -math.sin(math.radians(ang)), math.cos(math.radians(ang))])
		p = surface_point(sdf_body, o - dors * 0.12, dors, far=0.4)
		side = 0.045 if i % 2 else 0.0  # the mane falls to the right
		size = 0.8 + 0.2 * math.sin(math.pi * min(1.0, t * 1.3))
		c = p - dors * 0.012 + np.array([side, 0, 0])
		r = (0.055 * size, 0.10 * size, 0.07 * size)
		w = {"Neck": 1.0} if t > 0.25 else {"Neck": 0.4 + 2.4 * t, "Chest": 0.6 - 2.4 * t}
		out.append(Prim(ellipsoid(c, r, rot_x(ang + 25)), 0.04, w, "mane"))
	# forelock tumbling between the ears onto the forehead
	fh = surface_point(sdf_body, hp(0.07, 0.0), HF, far=0.4)
	out.append(Prim(ellipsoid(fh + HD * 0.01, (0.05, 0.10, 0.035), HR), 0.03, {"Head": 1.0}, "mane"))
	top = surface_point(sdf_body, hp(-0.03, 0.0), HF + HD * -0.3, far=0.4)
	out.append(Prim(ellipsoid(top, (0.05, 0.06, 0.05)), 0.03, {"Head": 1.0}, "mane"))
	return out


def surface_point(sdf, origin, direction, far=1.0):
	"""Bisect along a ray from inside the body to where the SDF crosses 0."""
	o = np.array(origin, float)
	d = np.array(direction, float)
	d = d / np.linalg.norm(d)
	lo, hi = 0.0, far
	for _ in range(40):
		m = (lo + hi) / 2
		if sdf((o + d * m)[None])[0] < 0:
			lo = m
		else:
			hi = m
	return o + d * lo


def make_sdf(prims, carves=()):
	def sdf(P):
		d = None
		for pr in prims:
			v = pr.fn(P)
			d = v if d is None else smin(d, v, pr.k)
		for pr in carves:
			d = -smin(-d, pr.fn(P), pr.k)
		return d
	return sdf


EYE_T, EYE_F = 0.165, 0.03


def eye_centers(sdf):
	return [surface_point(sdf, hp(EYE_T, EYE_F), (s * 1.0, 0.12, 0.05), far=0.4) for s in (-1, 1)]


def eye_prims(sdf):
	out = []
	for s, p in zip((-1, 1), eye_centers(sdf)):
		out.append(Prim(ellipsoid(p - np.array([s * 0.012, 0, 0]), (0.024, 0.036, 0.028), HR), 0.02, {"Head": 1.0}, "eye"))
	return out


# ---------------------------------------------------------------------------
# Meshing
# ---------------------------------------------------------------------------

def surface_nets(F, origin, h):
	"""Naive surface nets: one vertex per sign-changing cell, quads across edges."""
	nx, ny, nz = F.shape
	inside = F < 0
	offs = [(i, j, k) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
	C = [F[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for (i, j, k) in offs]
	edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
	acc = np.zeros(C[0].shape + (3,))
	cnt = np.zeros(C[0].shape)
	for a, b in edges:
		fa, fb = C[a], C[b]
		m = (fa < 0) != (fb < 0)
		t = np.where(m, fa / np.where(m, fa - fb, 1.0), 0.0)
		oa = np.array(offs[a], float)
		ob = np.array(offs[b], float)
		acc += m[..., None] * (oa + t[..., None] * (ob - oa))
		cnt += m
	cell = cnt > 0
	ids = np.full(cnt.shape, -1, np.int64)
	ids[cell] = np.arange(cell.sum())
	idx = np.argwhere(cell)
	verts = origin + h * (idx + acc[cell] / cnt[cell][:, None])
	quads = []
	# x edges
	m = inside[:-1, 1:-1, 1:-1] != inside[1:, 1:-1, 1:-1]
	for (i, j, k) in np.argwhere(m):
		j += 1
		k += 1
		q = [ids[i, j - 1, k - 1], ids[i, j, k - 1], ids[i, j, k], ids[i, j - 1, k]]
		quads.append(q if inside[i, j, k] else q[::-1])
	m = inside[1:-1, :-1, 1:-1] != inside[1:-1, 1:, 1:-1]
	for (i, j, k) in np.argwhere(m):
		i += 1
		k += 1
		q = [ids[i - 1, j, k - 1], ids[i - 1, j, k], ids[i, j, k], ids[i, j, k - 1]]
		quads.append(q if inside[i, j, k] else q[::-1])
	m = inside[1:-1, 1:-1, :-1] != inside[1:-1, 1:-1, 1:]
	for (i, j, k) in np.argwhere(m):
		i += 1
		j += 1
		q = [ids[i - 1, j - 1, k], ids[i, j - 1, k], ids[i, j, k], ids[i - 1, j, k]]
		quads.append(q if inside[i, j, k] else q[::-1])
	return verts, quads


def build_mesh(sdf):
	t0 = time.time()
	lo = np.array([-0.40, -1.16, -VOXEL * 1.5])
	hi = np.array([0.40, 1.78, 2.34])
	n = np.ceil((hi - lo) / VOXEL).astype(int) + 1
	# keep the grid symmetric about x = 0
	lo[0] = -VOXEL * (n[0] - 1) / 2
	xs = [lo[i] + VOXEL * np.arange(n[i]) for i in range(3)]
	F = np.empty(tuple(n))
	X, Y = np.meshgrid(xs[0], xs[1], indexing="ij")
	for kz, z in enumerate(xs[2]):  # slice by slice: low memory
		Pz = np.stack([X, Y, np.full_like(X, z)], axis=-1)
		F[:, :, kz] = sdf(Pz)
	verts, quads = surface_nets(F, lo, VOXEL)
	print(f"  surface nets: {len(verts)} verts, {len(quads)} quads ({time.time() - t0:.1f}s)")
	me = bpy.data.meshes.new("Body")
	me.from_pydata(verts.tolist(), [], [list(map(int, q)) for q in quads])
	me.update()
	bm = bmesh.new()
	bm.from_mesh(me)
	bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
	nm = [e for e in bm.edges if not e.is_manifold]
	nmv = [v for v in bm.verts if not v.is_manifold]
	print(f"  raw mesh: non-manifold edges {len(nm)}, verts {len(nmv)}", [tuple(round(c, 2) for c in v.co) for v in nmv[:8]])
	for _ in range(2):
		bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if v.co.z > 0.012], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
	bm.to_mesh(me)
	bm.free()
	ob = bpy.data.objects.new("Body", me)
	bpy.context.scene.collection.objects.link(ob)
	bpy.context.view_layer.objects.active = ob
	ob.select_set(True)
	tris = sum(len(p.vertices) - 2 for p in me.polygons)
	dec = ob.modifiers.new("Decimate", "DECIMATE")
	dec.decimate_type = "COLLAPSE"
	dec.ratio = TARGET_TRIS / tris
	dec.use_collapse_triangulate = True
	bpy.ops.object.modifier_apply(modifier=dec.name)
	bm = bmesh.new()
	bm.from_mesh(me)
	# exact left/right symmetry: keep the +X half and mirror it
	bmesh.ops.symmetrize(bm, input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction="X", dist=1e-4)
	bmesh.ops.triangulate(bm, faces=bm.faces)
	for v in bm.verts:
		if v.co.z < 0.008:
			v.co.z = 0.0
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
	bm.to_mesh(me)
	bm.free()
	if me.validate(verbose=False):
		print("  mesh needed validation fixes (duplicate faces from decimation removed)")
	bm = bmesh.new()
	bm.from_mesh(me)
	nonman = sum(1 for e in bm.edges if not e.is_manifold)
	if "--debug" in sys.argv:
		print("   non-manifold at", [tuple(round(c, 2) for c in e.verts[0].co) for e in bm.edges if not e.is_manifold][:20])
	bm.free()
	me.shade_smooth()
	print(f"  decimated: {len(me.polygons)} tris, {len(me.vertices)} verts, non-manifold edges {nonman}")
	# UVs
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.012, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	return ob


def upscale_head_uvs(ob, factor=1.8):
	"""Give the face more texels (eyes, blaze) and repack."""
	me = ob.data
	bpy.ops.object.mode_set(mode="EDIT")
	bm = bmesh.from_edit_mesh(me)
	uvl = bm.loops.layers.uv.active
	for f in bm.faces:
		c = f.calc_center_median()
		f.select = c.y > 1.08 and c.z > 1.42
	bmesh.update_edit_mesh(me)
	area_sel = [f for f in bm.faces if f.select]
	if area_sel:
		for f in area_sel:
			for l in f.loops:
				l[uvl].uv *= factor
	bmesh.update_edit_mesh(me)
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.select_all(action="SELECT")
	bpy.ops.uv.pack_islands(rotate=True, margin=0.01)
	bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Painting
# ---------------------------------------------------------------------------

VARIANTS = {
	"Bay": dict(
		top=(184, 112, 64), mid=(156, 88, 50), belly=(126, 72, 44),
		mane=(58, 44, 40), mane_hi=(92, 70, 60), points=(64, 50, 46), points_z=0.56,
		muzzle=(78, 58, 50), hoof=(84, 72, 68), eye=(34, 26, 24), inner_ear=(96, 60, 44)),
	"Chestnut": dict(
		top=(224, 138, 70), mid=(200, 112, 56), belly=(170, 92, 50),
		mane=(222, 146, 80), mane_hi=(244, 186, 116), points=None,
		muzzle=(166, 100, 66), hoof=(118, 94, 76), eye=(40, 28, 24), inner_ear=(150, 82, 54)),
	"Black": dict(
		top=(92, 90, 102), mid=(70, 68, 80), belly=(58, 56, 66),
		mane=(46, 46, 54), mane_hi=(84, 84, 96), points=None,
		muzzle=(62, 60, 70), hoof=(90, 82, 80), eye=(26, 24, 28), inner_ear=(58, 54, 62),
		blaze=(242, 238, 228), socks=(236, 232, 222)),
	"Grey": dict(
		top=(212, 214, 222), mid=(184, 186, 198), belly=(156, 158, 172),
		mane=(238, 238, 242), mane_hi=(206, 206, 216), points=(150, 150, 164), points_z=0.36,
		muzzle=(126, 120, 132), hoof=(104, 96, 98), eye=(36, 30, 34), inner_ear=(150, 140, 150),
		dapples=(234, 236, 240)),
}


def C(rgb):
	return np.array(rgb, float) / 255.0


def smoothstep(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def mix(a, b, t):
	t = np.asarray(t)[..., None] if np.ndim(t) else t
	return a * (1 - t) + b * t


def rasterize(me, S):
	me.calc_loop_triangles()
	nt = len(me.loop_triangles)
	tl = np.zeros(nt * 3, np.int64)
	tv = np.zeros(nt * 3, np.int64)
	me.loop_triangles.foreach_get("loops", tl)
	me.loop_triangles.foreach_get("vertices", tv)
	uv = np.zeros(len(me.loops) * 2)
	me.uv_layers.active.data.foreach_get("uv", uv)
	uv = uv.reshape(-1, 2)
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3)
	nor = np.array([v.normal[:] for v in me.vertices])
	P = np.zeros((S, S, 3))
	N = np.zeros((S, S, 3))
	M = np.zeros((S, S), bool)
	for t in range(nt):
		L = tl[t * 3:t * 3 + 3]
		V = tv[t * 3:t * 3 + 3]
		q = uv[L] * S - 0.5
		x0, y0 = np.floor(q.min(0)).astype(int) - 1
		x1, y1 = np.ceil(q.max(0)).astype(int) + 1
		x0, y0 = max(x0, 0), max(y0, 0)
		x1, y1 = min(x1, S - 1), min(y1, S - 1)
		if x1 < x0 or y1 < y0:
			continue
		gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
		a, b, c = q
		den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
		if abs(den) < 1e-12:
			continue
		w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den
		w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den
		w2 = 1 - w0 - w1
		ins = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
		if not ins.any():
			continue
		W = np.stack([w0[ins], w1[ins], w2[ins]], -1)
		yy, xx = gy[ins], gx[ins]
		P[yy, xx] = W @ co[V]
		N[yy, xx] = W @ nor[V]
		M[yy, xx] = True
	N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
	return P, N, M


def dilate(img, M, iters=16):
	img = img.copy()
	M = M.copy()
	for _ in range(iters):
		acc = np.zeros_like(img)
		cnt = np.zeros(M.shape)
		for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
			sh = np.roll(np.roll(img * M[..., None], dy, 0), dx, 1)
			shm = np.roll(np.roll(M, dy, 0), dx, 1)
			acc += sh
			cnt += shm
		new = (~M) & (cnt > 0)
		img[new] = acc[new] / cnt[new][:, None]
		M = M | new
	img[~M] = img[M].mean(0)
	return img


class Painter:
	def __init__(self, ob, prims, sdf):
		self.P, self.N, self.M = rasterize(ob.data, TEX)
		p = self.P[self.M]
		n = self.N[self.M]
		self.p, self.n = p, n
		D = np.stack([pr.fn(p) for pr in prims])
		labels = np.array([pr.label for pr in prims])
		self.label = labels[np.argmin(D, axis=0)]
		# soft hair mask so the mane / tail edge is a brushed blend, not a pixel step
		ishair = np.isin(labels, ["mane", "tail"])
		dh = D[ishair].min(0)
		dn = D[~ishair].min(0)
		self.hair = smoothstep(0.012, -0.012, dh - dn)
		# soft occlusion from the field
		ao1 = np.clip(sdf(p + n * 0.035) / 0.035, 0, 1)
		ao2 = np.clip(sdf(p + n * 0.10) / 0.10, 0, 1)
		self.ao = 0.55 * ao1 + 0.45 * ao2
		rng = np.random.default_rng(SEED)
		# jittered 3D points for dapples (Worley F1)
		self.cell = 0.12
		self.jit = rng.uniform(0.15, 0.85, size=(40, 40, 40, 3))
		self.eyes = eye_centers(sdf)
		self.nostrils = [NOSTRIL_AT(s) for s in (-1, 1)]

	def worley(self, p):
		cs = self.cell
		g = np.floor(p / cs).astype(int)
		best = np.full(len(p), 9.0)
		for dx in (-1, 0, 1):
			for dy in (-1, 0, 1):
				for dz in (-1, 0, 1):
					c = g + np.array([dx, dy, dz])
					j = self.jit[c[:, 0] % 40, c[:, 1] % 40, c[:, 2] % 40]
					q = (c + j) * cs
					best = np.minimum(best, np.linalg.norm(p - q, axis=1))
		return best

	def paint(self, v):
		p, n, lab = self.p, self.n, self.label
		x, y, z = p[:, 0], p[:, 1], p[:, 2]
		up = n[:, 2]
		# --- coat: light top, darker belly, soft and painterly
		lit = smoothstep(-0.55, 0.85, up)
		col = mix(C(v["mid"]), C(v["top"]), lit)
		belly = smoothstep(-0.2, -0.85, up) * smoothstep(1.3, 0.9, z)
		col = mix(col, C(v["belly"]), belly * 0.85)
		# soft sheen on the big muscles (shoulder, quarters, neck crest)
		sheen = 0.0
		for c, r in (((0.20, 0.52, 1.30), 0.22), ((0.20, -0.48, 1.32), 0.26), ((0.12, 0.85, 1.70), 0.18)):
			d = np.hypot(y - c[1], z - c[2])
			sheen = sheen + smoothstep(r, 0.0, d) * smoothstep(0.1, 0.7, np.abs(n[:, 0]))
		col = col * (1.0 + 0.07 * np.clip(sheen, 0, 1))[:, None]
		# gentle large brush washes (smooth, not noise)
		wash = 0.5 + 0.5 * np.sin(y * 4.0 + z * 3.0 + 0.7) * np.sin(z * 3.5 - y * 1.7)
		col = col * (0.96 + 0.07 * wash[:, None])
		# grey: soft dapples on barrel / rump / shoulders
		if "dapples" in v:
			f1 = self.worley(p * np.array([1.0, 1.0, 1.15]))
			spot = smoothstep(0.066, 0.026, f1)
			reg = smoothstep(0.85, 1.15, z) * smoothstep(0.95, 0.6, y) * np.isin(lab, ["body"])
			col = mix(col, col * 0.92, reg * 0.8)
			col = mix(col, C(v["dapples"]), spot * reg * 0.32)
		# legs: points (darker lower legs)
		legs = np.isin(lab, ["leg", "hoof"])
		if v.get("points") is not None:
			pz = v.get("points_z", 0.56)
			t = smoothstep(pz + 0.10, pz - 0.05, z) * legs
			col = mix(col, C(v["points"]) * (0.92 + 0.12 * lit[:, None]), t)
		if "socks" in v:
			t = smoothstep(0.30, 0.24, z) * legs * (y < 0)
			col = mix(col, C(v["socks"]) * (0.94 + 0.08 * lit[:, None]), t)
		# hooves
		h = smoothstep(HOOF_H + 0.008, HOOF_H - 0.006, z) * (lab == "hoof")
		hc = C(v["hoof"]) * (0.9 + 0.18 * smoothstep(0.0, HOOF_H, z))[:, None]
		col = mix(col, hc, h)
		# --- head, in the head frame: th along the face (0 poll .. 1 lips), fh out of the forehead
		q = p - HEAD0
		th = (q @ HD) / (0.6 * HS)
		fh = (q @ HF) / HS
		head = np.isin(lab, ["head", "muzzle", "eye"])
		mz = smoothstep(0.70, 0.88, th) * head
		col = mix(col, C(v["muzzle"]), mz * 0.9)
		if "blaze" in v:
			fr = smoothstep(0.05, 0.35, n @ HF)
			w = 0.035 + 0.025 * smoothstep(0.35, 0.10, th) + 0.02 * smoothstep(0.75, 0.95, th)
			bl = smoothstep(w + 0.012, w - 0.006, np.abs(x)) * fr * smoothstep(0.08, 0.15, th) * smoothstep(1.06, 0.98, th)
			bl *= head | (lab == "mane")
			col = mix(col, C(v["blaze"]) * (0.95 + 0.06 * lit[:, None]), bl)
		for nq in self.nostrils:
			d = np.linalg.norm((p - nq) * np.array([1.0, 1.0, 0.8]), axis=1)
			col = mix(col, C(v["muzzle"]) * 0.42, smoothstep(0.034, 0.016, d) * 0.9)
		# mouth line between the upper lip and the chin
		mouth = smoothstep(0.012, 0.0, np.abs(fh + 0.093 - (th - 0.9) * 0.05)) * smoothstep(0.80, 0.86, th) * head
		col = mix(col, C(v["muzzle"]) * 0.5, mouth * 0.7)
		# ears: darker inner face, dark tips
		ear = lab == "ear"
		inner = ear * smoothstep(0.1, 0.6, n[:, 1]) * smoothstep(2.09, 2.12, z)
		col = mix(col, C(v["inner_ear"]), inner * 0.85)
		tip = ear * smoothstep(2.16, 2.23, z)
		col = mix(col, C(v["mane"]), tip * 0.55)
		# --- mane and tail: painted strands, darker roots, light tips
		hair = self.hair
		if hair.any():
			strands = 0.5 + 0.5 * np.sin(x * 90 + y * 30 + np.sin(z * 12) * 2.0)
			root_t = np.where(lab == "tail", smoothstep(1.5, 0.7, z), smoothstep(-0.1, 0.25, n @ np.array([0, -0.6, 0.8])))
			hc = mix(C(v["mane"]) * 0.88, C(v["mane_hi"]), root_t * 0.55 + lit * 0.3)
			hc = hc * (0.93 + 0.1 * strands[:, None])
			col = mix(col, hc, hair)
		# --- eyes: dark almond, soft lid ring, small highlight (side of the head)
		for i, eq in enumerate(self.eyes):
			s = -1 if i == 0 else 1
			d = p - eq
			a = d @ HD
			b = d @ HF
			side = (x * s) > 0.06
			e = np.sqrt((a / 0.036) ** 2 + (b / 0.026) ** 2 + (d[:, 0] / 0.05) ** 2)
			col = mix(col, col * 0.62, smoothstep(1.45, 1.12, e) * side)  # soft lid / socket shadow
			col = mix(col, C(v["eye"]), smoothstep(1.06, 0.9, e) * side)
			hi = np.sqrt(((a + 0.010) / 0.010) ** 2 + ((b - 0.010) / 0.009) ** 2 + (d[:, 0] / 0.05) ** 2)
			col = mix(col, C((250, 248, 240)), smoothstep(1.0, 0.55, hi) * side * 0.9)
		# soft occlusion / creases
		shade = 0.74 + 0.26 * self.ao
		col = col * shade[:, None]
		img = np.zeros((TEX, TEX, 3))
		img[self.M] = np.clip(col, 0, 1)
		return dilate(img, self.M)


def save_png(img, path, name):
	S = img.shape[0]
	rgba = np.ones((S, S, 4))
	rgba[..., :3] = img
	im = bpy.data.images.new(name, S, S, alpha=False)
	im.pixels.foreach_set(rgba.ravel().astype(np.float32))
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()
	bpy.data.images.remove(im)


def make_material(path):
	mat = bpy.data.materials.new(SPECIES)
	mat.use_nodes = True
	nt = mat.node_tree
	bsdf = nt.nodes.get("Principled BSDF")
	tex = nt.nodes.new("ShaderNodeTexImage")
	tex.image = bpy.data.images.load(path, check_existing=True)
	nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
	bsdf.inputs["Roughness"].default_value = 0.85
	if "Specular IOR Level" in bsdf.inputs:
		bsdf.inputs["Specular IOR Level"].default_value = 0.2
	mat.use_backface_culling = True
	return mat, tex


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------

def bone_table():
	"""Bones in design units (build_armature scales them by K)."""
	jaw0 = hp(0.10, -0.07)
	jaw1 = hp(0.55, -0.12)
	B = {
		"Root": ((0, 0, 0), (0, 0.3, 0), None),
		"Hips": ((0, -0.12, 1.30), (0, -0.56, 1.36), "Root"),
		"Spine": ((0, -0.12, 1.32), (0, 0.28, 1.36), "Hips"),
		"Chest": ((0, 0.28, 1.36), tuple(NECK_BASE), "Spine"),
		"Neck": (tuple(NECK_BASE), tuple(POLL), "Chest"),
		"Head": (tuple(POLL), tuple(MUZZLE), "Neck"),
		"Jaw": (tuple(jaw0), tuple(jaw1), "Head"),
		"Tail1": ((0, -0.74, 1.52), (0, -0.86, 1.38), "Hips"),
		"Tail2": ((0, -0.86, 1.38), (0, -0.95, 1.02), "Tail1"),
		"Tail3": ((0, -0.95, 1.02), (0, -0.98, 0.58), "Tail2"),
	}
	for side, s in SIDES.items():
		eb, et = ear_points(s)
		B["Ear" + side] = (tuple(eb), tuple(et), "Head")
		x = s * FX
		B[f"LegF{side}_Upper"] = ((x, 0.575, 1.14), (x, 0.597, 0.49), "Chest")
		B[f"LegF{side}_Lower"] = ((x, 0.597, 0.49), (x, 0.584, 0.165), f"LegF{side}_Upper")
		B[f"LegF{side}_Hoof"] = ((x, 0.584, 0.165), (x, FRONT_HOOF_Y + 0.07, 0.0), f"LegF{side}_Lower")
		x = s * BX
		B[f"LegB{side}_Upper"] = ((x, -0.50, 1.22), (x, -0.722, 0.535), "Hips")
		B[f"LegB{side}_Lower"] = ((x, -0.722, 0.535), (x, -0.690, 0.165), f"LegB{side}_Upper")
		B[f"LegB{side}_Hoof"] = ((x, -0.690, 0.165), (x, HIND_HOOF_Y + 0.068, 0.0), f"LegB{side}_Lower")
	return B


# toe pivot used for heel-off (front edge of the hoof sole), design units
TOE_FRONT = FRONT_HOOF_Y + 0.066
TOE_BACK = HIND_HOOF_Y + 0.064


def build_armature():
	B = bone_table()
	ad = bpy.data.armatures.new("Armature")
	arm = bpy.data.objects.new("Armature", ad)
	bpy.context.scene.collection.objects.link(arm)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.object.mode_set(mode="EDIT")
	for name, (h, t, par) in B.items():
		eb = ad.edit_bones.new(name)
		eb.head = Vector(h) * K
		eb.tail = Vector(t) * K
		eb.roll = 0.0
		eb.use_deform = True
	for name, (h, t, par) in B.items():
		if par:
			ad.edit_bones[name].parent = ad.edit_bones[par]
			ad.edit_bones[name].use_connect = False
	bpy.ops.object.mode_set(mode="OBJECT")
	for pb in arm.pose.bones:
		pb.rotation_mode = "QUATERNION"
	return arm


def skin(ob, arm, prims, tau=0.03):
	me = ob.data
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3) / K  # prims live in design units
	D = np.stack([pr.fn(co) for pr in prims])
	W = np.exp(-(D - D.min(0)) / tau)
	acc = {}
	for pr, w in zip(prims, W):
		bw = pr.bones(co) if callable(pr.bones) else pr.bones
		for b, f in bw.items():
			acc[b] = acc.get(b, 0) + w * f
	names = list(acc)
	A = np.stack([acc[b] for b in names])
	A = A / A.sum(0)
	order = np.argsort(-A, axis=0)[:4]
	for b in arm.data.bones:
		ob.vertex_groups.new(name=b.name)
	for vi in range(len(co)):
		top = order[:, vi]
		ws = A[top, vi]
		ws = np.where(ws < 0.02, 0, ws)
		ws = ws / ws.sum()
		for bi, w in zip(top, ws):
			if w > 0:
				ob.vertex_groups[names[bi]].add([vi], float(w), "REPLACE")
	mod = ob.modifiers.new("Armature", "ARMATURE")
	mod.object = arm
	ob.parent = arm


# ---------------------------------------------------------------------------
# Posing: FK mirror of Blender's pose evaluation + side-plane leg IK
# ---------------------------------------------------------------------------

def qx(deg):
	return Quaternion((1, 0, 0), math.radians(deg))


def qz(deg):
	return Quaternion((0, 0, 1), math.radians(deg))


def qy(deg):
	return Quaternion((0, 1, 0), math.radians(deg))


class Leg:
	def __init__(self, rig, prefix, toe_y):
		self.u, self.l, self.h = prefix + "Upper", prefix + "Lower", prefix + "Hoof"
		R = rig.rest
		self.A0 = R[self.u].translation.copy()
		self.B0 = R[self.l].translation.copy()
		self.C0 = R[self.h].translation.copy()
		self.D0 = (R[self.h] @ Vector((0, rig.length[self.h], 0, 1))).to_3d()
		self.T0 = Vector((self.A0.x, toe_y * K, 0.0))
		self.L1 = (self.B0 - self.A0).length
		self.L2 = (self.C0 - self.B0).length
		u = self.C0 - self.A0
		v = self.B0 - self.A0
		self.bend = 1.0 if (u.y * v.z - u.z * v.y) > 0 else -1.0
		self.front = "LegF" in prefix

	def C_from_pivot(self, T, phi):
		return T + qx(phi) @ (self.C0 - self.T0)


class Rig:
	def __init__(self, arm):
		self.arm = arm
		self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
		self.length = {b.name: b.length for b in arm.data.bones}
		self.order = []
		todo = [b for b in arm.data.bones if b.parent is None]
		while todo:
			b = todo.pop(0)
			self.order.append(b.name)
			todo += list(b.children)
		self.legs = {}
		for side in SIDES:
			self.legs[f"F{side}"] = Leg(self, f"LegF{side}_", TOE_FRONT)
			self.legs[f"B{side}"] = Leg(self, f"LegB{side}_", TOE_BACK)

	def p0(self, name, posed):
		par = self.parent[name]
		if par is None:
			return self.rest[name].copy()
		return posed[par] @ self.rest[par].inverted() @ self.rest[name]

	def aim(self, name, posed, basis, direction):
		P0 = self.p0(name, posed)
		R0 = P0.to_quaternion()
		y0 = (R0 @ Vector((0, 1, 0))).normalized()
		qw = y0.rotation_difference(direction.normalized())
		q = R0.inverted() @ qw @ R0
		basis[name] = (Vector(), q)
		posed[name] = P0 @ q.to_matrix().to_4x4()

	def solve(self, body, legs):
		"""body: bone -> dict(rot=world-axis Quaternion, loc=world Vector).
		legs: leg key -> (C target Vector, hoof angle deg). Returns basis, posed, errors."""
		basis, posed, err = {}, {}, {}
		for name in self.order:
			if name in posed:
				continue
			leg = next((lg for lg in self.legs.values() if lg.u == name), None)
			if leg is not None:
				key = next(k for k, lg in self.legs.items() if lg is leg)
				Ct, phi = legs[key]
				A = self.p0(leg.u, posed).translation
				Ct = Vector((A.x, Ct.y, Ct.z))
				a2 = Vector((A.y, A.z))
				c2 = Vector((Ct.y, Ct.z))
				d = (c2 - a2).length
				dd = min(max(d, abs(leg.L1 - leg.L2) + 1e-4), (leg.L1 + leg.L2) * 0.9995)
				u = (c2 - a2) / max(d, 1e-9)
				a = (leg.L1 ** 2 - leg.L2 ** 2 + dd ** 2) / (2 * dd)
				h = math.sqrt(max(leg.L1 ** 2 - a * a, 0.0))
				nrm = Vector((-u.y, u.x))
				b2 = a2 + u * a + nrm * h * leg.bend
				Bw = Vector((A.x, b2.x, b2.y))
				self.aim(leg.u, posed, basis, Bw - A)
				self.aim(leg.l, posed, basis, Ct - Bw)
				self.aim(leg.h, posed, basis, qx(phi) @ (leg.D0 - leg.C0))
				err[key] = (posed[leg.h].translation - Ct).length
				continue
			P0 = self.p0(name, posed)
			R0 = P0.to_quaternion()
			spec = body.get(name, {})
			qw = spec.get("rot", Quaternion())
			q = R0.inverted() @ qw @ R0
			loc = R0.inverted() @ spec.get("loc", Vector())
			basis[name] = (loc, q)
			posed[name] = P0 @ Matrix.Translation(loc) @ q.to_matrix().to_4x4()
		return basis, posed, err

	def shoulder(self, body, key):
		"""A (upper-leg head) for a body pose, ignoring the legs."""
		_, posed, _ = self.solve(body, {k: (lg.C0, 0.0) for k, lg in self.legs.items()})
		lg = self.legs[key]
		return self.p0(lg.u, posed).translation


# ---------------------------------------------------------------------------
# Clips
# ---------------------------------------------------------------------------

def sstep(x):
	x = min(max(x, 0.0), 1.0)
	return x * x * (3 - 2 * x)


def sm5(x):
	x = min(max(x, 0.0), 1.0)
	return x * x * x * (x * (x * 6 - 15) + 10)


def curve(keys, w):
	"""Cosine-eased piecewise curve through (w, value) keys."""
	for (w0, v0), (w1, v1) in zip(keys, keys[1:]):
		if w <= w1:
			t = (w - w0) / max(w1 - w0, 1e-9)
			t = 0.5 - 0.5 * math.cos(math.pi * min(max(t, 0), 1))
			return v0 + (v1 - v0) * t
	return keys[-1][1]


def gait_leg(leg, u, g):
	"""Target for one leg at local phase u (0 = touchdown)."""
	front = leg.front
	duty = g["duty"]
	travel = g["travel"]
	y_td = leg.T0.y + K * (g["reach_f"] if front else g["reach_b"])
	heel = g["heel_f"] if front else g["heel_b"]
	if u < duty:
		s = u / duty
		phi = -heel * sstep((s - 0.6) / 0.4)
		T = Vector((leg.T0.x, y_td - travel * s, 0.0))
		return leg.C_from_pivot(T, phi), phi, True
	w = (u - duty) / (1 - duty)
	C_lo = leg.C_from_pivot(Vector((leg.T0.x, y_td - travel, 0.0)), -heel)
	C_td = leg.C_from_pivot(Vector((leg.T0.x, y_td, 0.0)), 0.0)
	e = sm5(w)
	lift = K * (g["lift_f"] if front else g["lift_b"])
	peak = g.get("peak_f", 0.4) if front else g.get("peak_b", 0.45)
	bump = math.sin(math.pi * (w ** (math.log(0.5) / math.log(peak))))
	C = C_lo.lerp(C_td, e) + Vector((0, 0, lift * bump))
	flex = g["flex_f"] if front else g["flex_b"]
	phi = curve([(0, -heel), (0.32, -flex), (0.72, -flex * 0.15), (0.88, 8.0), (1.0, 0.0)], w)
	return C, phi, False


def leg_rest(leg, dy=0.0, phi=0.0):
	return leg.C_from_pivot(Vector((leg.T0.x, leg.T0.y + dy * K, 0.0)), phi), phi, True


def breathe_body(t, cycles=2):
	b = math.sin(math.tau * cycles * t)
	return b


def build_clip(rig, name, n, fn):
	"""fn(t) -> (body dict, legs dict, dz_desired). Body height is limited by
	what the planted legs can reach, smoothed, then legs solved by IK."""
	frames = []
	limits = []
	for f in range(n):
		t = f / n
		body, legs, dz = fn(t)
		dz *= K  # clip functions work in design units
		for spec in body.values():
			if "loc" in spec:
				spec["loc"] = spec["loc"] * K
		body.setdefault("Hips", {})
		lim = 9.0
		for key, (Ct, phi, planted) in legs.items():
			if not planted:
				continue
			lg = rig.legs[key]
			b0 = dict(body)
			b0["Hips"] = dict(body["Hips"], loc=Vector((0, body["Hips"].get("loc", Vector()).y, 0)))
			A = rig.shoulder(b0, key)
			Lmax = (lg.L1 + lg.L2) * 0.997
			dy = A.y - Ct.y
			if abs(dy) < Lmax:
				lim = min(lim, Ct.z + math.sqrt(Lmax ** 2 - dy * dy) - A.z)
		frames.append((body, legs, dz))
		limits.append(lim)
	dzs = np.array([min(fr[2], lim) for fr, lim in zip(frames, limits)])
	# circular smoothing, then re-apply the hard reach limit
	k = np.array([0.15, 0.7, 0.15])
	for _ in range(2):
		dzs = k[0] * np.roll(dzs, 1) + k[1] * dzs + k[2] * np.roll(dzs, -1)
	dzs = np.minimum(dzs, np.array(limits))
	out = []
	maxerr = 0.0
	for f, ((body, legs, _), dz) in enumerate(zip(frames, dzs)):
		hl = body["Hips"].get("loc", Vector())
		body["Hips"] = dict(body["Hips"], loc=Vector((0, hl.y, float(dz))))
		basis, posed, err = rig.solve(body, {k: (v[0], v[1]) for k, v in legs.items()})
		maxerr = max([maxerr] + list(err.values()))
		if "--debug" in sys.argv and max(err.values()) > 0.01:
			print("    ", name, f, {k: round(e, 3) for k, e in err.items()}, {k: v[2] for k, v in legs.items()})
		out.append(basis)
	print(f"  {name}: {n} frames, max leg IK error {maxerr * 100:.2f} cm, body dz {dzs.min():+.3f}..{dzs.max():+.3f}")
	return out


def clip_walk(rig):
	g = dict(duty=0.62, travel=WALK_SPEED * 0.62 * WALK_FRAMES / FPS, reach_f=0.25, reach_b=0.36,
		heel_f=30, heel_b=26, lift_f=0.125, lift_b=0.11, flex_f=60, flex_b=48, peak_f=0.38, peak_b=0.45)
	phase = {"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		c2 = math.cos(math.tau * 2 * t)
		s2 = math.sin(math.tau * 2 * t)
		s1 = math.sin(math.tau * t)
		body = {
			"Hips": {"rot": qx(1.2 * s2) @ qy(0.8 * s1)},
			"Chest": {"rot": qx(-0.8 * s2)},
			"Neck": {"rot": qx(-4.0 * math.sin(math.tau * 2 * t + 0.9) - 3.0) @ qz(2.0 * s1)},
			"Head": {"rot": qx(2.5 * math.sin(math.tau * 2 * t + 0.4) + 2)},
			"EarL": {"rot": qx(-4 - 3 * s2)}, "EarR": {"rot": qx(-4 + 3 * s2)},
			"Tail1": {"rot": qz(7 * math.sin(math.tau * t + 1.2)) @ qx(-6)},
			"Tail2": {"rot": qz(8 * math.sin(math.tau * t + 0.4))},
			"Tail3": {"rot": qz(9 * math.sin(math.tau * t - 0.4))},
		}
		return body, legs, -0.015 + 0.011 * c2
	return build_clip(rig, "Walk", WALK_FRAMES, fn)


def clip_run(rig):
	g = dict(duty=0.24, travel=RUN_SPEED * 0.24 * RUN_FRAMES / FPS, reach_f=0.31, reach_b=0.45,
		heel_f=40, heel_b=36, lift_f=0.37, lift_b=0.265, flex_f=120, flex_b=85, peak_f=0.34, peak_b=0.36)
	phase = {"BL": 0.0, "BR": 0.10, "FL": 0.30, "FR": 0.40}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		pitch = 7.0 * math.cos(math.tau * (t - 0.06))
		body = {
			"Hips": {"rot": qx(pitch)},
			"Spine": {"rot": qx(-2.5 * math.cos(math.tau * (t - 0.25)))},
			"Chest": {"rot": qx(2.0 * math.cos(math.tau * (t - 0.2)))},
			"Neck": {"rot": qx(-16 + 9 * math.cos(math.tau * (t - 0.22)))},
			"Head": {"rot": qx(10 - 6 * math.cos(math.tau * (t - 0.3)))},
			"EarL": {"rot": qx(-22)}, "EarR": {"rot": qx(-22)},
			"Tail1": {"rot": qx(-32 + 6 * math.cos(math.tau * (t - 0.5)))},
			"Tail2": {"rot": qx(-14 + 9 * math.cos(math.tau * (t - 0.65)))},
			"Tail3": {"rot": qx(2 + 12 * math.cos(math.tau * (t - 0.8)))},
		}
		dz = 0.044 + 0.074 * math.cos(math.tau * (t - 0.84))
		return body, legs, dz
	return build_clip(rig, "Run", RUN_FRAMES, fn)


def bump(t, c, w):
	d = (t - c + 0.5) % 1.0 - 0.5
	return math.exp(-(d / w) ** 2)


def clip_idle(rig):
	n = 72

	def fn(t):
		b = math.sin(math.tau * 2 * t)
		s1 = math.sin(math.tau * t)
		c1 = math.cos(math.tau * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		# resting hind leg: hip-shot right hind, hoof tipped on its toe
		legs["BR"] = leg_rest(rig.legs["BR"], 0.045, -18.0)
		legs["BR"] = (legs["BR"][0], legs["BR"][1], False)
		flickL = bump(t, 0.28, 0.03)
		flickR = bump(t, 0.68, 0.03)
		swish = bump(t, 0.5, 0.06)
		body = {
			"Hips": {"rot": qx(-0.8)},
			"Spine": {"rot": qx(0.5 * b)},
			"Chest": {"rot": qx(-0.6 * b)},
			"Neck": {"rot": qz(9 * s1) @ qx(-6 + 4 * c1)},
			"Head": {"rot": qz(4 * s1) @ qx(3 * math.sin(math.tau * 2 * t + 0.5))},
			"Jaw": {"rot": qx(0)},
			"EarL": {"rot": qy(-25 * flickL) @ qx(-30 * flickL - 3)},
			"EarR": {"rot": qy(25 * flickR) @ qx(-30 * flickR - 3)},
			"Tail1": {"rot": qz(6 * s1 + 20 * swish * math.sin(math.tau * (t - 0.5) * 8)) @ qx(-3)},
			"Tail2": {"rot": qz(6 * math.sin(math.tau * t - 0.6) + 14 * swish * math.sin(math.tau * (t - 0.5) * 8 - 1))},
			"Tail3": {"rot": qz(6 * math.sin(math.tau * t - 1.2) + 10 * swish * math.sin(math.tau * (t - 0.5) * 8 - 2))},
		}
		return body, legs, -0.022 + 0.0045 * b
	return build_clip(rig, "Idle", n, fn)


GRAZE_NECK = -73.0
GRAZE_HEAD = 63.0


def clip_graze(rig):
	n = 96

	def fn(t):
		s1 = math.sin(math.tau * t)
		chew = math.sin(math.tau * 7 * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		legs["FL"] = leg_rest(rig.legs["FL"], 0.22)
		legs["FR"] = leg_rest(rig.legs["FR"], -0.04)
		swish = bump(t, 0.3, 0.05)
		flick = bump(t, 0.72, 0.03)
		body = {
			"Hips": {"rot": qx(-2.0)},
			"Spine": {"rot": qx(-1.5)},
			"Chest": {"rot": qx(-5.0)},
			# neck stretched forward and down, muzzle on the grass in front of the hooves
			"Neck": {"rot": qz(8 * s1) @ qx(GRAZE_NECK + 2.5 * math.sin(math.tau * 2 * t))},
			"Head": {"rot": qz(5 * s1) @ qx(GRAZE_HEAD + 1.5 * chew - 2.0 * math.sin(math.tau * 2 * t))},
			"Jaw": {"rot": qx(-5 - 5 * chew)},
			"EarL": {"rot": qx(-12) @ qy(-20 * flick)},
			"EarR": {"rot": qx(-12) @ qy(-6 * flick)},
			"Tail1": {"rot": qz(5 * s1 + 22 * swish * math.sin(math.tau * (t - 0.3) * 10)) @ qx(-2)},
			"Tail2": {"rot": qz(5 * math.sin(math.tau * t - 0.6) + 16 * swish * math.sin(math.tau * (t - 0.3) * 10 - 1))},
			"Tail3": {"rot": qz(5 * math.sin(math.tau * t - 1.2) + 12 * swish * math.sin(math.tau * (t - 0.3) * 10 - 2))},
		}
		return body, legs, -0.035
	return build_clip(rig, "Graze", n, fn)


def bake_action(arm, name, frames):
	ad = arm.animation_data_create()
	ad.action = None
	n = len(frames)
	prev = {}
	for f in range(n + 1):  # last frame == first frame
		basis = frames[f % n]
		for pb in arm.pose.bones:
			loc, q = basis.get(pb.name, (Vector(), Quaternion()))
			q = q.copy()
			if pb.name in prev and prev[pb.name].dot(q) < 0:
				q.negate()
			prev[pb.name] = q
			pb.location = loc
			pb.rotation_quaternion = q
			pb.keyframe_insert("location", frame=f, group=pb.name)
			pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
	act = ad.action
	act.name = name
	act.use_fake_user = True
	act.frame_range = (0, n)
	act.use_frame_range = True
	return act


# ---------------------------------------------------------------------------
# Export and checks
# ---------------------------------------------------------------------------

def set_action(arm, act):
	ad = arm.animation_data_create()
	ad.action = act
	if getattr(ad, "action_slot", None) is None and len(getattr(act, "slots", [])):
		ad.action_slot = act.slots[0]


def export(path, mode, name=""):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", export_yup=True, export_apply=False,
		export_skins=True, export_animations=True, export_animation_mode=mode,
		export_force_sampling=True, export_def_bones=True, export_materials="EXPORT",
		export_image_format="AUTO", export_normals=True, export_texcoords=True,
		export_optimize_animation_size=False, export_anim_slide_to_zero=False,
		export_frame_range=False, export_nla_strips_merged_animation_name=name or "Animation",
	)


def clear():
	bpy.ops.wm.read_factory_settings(use_empty=True)


def eval_minz(arm, body, act, frames, hoof_idx=None):
	set_action(arm, act)
	out = []
	dg = bpy.context.evaluated_depsgraph_get()
	for f in frames:
		bpy.context.scene.frame_set(f)
		dg = bpy.context.evaluated_depsgraph_get()
		ev = body.evaluated_get(dg)
		me = ev.to_mesh()
		co = np.zeros(len(me.vertices) * 3)
		me.vertices.foreach_get("co", co)
		co = co.reshape(-1, 3)
		Mw = np.array(body.matrix_world)
		co = co @ Mw[:3, :3].T + Mw[:3, 3]
		ev.to_mesh_clear()
		out.append(co)
	return out


def verify(paths, speeds):
	rows = []
	ok_all = True
	for path in paths:
		clear()
		bpy.ops.import_scene.gltf(filepath=path)
		objs = list(bpy.context.scene.objects)  # (the importer's bone-shape icosphere is not in the scene)
		arm = next((o for o in objs if o.type == "ARMATURE"), None)
		meshes = [o for o in objs if o.type == "MESH" and o.parent is not None]
		tris = 0
		minz, mn, mx = 9.0, Vector((9, 9, 9)), Vector((-9, -9, -9))
		for o in meshes:
			o.data.calc_loop_triangles()
			tris += len(o.data.loop_triangles)
			for v in o.data.vertices:
				w = o.matrix_world @ v.co
				minz = min(minz, w.z)
				mn = Vector(map(min, mn, w))
				mx = Vector(map(max, mx, w))
		bones = [b.name for b in arm.data.bones] if arm else []
		missing = [b for b in REQUIRED_BONES if b not in bones]
		acts = sorted(bpy.data.actions, key=lambda a: a.name)
		an = [f"{a.name}[{int(a.frame_range[0])}-{int(a.frame_range[1])}]" for a in acts]
		base = os.path.basename(path)
		clip = None
		if "Clips" in path:
			clip = base.split("_", 1)[1][:-4]
			want = [clip]
		else:
			want = CLIPS
		have = [a.name.split("_Armature")[0].split("|")[0] for a in acts]
		miss_act = [c for c in want if c not in have]
		extra = clip is not None and len(acts) != 1
		kb = os.path.getsize(path) / 1024
		size = mx - mn
		# horse-sized next to a 5.2-stud R15 player: ears ~6.5 up, ~8 studs nose to tail
		size_ok = 6.2 <= size.z <= 6.9 and 7.6 <= size.y <= 8.5 and 1.6 <= size.x <= 2.2
		ok = (not missing and not miss_act and not extra and kb < 1536 and abs(minz) <= 0.02
			and len(meshes) == 1 and size_ok)
		ok_all &= ok
		rows.append((base, tris, len(bones), " ".join(an), minz, size, kb, ok, missing, miss_act))
		# motion checks on one variant file
		if base == f"{SPECIES}_Bay.glb":
			body = meshes[0]
			for cname in ("Walk", "Run", "Idle", "Graze"):
				act = acts[have.index(cname)]
				f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
				cos = eval_minz(arm, body, act, range(f0, f1 + 1))
				lows = [c[:, 1 if False else 2].min() for c in cos]
				first_last = np.abs(cos[0] - cos[-1]).max()
				msg = f"  {cname:6} lowest vertex per frame: min {min(lows):+.3f} max {max(lows):+.3f}  first/last frame max diff {first_last:.4f}"
				if cname in speeds:
					# hoof slide: vertices near the ground, per foot, frame to frame
					v = speeds[cname]
					slide = []
					for a, b in zip(cos[:-1], cos[1:]):
						g = (a[:, 2] < 0.01) & (b[:, 2] < 0.01)
						if g.any():
							vy = (b[g, 1] - a[g, 1]) * FPS
							slide.append(np.abs(vy - (-v)).max())
					# glTF import is Y-up -> Blender Z-up again, forward stays +Y
					msg += f"  planted-hoof speed error max {max(slide) if slide else float('nan'):.3f} studs/s (target {v})"
				if cname == "Walk" and min(lows) < -0.05:
					ok_all = False
					msg += "  BELOW GROUND"
				print(msg)
	print()
	print(f"{'file':26} {'tris':>5} {'bones':>5} {'minZ':>6} {'size (x y z)':>18} {'KB':>6}  ok  actions")
	for r in rows:
		s = r[5]
		print(f"{r[0]:26} {r[1]:5d} {r[2]:5d} {r[4]:+6.3f} {s.x:5.2f} {s.y:5.2f} {s.z:5.2f} {r[6]:7.0f}  {'OK' if r[7] else 'BAD'}  {r[3]}")
		if r[8] or r[9]:
			print("   missing bones:", r[8], "missing actions:", r[9])
	if not ok_all:
		raise SystemExit("HORSE CHECKS FAILED")
	return rows


# ---------------------------------------------------------------------------
# Preview rendering (Cycles, few samples: there is no GPU here)
# ---------------------------------------------------------------------------

def setup_render(res, samples=16):
	sc = bpy.context.scene
	sc.render.engine = "CYCLES"
	sc.cycles.device = "CPU"
	sc.cycles.samples = samples
	sc.cycles.use_denoising = True
	sc.cycles.max_bounces = 4
	sc.render.threads_mode = "FIXED"
	sc.render.threads = 2
	sc.render.resolution_x, sc.render.resolution_y = res
	sc.render.resolution_percentage = 100
	sc.view_settings.view_transform = "Standard"
	world = bpy.data.worlds.new("Sky")
	world.use_nodes = True
	nt = world.node_tree
	bg = nt.nodes["Background"]
	tc = nt.nodes.new("ShaderNodeTexCoord")
	sep = nt.nodes.new("ShaderNodeSeparateXYZ")
	rp = nt.nodes.new("ShaderNodeValToRGB")
	nt.links.new(tc.outputs["Generated"], sep.inputs[0])
	nt.links.new(sep.outputs["Z"], rp.inputs[0])
	rp.color_ramp.elements[0].position = 0.5
	rp.color_ramp.elements[0].color = (0.5, 0.72, 1.0, 1)
	rp.color_ramp.elements[1].position = 0.7
	rp.color_ramp.elements[1].color = (0.12, 0.38, 0.9, 1)
	nt.links.new(rp.outputs["Color"], bg.inputs["Color"])
	bg.inputs["Strength"].default_value = 1.6
	sc.world = world
	sun_d = bpy.data.lights.new("Sun", "SUN")
	sun_d.energy = 4.0
	sun_d.angle = math.radians(12)
	sun_d.color = (1.0, 0.96, 0.88)
	sun = bpy.data.objects.new("Sun", sun_d)
	sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
	sc.collection.objects.link(sun)
	bpy.ops.mesh.primitive_plane_add(size=400)
	g = bpy.context.active_object
	gm = bpy.data.materials.new("Ground")
	gm.use_nodes = True
	b = gm.node_tree.nodes["Principled BSDF"]
	b.inputs["Base Color"].default_value = (0.2, 0.45, 0.07, 1)
	b.inputs["Roughness"].default_value = 1.0
	g.data.materials.append(gm)


def camera(loc, target, lens):
	sc = bpy.context.scene
	cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
	cam.data.lens = lens
	sc.collection.objects.link(cam)
	cam.location = loc
	cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	return cam


def import_horse(path, loc=(0, 0, 0), yaw=0.0):
	before = set(bpy.context.scene.objects)
	bpy.ops.import_scene.gltf(filepath=path)
	new = [o for o in bpy.context.scene.objects if o not in before]
	arm = next(o for o in new if o.type == "ARMATURE")
	top = [o for o in new if o.parent is None]
	for o in top:
		o.location = Vector(loc)
		o.rotation_mode = "XYZ"
		o.rotation_euler = (0, 0, math.radians(yaw))
	acts = {a.name.split("_Armature")[0].split("|")[0]: a for a in bpy.data.actions}
	return arm, acts


def render(path):
	bpy.context.scene.render.filepath = path
	bpy.ops.render.render(write_still=True)


def load_png(path):
	im = bpy.data.images.load(path)
	w, h = im.size
	a = np.array(im.pixels[:]).reshape(h, w, 4)
	bpy.data.images.remove(im)
	return a


def capsule_player(loc, height=5.2, radius=0.85):
	"""Simple R15-sized stand-in for the scale preview (never exported)."""
	mat = bpy.data.materials.new("Player")
	mat.use_nodes = True
	mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.45, 0.9, 1)
	x, y = loc
	bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=height - 2 * radius, location=(x, y, height / 2), vertices=32)
	parts = [bpy.context.active_object]
	for z in (radius, height - radius):
		bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(x, y, z), segments=32, ring_count=16)
		parts.append(bpy.context.active_object)
	for o in parts:
		o.data.materials.append(mat)
		o.data.shade_smooth()


def still(path, var, clip, frame, yaw, cam, res=(1000, 600), samples=16, extra=None):
	clear()
	setup_render(res, samples)
	arm, acts = import_horse(os.path.join(OUT_ANIM, f"{SPECIES}_{var}.glb"), (0, 0, 0), yaw)
	set_action(arm, acts[clip])
	bpy.context.scene.frame_set(frame)
	if extra:
		extra()
	camera(*cam)
	render(path)


def previews():
	os.makedirs(OUT_PREV, exist_ok=True)
	t0 = time.time()
	name = SPECIES.lower()
	# lineup
	clear()
	setup_render((1600, 640), 16)
	names = list(VARIANTS)
	for i, v in enumerate(names):
		arm, acts = import_horse(os.path.join(OUT_ANIM, f"{SPECIES}_{v}.glb"), ((i - 1.5) * 8.6, 0, 0), -68)
		set_action(arm, acts["Idle"])
	bpy.context.scene.frame_set(0)
	camera((0, -52.0, 9.0), (0, 0, 3.2), 50)
	render(os.path.join(OUT_PREV, f"{name}_lineup.png"))
	print(f"  lineup rendered ({time.time() - t0:.0f}s)")
	# motion contact sheet: side view, 4 walk + 4 run frames
	cells = []
	for clip, frames, var in (("Walk", [0, 6, 12, 18], "Bay"), ("Run", [0, 4, 7, 11], "Chestnut")):
		for f in frames:
			p = f"/tmp/horse_cell_{clip}_{f}.png"
			still(p, var, clip, f, -90, ((0.3, -14.5, 3.4), (0.3, 0, 3.1), 40), (400, 320), 10)
			cells.append(load_png(p))
	sheet = np.ones((640, 1600, 4))
	for i, c in enumerate(cells):
		r, col = divmod(i, 4)
		# bpy pixel rows start at the bottom: walk (row 0) goes on top
		sheet[(1 - r) * 320:(2 - r) * 320, col * 400:(col + 1) * 400] = c
	im = bpy.data.images.new("sheet", 1600, 640)
	im.pixels.foreach_set(sheet.ravel().astype(np.float32))
	im.filepath_raw = os.path.join(OUT_PREV, f"{name}_motion.png")
	im.file_format = "PNG"
	im.save()
	print(f"  motion sheet rendered ({time.time() - t0:.0f}s)")
	# mid-gallop side still
	still(os.path.join(OUT_PREV, f"{name}_gallop_side.png"), "Grey", "Run", 12, -90, ((0.3, -17.0, 3.6), (0.3, 0, 3.2), 40))
	# graze: side view, muzzle on the grass in front of the front hooves
	still(os.path.join(OUT_PREV, f"{name}_graze.png"), "Black", "Graze", 30, -90, ((0.8, -16.0, 3.4), (0.8, 0, 2.6), 40))
	# head close-up (side)
	still(os.path.join(OUT_PREV, f"{name}_head.png"), "Bay", "Idle", 0, -90, ((3.7, -7.6, 5.2), (3.5, 0, 4.95), 50), (800, 600))
	# scale check next to a 5.2-stud capsule "player"
	still(os.path.join(OUT_PREV, f"{name}_scale.png"), "Chestnut", "Idle", 0, -90, ((1.6, -19.0, 3.4), (1.6, 0, 3.1), 40),
		extra=lambda: capsule_player((7.4, 0.0)))
	print(f"  previews done ({time.time() - t0:.0f}s)")


# ---------------------------------------------------------------------------

def build_scene():
	"""Mesh, textures, armature, weights and actions. Returns (body, arm, mat tex node)."""
	clear()
	prims = build_prims()
	carves = carve_prims()
	sdf0 = make_sdf(prims, carves)
	prims += mane_prims(sdf0)
	sdf1 = make_sdf(prims, carves)
	prims += eye_prims(sdf1)
	sdf = make_sdf(prims, carves)
	body = build_mesh(sdf)
	upscale_head_uvs(body)
	print("  painting textures")
	painter = Painter(body, prims, sdf)
	os.makedirs(OUT_TEX, exist_ok=True)
	tex_paths = {}
	for v, spec in VARIANTS.items():
		img = painter.paint(spec)
		pth = os.path.join(OUT_TEX, f"{SPECIES}_{v}.png")
		save_png(img, pth, f"{SPECIES}_{v}")
		tex_paths[v] = pth
	# design units -> studs
	me = body.data
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3)
	sel = (co[:, 1] > 0.12) & (co[:, 1] < 0.28) & (np.abs(co[:, 0]) < 0.05)
	print(f"  size: withers {co[sel, 2].max() * K:.2f}  ears {co[:, 2].max() * K:.2f}  "
		f"nose-tail {(co[:, 1].max() - co[:, 1].min()) * K:.2f}  width {(co[:, 0].max() - co[:, 0].min()) * K:.2f} studs")
	me.vertices.foreach_set("co", (co * K).ravel())
	me.update()
	mat, texnode = make_material(tex_paths["Bay"])
	body.data.materials.append(mat)
	arm = build_armature()
	skin(body, arm, prims)
	rig = Rig(arm)
	clips = {"Idle": clip_idle(rig), "Walk": clip_walk(rig), "Run": clip_run(rig), "Graze": clip_graze(rig)}
	acts = {k: bake_action(arm, k, fr) for k, fr in clips.items()}
	return body, arm, texnode, tex_paths, acts


def main():
	args = sys.argv[1:]
	t0 = time.time()
	if "--preview-only" not in args:
		body, arm, texnode, tex_paths, acts = build_scene()
		bpy.context.scene.render.fps = FPS
		paths = []
		for v, pth in tex_paths.items():
			texnode.image = bpy.data.images.load(pth, check_existing=True)
			texnode.image.name = f"{SPECIES}_{v}"
			set_action(arm, acts["Idle"])
			p = os.path.join(OUT_ANIM, f"{SPECIES}_{v}.glb")
			export(p, "ACTIONS")
			paths.append(p)
		texnode.image = bpy.data.images.load(tex_paths["Bay"], check_existing=True)
		for c in CLIPS:
			set_action(arm, acts[c])
			bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, int(acts[c].frame_range[1])
			p = os.path.join(OUT_CLIPS, f"{SPECIES}_{c}.glb")
			export(p, "ACTIVE_ACTIONS", c)
			paths.append(p)
		print(f"  exported {len(paths)} files ({time.time() - t0:.0f}s)")
		verify(paths, {"Walk": WALK_SPEED, "Run": RUN_SPEED})
	if "--preview" in args or "--preview-only" in args:
		previews()
	print()
	print(f"Ground speed  Walk: {WALK_SPEED:.2f} studs/s   Run: {RUN_SPEED:.2f} studs/s")
	print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
	main()
