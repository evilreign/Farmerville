"""Farmerville llama generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/llama.py                          # textures + export + checks
    /tmp/bvenv/bin/python assets/blender/llama.py --preview                # ...and preview renders
    /tmp/bvenv/bin/python assets/blender/llama.py --preview-only --only=action   # one preview (lineup|motion|action|squint|scale)

Follows assets/blender/ANIMAL_SPEC.md. Built from the same pipeline as
horse.py / donkey.py: a signed distance field of soft primitives, surface
nets (with a light blur of the field and a repair of the odd pinched cell),
smoothing, symmetric decimation to ~4,280 triangles (plus 304 for the eyelids), smart-UV unwrap with
the face upscaled. `--mesh-only` renders a quick look at the static mesh.

A llama, not a horse: a level, deep barrel buried in a thick shaggy fleece
that hangs below the belly line in locks, a long, nearly upright neck that
is woolly all the way up (the fleece much wider than the neck itself, a
shaggy bib down the front), woolly "trousers" over the shoulders, forearms,
thighs and gaskins ending in fluffy cuffs at the knee / hock, sturdy bare
lower legs with sloping pasterns and two soft toe pads with small nails, a
fluffy plume of a tail carried out and curling up, and a small neat head
with a fluffy top-knot, a round cranium, a short camelid muzzle with a split
upper lip and slit nostrils, big dark eyes and tall banana ears (up and out,
tips curving in, cupped fronts).

The fleece is real geometry: a fleece shell of soft primitives covered in a
few hundred round puffs (Poisson-disc scattered over the shell, a little
taller than wide so they hang like locks, smoothly unioned, smaller on the
legs, the upper neck, the top-knot and the tail), so the silhouette is a
soft cloud of wool. The painting adds matching light on every puff, shade in
the creases between them and small crescent curls (locks) all over the
fleece; the face, ears and lower legs are short-haired.

Size (rest pose): 4.64 studs at the back, ears 6.89 studs up, 6.15 nose to
tail, 2.29 wide over the fleece (an R15 player is about 5.2 studs tall).

Variants (colour only): White, Brown, Black, Patched (cream with big soft
brown patches and a brown face). Same mesh / rig / clips.

Rig: the spec's quadruped names plus `Jaw` and `Neck2` (Chest -> Neck ->
Neck2 -> Head) and four eyelid bones under Head (`LidL`, `LidR` upper,
`LidLowL`, `LidLowR` lower), 29 bones; the long neck bends in two places so
Graze and Startle read naturally.

Eyelids: an upper and a lower lid per eye inside the Body mesh (304
triangles in all, painted like the face with a dark lash line along the
edge), built by the eyelid helpers in rabbit.py: thin curved shells round a
pivot behind each painted eye, folded open and sunk under the fur in the
rest pose (hidden); Squint slides them out and swings them down; every lid
vertex is weighted 100 % to its lid bone. Only `Squint` keys the lid bones. Clips use the side-plane leg IK of horse.py, in
place, no root motion; every clip loops except Startle.

    Idle       72 frames (3.0 s)   breathing, chewing the cud (jaw grinds side to side),
                                   neck sway, head looking around, ear flicks
    Walk       24 frames (1.0 s)   camelid pace (same-side legs nearly together),
                                   body rocking side to side, duty 0.62
    Run        14 frames (0.58 s)  bouncy gallop, neck pumping, duty 0.26
    Graze      96 frames (4.0 s)   long neck down to the grass, nibbling reaches, chewing
    Startle    32 frames (1.33 s, one-shot)  head jerks back on the tall neck (ears
                                   pinned, nose up, body recoils onto the
                                   haunches), snaps forward in a spit (mouth
                                   flung open) with a whiplash recoil, a crouch
                                   and a stiff-legged bounce away with all four
                                   feet ~0.7 studs off the ground, squashy
                                   landing, settle
    Flee       12 frames (0.5 s)   flat-out gallop, neck stretched forward, ears flat
    Struggle   24 frames (1.0 s)   S-curve neck whip and head toss, front hop, buck
                                   with both hinds kicking out behind, jaw snap
    Exhausted  72 frames (3.0 s)   neck sagging forward in a low arch, head hanging,
                                   mouth open panting, ears flopped out, four
                                   heaving breaths, weight rocking
    Squint     48 frames (2.0 s, one-shot)  the chase standoff glare: only the lids move;
                                   frames 0..30 they ease slowly from open into a hard
                                   squint (upper lids over ~60 % of the eye, inner
                                   corners lower = angry brow, lower lids rise a
                                   little), frames 30..48 hold it still (the game
                                   freezes on the last frame)

Ground speeds (studs per second at normal playback):
    Walk    3.00 studs/s
    Run    13.00 studs/s
    Flee   18.00 studs/s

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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rabbit as lidkit  # noqa: E402  (the eyelid helpers live in the hopper kit)
from rabbit import LID_NAMES, SQUINT, SQUINT_FRAMES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIM = os.path.join(ASSETS, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIM, "Clips")
OUT_TEX = os.path.join(ASSETS, "textures")
OUT_PREV = os.path.join(ASSETS, "previews")

SPECIES = "Llama"
FPS = 24
TEX = 512
SEED = 3107
VOXEL = 0.0115  # design units
TARGET_TRIS = 3860  # the body; the eyelids add 304 (total <= 4,500)

WALK_SPEED = 3.00
WALK_FRAMES = 24
RUN_SPEED = 13.0
RUN_FRAMES = 14
FLEE_SPEED = 18.0
FLEE_FRAMES = 12
STARTLE_FRAMES = 32
STRUGGLE_FRAMES = 24

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Neck2", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3", *LID_NAMES,
]
CLIPS = ["Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted", SQUINT]
ONE_SHOTS = {"Startle", SQUINT}

# Eyelids (built by the eyelid helpers of rabbit.py, in design units here)
# level upper-lid edge with a slight angry tilt, a clear slit left; the lids hide under the fur at rest (sink)
LIDS = dict(off=0.0012, thick=0.0028, rim=0.007, cover=0.52, tilt=9.0, low_rise=0.16, low_tilt=-4.0, sink=0.0025,
	up_extra=0.06, paint_up=0.55, paint_low=0.35,
	seg_up=8, seg_low=6, seg_bunch=0.6, taper_min=0.1, r_fit=True)  # smooth crescent shells, ~300 lid triangles  # lids painted like the plain fur clear of the lash marks
LID_BONE_LEN = 0.03
EYES = None  # [Eye L, Eye R] (design units) once the mesh is built
LID_INDEX = {}

# The animal's left is -X (it faces +Y, so +X is its right).
SIDES = {"L": -1.0, "R": 1.0}

# The horse is modelled in "design units" (metres of a real horse, 1.60 at
# the withers) and scaled by K into studs, so it stands 4.7 studs at the
# withers next to a 5.2-stud R15 player.
K = 3.0


# ---------------------------------------------------------------------------
# Signed distance primitives
# ---------------------------------------------------------------------------

def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


class Prim:
	"""One soft primitive: distance function, blend radius, owning bones, label."""

	def __init__(self, fn, k, bones, label, fleece=False):
		self.fn = fn
		self.k = k
		self.bones = bones  # dict bone->weight, or callable(P)->dict of arrays
		self.label = label
		self.fleece = fleece  # part of the fleece shell (gets the shared puffy displacement)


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
# Anatomy (design units; scaled by K into studs)
# ---------------------------------------------------------------------------

# Head frame: HEAD0 sits inside the cranium, HD runs down the face to the
# muzzle, HF points out of the forehead. A llama holds its small head almost
# level on top of the upright neck, nose a little down.
HEAD_ANG = -20.0
HD = np.array([0.0, math.cos(math.radians(HEAD_ANG)), math.sin(math.radians(HEAD_ANG))])
HF = np.array([0.0, -math.sin(math.radians(HEAD_ANG)), math.cos(math.radians(HEAD_ANG))])
HR = rot_x(HEAD_ANG)
HS = 1.12
FACE_LEN = 0.30  # cranium centre to the lip, along HD (a short camelid face)

# Neck: long and nearly upright, two bones (Neck from the chest to mid-neck, Neck2 to the poll)
NECK_BASE = np.array([0.0, 0.50, 1.30])
POLL = np.array([0.0, 0.69, 1.975])
NECK_MID = NECK_BASE + (POLL - NECK_BASE) * 0.5
HEAD0 = POLL + np.array([0.0, 0.055, 0.0])


def hp(t, f=0.0, x=0.0):
	"""Point in the head frame: t along the face, f out of the forehead."""
	return HEAD0 + (HD * t + HF * f + np.array([x, 0.0, 0.0])) * HS


def hs(*r):
	return tuple(np.array(r) * HS)


MUZZLE = hp(FACE_LEN)
NECK_ANG = math.degrees(math.atan2(POLL[2] - NECK_BASE[2], POLL[1] - NECK_BASE[1]))

# Legs (side plane): front x, hind x; feet are two toe pads
FX = 0.170
BX = 0.165
FRONT_HOOF_Y = 0.525
HIND_HOOF_Y = -0.565
HOOF_H = 0.05
TOE_DX = 0.032


def body_weights(P):
	"""Barrel / chest / rump skin follows Hips -> Spine -> Chest along the body."""
	y = P[..., 1]
	wh = ramp(-y, 0.05, 0.50)
	wc = ramp(y, 0.05, 0.42)
	ws = 1.0 - wh - wc
	return {"Hips": wh, "Spine": ws, "Chest": wc}


TAIL_PTS = [(0, -0.70, 1.40), (0, -0.80, 1.44), (0, -0.88, 1.49), (0, -0.92, 1.56)]


def tail_root_weights(P):
	w = ramp(-P[..., 1], 0.70, 0.79)
	return {"Tail1": w, "Hips": 1.0 - w}


def neck_weights(P):
	ax = POLL - NECK_BASE
	s = (P - NECK_BASE) @ ax / ax.dot(ax)
	a = ramp(s, -0.02, 0.28)
	b = ramp(s, 0.40, 0.66)
	c = ramp(s, 0.92, 1.05)
	return {"Chest": 1.0 - a, "Neck": a - b, "Neck2": b - c, "Head": c}


# ---- fleece: one shared field of soft rounded puffs (jittered-cell domes,
# a little stretched vertically so they hang like locks), added on top of the
# fleece shell. Two octaves: the big puffs shape the silhouette, the small
# ones are only painted (locks / curls).

def _hash3(c, seed):
	h = (c[..., 0] * 73856093) ^ (c[..., 1] * 19349663) ^ (c[..., 2] * 83492791) ^ seed
	h = h.astype(np.uint64)
	out = []
	for m in (0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D):
		v = (h * np.uint64(m)) & np.uint64(0xFFFFFFFF)
		v ^= v >> np.uint64(15)
		v = (v * np.uint64(0x2C1B3C6D)) & np.uint64(0xFFFFFFFF)
		v ^= v >> np.uint64(12)
		out.append((v & np.uint64(0xFFFF)).astype(float) / 65535.0)
	return np.stack(out, -1)


_NB = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)], np.int64)


def worley(P, cell, seed):
	"""Nearest and second-nearest jittered feature point (in cell units), the
	offset to the nearest one (for drawing curls), and a soft union of round
	bumps around every feature point (for the puffs)."""
	q = P / np.asarray(cell, float)
	i0 = np.floor(q).astype(np.int64)
	f = q - i0
	d1 = np.full(P.shape[:-1], 9.0)
	d2 = np.full(P.shape[:-1], 9.0)
	off = np.zeros(P.shape)
	acc = np.zeros(P.shape[:-1])
	for nb in _NB:
		c = i0 + nb
		j = 0.28 + 0.44 * _hash3(c, seed)
		v = nb + j - f
		d = np.sqrt((v * v).sum(-1))
		closer = d < d1
		d2 = np.where(closer, d1, np.minimum(d2, d))
		off = np.where(closer[..., None], v, off)
		d1 = np.where(closer, d, d1)
		b = np.clip(1.0 - (d / 0.9) ** 2, 0.0, 1.0) ** 2
		acc += b ** 3
	return d1, d2, off, acc ** (1.0 / 3.0)


CURL_CELL = (0.055, 0.055, 0.065)
FLEECE_T = 0.030  # fleece shell thickness over its primitives (the puffs sit on top)
PUFF_SQ = np.array([1.0, 1.0, 1.0 / 1.18])  # puffs a little taller than wide: they hang like locks
PUFF_K = 0.010  # how softly neighbouring puffs melt together


def smoothstep_np(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def puff_radius(P):
	"""Puff size: big on the body and neck, smaller on the legs, the tail and the top-knot."""
	x, y, z = P[..., 0], P[..., 1], P[..., 2]
	r = 0.056 + 0.036 * ramp(z, 0.62, 1.0)
	r = r * (1.0 - 0.40 * ramp(z, 1.80, 1.98))  # upper neck and top-knot
	r = r * (1.0 - 0.40 * ramp(-y, 0.72, 0.80) * ramp(z, 1.30, 1.40))  # tail
	r = r * (1.0 - 0.22 * ramp(y, 0.40, 0.55) * ramp(z, 1.42, 1.60))  # the neck: finer, so it reads long
	return r


class Puffs:
	"""The fleece: hundreds of soft round puffs scattered evenly over the
	fleece shell (Poisson-disc), half sunk into it, smoothly unioned."""

	def __init__(self, shell, rng):
		lo = np.array([0.0, -1.05, 0.5])
		hi = np.array([0.42, 1.0, 2.25])
		pts = []
		for _ in range(6):
			Q = lo + (hi - lo) * rng.random((400000, 3))
			w = shell(Q)
			pts.append(Q[np.abs(w) < 0.025])
		Q = np.concatenate(pts)
		for _ in range(3):  # project onto the shell
			w, g = self._wg(shell, Q)
			Q = Q - (w / np.maximum((g * g).sum(1), 1e-6))[:, None] * g
		w, g = self._wg(shell, Q)
		n = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
		ok = np.abs(w) < 0.004
		# no puffs on the inner faces of the legs, where left and right would bridge
		inner = (Q[:, 2] < 0.92) & (n[:, 0] < -0.35)
		ok &= ~inner
		Q, n = Q[ok], n[ok]
		r = puff_radius(Q) * (0.8 + 0.45 * rng.random(len(Q)))
		order = rng.permutation(len(Q))
		cell = 0.1
		grid = {}
		keep = []
		for i in order:
			p = Q[i]
			key = tuple((p // cell).astype(int))
			clash = False
			for dx in (-1, 0, 1):
				for dy in (-1, 0, 1):
					for dz in (-1, 0, 1):
						for j in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
							if np.linalg.norm((Q[j] - p) * PUFF_SQ) < 1.3 * max(r[i], r[j]):
								clash = True
								break
						if clash:
							break
					if clash:
						break
			if not clash:
				grid.setdefault(key, []).append(i)
				keep.append(i)
		keep = np.array(keep)
		Q, n, r = Q[keep], n[keep], r[keep]
		C = Q - n * (0.18 * r)[:, None]
		# mirror to the left side; puffs on the centre line stay single
		mid = C[:, 0] < 0.3 * r
		C[mid, 0] = 0.0
		M = C[~mid] * np.array([-1.0, 1.0, 1.0])
		self.c = np.concatenate([C, M])
		self.r = np.concatenate([r, r[~mid]])
		print(f"  fleece: {len(self.c)} puffs")

	@staticmethod
	def _wg(f, Q, h=0.002):
		w = f(Q)
		g = np.stack([(f(Q + e) - f(Q - e)) / (2 * h) for e in np.eye(3) * h], -1)
		return w, g

	def nearest(self, P, chunk=3000):
		"""Distance field of the soft union of puffs, plus the normalised distance
		to the nearest puff centre (0 at the centre, about 1 on its surface)."""
		D = np.empty(len(P))
		T = np.empty(len(P))
		for a in range(0, len(P), chunk):
			Pc = P[a:a + chunk]
			lo, hi = Pc.min(0) - 0.12, Pc.max(0) + 0.12
			sel = np.all((self.c > lo) & (self.c < hi), axis=1)
			if not sel.any():
				D[a:a + chunk] = 1.0
				T[a:a + chunk] = 9.0
				continue
			c, r = self.c[sel], self.r[sel]
			dist = np.linalg.norm((Pc[:, None, :] - c[None]) * PUFF_SQ, axis=-1)
			d = dist - r[None]
			m = d.min(1)
			D[a:a + chunk] = m - PUFF_K * np.log(np.exp(-(d - m[:, None]) / PUFF_K).sum(1))
			T[a:a + chunk] = (dist / r[None]).min(1)
		return D, T


PUFFS = None


def wool(fn, extra=0.0):
	"""A fleece primitive: the shell primitive grown by the fleece thickness
	(the shared puffs are added on top in make_sdf)."""
	def f(P):
		return fn(P) - FLEECE_T - extra
	return f


def hell(c, r, R=None):
	"""An ellipsoid of the head, scaled with the head."""
	return ellipsoid(c, np.array(r) * HS, R)


def build_prims():
	P = []
	add = lambda fn, k, bones, label: P.append(Prim(fn, k, bones, label))
	fl_ = lambda fn, k, bones, label="wool": P.append(Prim(wool(fn), k, bones, label, fleece=True))
	rnd = random.Random(SEED)
	# ---- body: a level, deep, compact barrel buried in a thick fleece that
	# hangs below the belly line in shaggy locks
	fl_(ellipsoid((0, -0.06, 1.16), (0.25, 0.56, 0.27)), 0.0, body_weights)  # barrel
	fl_(ellipsoid((0, 0.30, 1.165), (0.25, 0.27, 0.27)), 0.10, body_weights)  # forehand
	fl_(ellipsoid((0, 0.47, 1.17), (0.19, 0.15, 0.24)), 0.09, body_weights)  # breast
	fl_(ellipsoid((0, -0.44, 1.19), (0.26, 0.30, 0.255)), 0.10, body_weights)  # croup
	fl_(ellipsoid((0, -0.62, 1.17), (0.21, 0.14, 0.22)), 0.08, body_weights)  # rump
	fl_(ellipsoid((0, -0.04, 0.98), (0.21, 0.40, 0.14)), 0.10, body_weights)  # belly
	for s in (-1, 1):
		# skirt of hanging locks along the lower flank
		for i, y in enumerate(np.linspace(-0.40, 0.24, 6)):
			j = rnd.uniform(-0.02, 0.02)
			fl_(ellipsoid((s * (0.19 + rnd.uniform(-0.02, 0.02)), y + j, 0.93 + rnd.uniform(-0.02, 0.015)),
				(0.07, 0.075, 0.105), rot_x(rnd.uniform(-8, 8))), 0.05, body_weights)
		for y in (-0.22, 0.06):
			fl_(ellipsoid((s * 0.07, y + rnd.uniform(-0.02, 0.02), 0.90), (0.06, 0.08, 0.09)), 0.05, body_weights)
	for side, s in SIDES.items():
		fl = f"LegF{side}_"
		bl = f"LegB{side}_"
		# woolly "trousers": shoulder / forearm and thigh / gaskin, down to the knee / hock
		fl_(ellipsoid((s * 0.175, 0.42, 1.05), (0.09, 0.14, 0.22), rot_x(10)), 0.07, {"Chest": 0.6, fl + "Upper": 0.4})
		fl_(cone((s * FX, 0.44, 0.92), (s * FX, 0.455, 0.60), 0.080, 0.068), 0.04, {fl + "Upper": 1.0})
		fl_(ellipsoid((s * FX, 0.452, 0.60), (0.076, 0.080, 0.07)), 0.04, {fl + "Upper": 0.85, fl + "Lower": 0.15})  # cuff
		fl_(ellipsoid((s * 0.175, -0.52, 1.06), (0.10, 0.18, 0.26), rot_x(8)), 0.07, {"Hips": 0.5, bl + "Upper": 0.5})
		fl_(cone((s * BX, -0.53, 0.90), (s * BX, -0.60, 0.60), 0.088, 0.070), 0.04, {bl + "Upper": 1.0})
		fl_(ellipsoid((s * BX, -0.605, 0.60), (0.078, 0.086, 0.07)), 0.04, {bl + "Upper": 0.85, bl + "Lower": 0.15})  # cuff
	# ---- neck: long, nearly upright, a thick woolly column (fleece well
	# wider than the neck itself), a shaggy bib down the front
	nb, nm, pl = NECK_BASE, NECK_MID, POLL
	fl_(ellipsoid(nb + np.array([0, 0.0, 0.06]), (0.17, 0.17, 0.23), rot_x(NECK_ANG - 90)), 0.09, neck_weights)
	fl_(cone(nb + np.array([0, 0.0, 0.05]), nm, 0.15, 0.122), 0.08, neck_weights)
	fl_(cone(nm, pl + np.array([0, -0.01, -0.10]), 0.122, 0.10), 0.07, neck_weights)
	ax = (POLL - NECK_BASE) / np.linalg.norm(POLL - NECK_BASE)
	fw = np.array([0.0, ax[2], -ax[1]])  # forward, across the neck
	for i, s_ in enumerate(np.linspace(0.12, 0.62, 4)):
		c = NECK_BASE + (POLL - NECK_BASE) * s_ + fw * (0.10 - 0.02 * s_)
		fl_(ellipsoid(c, (0.08, 0.06, 0.09), rot_x(NECK_ANG - 90)), 0.06, neck_weights)
	# ---- head: small and neat, round cranium, short camelid muzzle with a
	# split upper lip, a fluffy top-knot between the ears
	add(hell(hp(0.03, 0.01), (0.092, 0.10, 0.095), HR), 0.05, {"Head": 1.0}, "head")  # cranium
	fl_(hell(hp(-0.01, 0.082), (0.068, 0.062, 0.052), HR), 0.04, {"Head": 1.0}, "topknot")
	fl_(hell(hp(0.04, 0.075), (0.052, 0.045, 0.038), HR), 0.03, {"Head": 1.0}, "topknot")  # fringe over the brow
	for s in (-1, 1):
		add(hell(hp(0.075, -0.045, s * 0.045), (0.05, 0.075, 0.068), HR), 0.05, {"Head": 0.8, "Jaw": 0.2}, "head")  # cheek
	add(hell(hp(0.150, -0.005), (0.07, 0.095, 0.075), HR), 0.06, {"Head": 1.0}, "head")  # face
	add(hell(hp(0.228, -0.030), (0.075, 0.072, 0.074), HR), 0.05, {"Head": 1.0}, "muzzle")  # muzzle
	for s in (-1, 1):
		add(hell(hp(0.272, -0.046, s * 0.027), (0.035, 0.034, 0.038), HR), 0.018, {"Head": 1.0}, "muzzle")  # split upper lip
	add(hell(hp(0.236, -0.078), (0.042, 0.055, 0.03), HR), 0.025, {"Jaw": 1.0}, "muzzle")  # lower lip / chin
	add(hell(hp(0.12, -0.07), (0.045, 0.11, 0.035), HR), 0.05, {"Head": 0.5, "Jaw": 0.5}, "head")  # jaw line
	for s in (-1, 1):
		ear = "EarL" if s < 0 else "EarR"
		pts = ear_path(s)
		rads = (0.03, 0.037, 0.033, 0.019)
		for i in range(3):
			add(cone(pts[i], pts[i + 1], rads[i] * HS, rads[i + 1] * HS), 0.02, {ear: 1.0}, "ear")
	# ---- legs: sturdy and bare below the knee / hock, a sloping pastern and
	# two soft toe pads with small nails on each foot
	for side, s in SIDES.items():
		fl = f"LegF{side}_"
		bl = f"LegB{side}_"
		x = s * FX
		add(cone((x, 0.44, 1.0), (x, 0.455, 0.52), 0.075, 0.057), 0.05, {fl + "Upper": 1.0}, "leg")
		add(ellipsoid((x, 0.457, 0.49), (0.058, 0.065, 0.066)), 0.03, {fl + "Upper": 0.5, fl + "Lower": 0.5}, "leg")  # knee
		add(cone((x, 0.455, 0.45), (x, 0.455, 0.15), 0.047, 0.042), 0.03, {fl + "Lower": 1.0}, "leg")  # cannon
		add(ellipsoid((x, 0.458, 0.13), (0.051, 0.058, 0.052)), 0.025, {fl + "Lower": 0.5, fl + "Hoof": 0.5}, "leg")  # fetlock
		add(cone((x, 0.465, 0.115), (x, FRONT_HOOF_Y - 0.01, 0.048), 0.045, 0.052), 0.02, {fl + "Hoof": 1.0}, "leg")  # pastern
		for d in (-1, 1):
			add(hoof(x + d * TOE_DX, FRONT_HOOF_Y, HOOF_H, 0.040, 0.034, 0.013), 0.015, {fl + "Hoof": 1.0}, "foot")
			add(ellipsoid((x + d * TOE_DX * 1.05, FRONT_HOOF_Y + 0.040, 0.02), (0.021, 0.025, 0.02)), 0.01, {fl + "Hoof": 1.0}, "nail")
		x = s * BX
		add(cone((x, -0.52, 0.95), (x, -0.61, 0.51), 0.09, 0.058), 0.06, {bl + "Upper": 1.0}, "leg")  # gaskin
		add(ellipsoid((x, -0.612, 0.48), (0.057, 0.07, 0.066)), 0.03, {bl + "Upper": 0.5, bl + "Lower": 0.5}, "leg")  # hock
		add(ellipsoid((x, -0.662, 0.50), (0.036, 0.042, 0.047)), 0.025, {bl + "Upper": 0.5, bl + "Lower": 0.5}, "leg")  # point of hock
		add(cone((x, -0.61, 0.45), (x, -0.60, 0.15), 0.048, 0.042), 0.03, {bl + "Lower": 1.0}, "leg")  # cannon
		add(ellipsoid((x, -0.60, 0.13), (0.051, 0.058, 0.052)), 0.025, {bl + "Lower": 0.5, bl + "Hoof": 0.5}, "leg")  # fetlock
		add(cone((x, -0.595, 0.115), (x, HIND_HOOF_Y - 0.01, 0.048), 0.045, 0.052), 0.02, {bl + "Hoof": 1.0}, "leg")  # pastern
		for d in (-1, 1):
			add(hoof(x + d * TOE_DX, HIND_HOOF_Y, HOOF_H, 0.040, 0.034, 0.013), 0.015, {bl + "Hoof": 1.0}, "foot")
			add(ellipsoid((x + d * TOE_DX * 1.05, HIND_HOOF_Y + 0.040, 0.02), (0.021, 0.025, 0.02)), 0.01, {bl + "Hoof": 1.0}, "nail")
	# ---- tail: a fluffy plume carried out from the rump and curling up
	t = TAIL_PTS
	fl_(cone(t[0], t[1], 0.03, 0.04), 0.04, tail_root_weights)
	fl_(cone(t[1], t[2], 0.04, 0.035), 0.03, {"Tail2": 1.0})
	fl_(cone(t[2], t[3], 0.035, 0.012), 0.03, {"Tail3": 1.0})
	return P


def ear_path(s):
	"""Banana ears: up and out from the poll, curving back in at the tips."""
	b = hp(-0.035, 0.07, s * 0.056)
	return [b, b + np.array([s * 0.042, 0.004, 0.085]), b + np.array([s * 0.050, 0.014, 0.170]),
		b + np.array([s * 0.012, 0.036, 0.225])]


def ear_points(s):
	pts = ear_path(s)
	return pts[0], pts[-1]


def NOSTRIL_AT(s):
	return hp(0.272, 0.012, s * 0.034)


def carve_prims():
	"""Smooth subtractions: slit nostrils and the cupped fronts of the ears."""
	out = []
	for s in (-1, 1):
		out.append(Prim(hell(NOSTRIL_AT(s), (0.010, 0.016, 0.020), HR), 0.012, {}, "carve"))
		pts = ear_path(s)
		c = pts[1] * 0.6 + pts[2] * 0.4 + np.array([-s * 0.004, 0.030, 0.0])
		out.append(Prim(hell(c, (0.017, 0.012, 0.05)), 0.012, {}, "carve"))
	return out


def mane_prims(sdf_body):
	return []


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


def shell_sdf(prims):
	fl = [pr for pr in prims if pr.fleece]

	def f(P):
		w = None
		for pr in fl:
			v = pr.fn(P)
			w = v if w is None else smin(w, v, pr.k)
		return w
	return f


def make_sdf(prims, carves=()):
	"""Skin primitives and the fleece shell are unioned separately; the shell
	gets the shared puffs (only evaluated near its surface), then both are
	blended together and the carves cut in."""
	def sdf(P):
		d = None
		w = None
		for pr in prims:
			v = pr.fn(P)
			if pr.fleece:
				w = v if w is None else smin(w, v, pr.k)
			else:
				d = v if d is None else smin(d, v, pr.k)
		if w is not None and PUFFS is not None:
			shp = w.shape
			w = w.reshape(-1).copy()
			Pf = P.reshape(-1, 3)
			near = np.abs(w) < 0.13
			if near.any():
				dp, _ = PUFFS.nearest(Pf[near])
				w[near] = smin(w[near], dp, 0.015)
			w = w.reshape(shp)
			d = w if d is None else smin(d, w, 0.03)
		for pr in carves:
			d = -smin(-d, pr.fn(P), pr.k)
		return d
	return sdf


EYE_T, EYE_F = 0.072, 0.025


def eye_centers(sdf):
	return [surface_point(sdf, hp(EYE_T, EYE_F), (s * 1.0, 0.25, 0.05), far=0.3) for s in (-1, 1)]


def eye_prims(sdf):
	out = []
	for s, p in zip((-1, 1), eye_centers(sdf)):
		out.append(Prim(hell(p - np.array([s * 0.013, 0, 0]), (0.023, 0.03, 0.027), HR), 0.022, {"Head": 1.0}, "eye"))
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


def repair_pinches(bm):
	"""The odd pinched cell where two fleece puffs nearly touch (or a fold left
	by decimation): cut the faces round it out and fill the small hole again."""
	for it in range(6):
		nmv = [v for v in bm.verts if not v.is_manifold or v.is_boundary]
		if not nmv:
			break
		ring = set()
		for v in nmv:
			for f in v.link_faces:
				ring.add(f)
				if it > 1:
					ring.update(f2 for v2 in f.verts for f2 in v2.link_faces)
		bmesh.ops.delete(bm, geom=list(ring), context="FACES")
		loose = [v for v in bm.verts if not v.link_faces]
		bmesh.ops.delete(bm, geom=loose, context="VERTS")
		bmesh.ops.holes_fill(bm, edges=bm.edges[:], sides=0)
		bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
		bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def build_mesh(sdf, before_uv=None):
	t0 = time.time()
	lo = np.array([-0.47, -1.20, -VOXEL * 1.5])
	hi = np.array([0.47, 1.40, 2.48])
	n = np.ceil((hi - lo) / VOXEL).astype(int) + 1
	# keep the grid symmetric about x = 0
	lo[0] = -VOXEL * (n[0] - 1) / 2
	xs = [lo[i] + VOXEL * np.arange(n[i]) for i in range(3)]
	F = np.empty(tuple(n))
	X, Y = np.meshgrid(xs[0], xs[1], indexing="ij")
	for kz, z in enumerate(xs[2]):  # slice by slice: low memory
		Pz = np.stack([X, Y, np.full_like(X, z)], axis=-1)
		F[:, :, kz] = sdf(Pz)
	# a light blur of the sampled field closes voxel-thin creases between
	# fleece puffs (they would make pinched, non-manifold cells)
	for _ in range(2):
		for ax in range(3):
			Fm = np.roll(F, 1, ax)
			Fp = np.roll(F, -1, ax)
			F = 0.25 * Fm + 0.5 * F + 0.25 * Fp
	F[0], F[-1] = 1.0, 1.0
	F[:, 0], F[:, -1] = 1.0, 1.0
	F[:, :, 0], F[:, :, -1] = np.maximum(F[:, :, 0], 1e-3), 1.0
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
	print(f"  raw mesh: non-manifold edges {len(nm)}, verts {len(nmv)}")
	repair_pinches(bm)
	left = sum(1 for e in bm.edges if not e.is_manifold)
	print(f"  after the pinch repair: non-manifold edges {left}")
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
	me.validate(verbose=False)
	bm = bmesh.new()
	bm.from_mesh(me)
	repair_pinches(bm)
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
	repair_pinches(bm)
	bm.to_mesh(me)
	bm.free()
	bm = bmesh.new()
	bm.from_mesh(me)
	nonman = sum(1 for e in bm.edges if not e.is_manifold)
	if "--debug" in sys.argv:
		print("   non-manifold at", [tuple(round(c, 2) for c in e.verts[0].co) for e in bm.edges if not e.is_manifold][:20])
	bm.free()
	me.shade_smooth()
	print(f"  decimated: {len(me.polygons)} tris, {len(me.vertices)} verts, non-manifold edges {nonman}")
	if before_uv:
		before_uv(ob)
	# UVs
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(80), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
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
		f.select = float((np.array(c) - HEAD0) @ HD) > -0.08 and c.z > 1.90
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
	"White": dict(
		top=(242, 234, 216), mid=(220, 210, 192), belly=(198, 188, 172), face=(238, 230, 214),
		muzzle=(196, 184, 172), nose=(84, 72, 70), inner_ear=(170, 150, 146),
		foot=(92, 84, 82), nail=(60, 54, 54), eye=(26, 20, 20)),
	"Brown": dict(
		top=(176, 124, 82), mid=(150, 102, 66), belly=(128, 86, 58), face=(160, 112, 76),
		muzzle=(118, 82, 60), nose=(52, 38, 34), inner_ear=(96, 66, 50),
		foot=(70, 58, 52), nail=(44, 36, 34), eye=(22, 16, 14)),
	"Black": dict(
		top=(88, 80, 82), mid=(68, 62, 66), belly=(58, 54, 58), face=(72, 66, 70),
		muzzle=(60, 56, 60), nose=(36, 32, 34), inner_ear=(54, 48, 52),
		foot=(62, 58, 58), nail=(38, 34, 36), eye=(20, 16, 18),
		lid_lift=0.6),  # lighter lids so the squint reads on the dark face and the dark eye
	"Patched": dict(
		top=(246, 240, 228), mid=(226, 218, 204), belly=(204, 196, 184), face=(150, 104, 70),
		muzzle=(118, 84, 62), nose=(52, 40, 36), inner_ear=(110, 76, 56),
		foot=(80, 70, 66), nail=(50, 42, 40), eye=(22, 16, 14),
		patch=(160, 110, 72), patch_lit=(186, 134, 92)),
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
	def __init__(self, ob, prims, sdf, lid_attr=None, body_bvh=None):
		self.P, self.N, self.M = rasterize(ob.data, TEX)
		self.lid_r = None
		if lid_attr is not None:
			# lid texels are painted like the skin they fold over
			self.lid_r = lidkit.rasterize_attr(ob.data, TEX, lid_attr)
			self.P, self.N = lidkit.lid_skin_points(self.P, self.N, self.lid_r, EYES, body_bvh)
		p = self.P[self.M]
		n = self.N[self.M]
		self.p, self.n = p, n
		D = np.stack([pr.fn(p) for pr in prims])
		labels = np.array([pr.label for pr in prims])
		self.label = labels[np.argmin(D, axis=0)]
		# soft hair mask so the mane / tail edge is a brushed blend, not a pixel step
		# soft occlusion from the field
		ao1 = np.clip(sdf(p + n * 0.035) / 0.035, 0, 1)
		ao2 = np.clip(sdf(p + n * 0.10) / 0.10, 0, 1)
		self.ao = 0.55 * ao1 + 0.45 * ao2
		self.eyes = eye_centers(sdf)
		self.nostrils = [NOSTRIL_AT(s) for s in (-1, 1)]

	def paint(self, v):
		p, n, lab = self.p, self.n, self.label
		x, y, z = p[:, 0], p[:, 1], p[:, 2]
		up = n[:, 2]
		woolly = np.isin(lab, ["wool", "topknot"])
		# --- coat: light top, darker flanks and belly
		lit = smoothstep(-0.55, 0.85, up)
		col = mix(C(v["mid"]), C(v["top"]), lit)
		col = mix(col, C(v["belly"]), smoothstep(-0.2, -0.8, up) * 0.7)
		# patched: big soft patches on the body, neck and legs
		if "patch" in v:
			# a few big round patches (barrel, rump, shoulder) plus the face colour on the head
			spot = 0.0
			for (cx, cy, cz, r) in ((0.25, 0.05, 1.32, 0.24), (-0.25, -0.18, 1.36, 0.22), (0.18, -0.52, 1.18, 0.17),
					(-0.2, 0.38, 1.18, 0.16), (0.0, 0.62, 1.62, 0.14), (-0.12, -0.62, 1.40, 0.15)):
				d = np.sqrt((x - cx) ** 2 * 0.6 + (y - cy) ** 2 + (z - cz) ** 2 * 1.2)
				wob = 0.025 * np.sin(y * 19 + z * 13) + 0.02 * np.sin(z * 23 - x * 11)
				spot = np.maximum(spot, smoothstep(r + 0.03, r - 0.03, d + wob))
			col = mix(col, mix(C(v["patch"]), C(v["patch_lit"]), lit), spot)
		# wool: every puff is painted lit on top and shaded in its creases, and
		# the fleece is covered in small crescent curls (locks) with a soft
		# highlight on one side and a shadow on the other
		pf = smoothstep(1.25, 0.72, PUFFS.nearest(p)[1])
		cd1, cd2, coff, _ = worley(p, CURL_CELL, 23)
		cn = coff / np.maximum(cd1, 1e-6)[:, None]
		# each curl opens to a different side
		cdir = np.stack([np.sin(cd2 * 17.0), 0.6 * np.cos(cd2 * 13.0), np.cos(cd2 * 17.0)], -1)
		arc = smoothstep(-0.55, 0.35, -(cn * cdir).sum(1))
		ring = np.exp(-((cd1 - 0.40) / 0.11) ** 2) * arc
		inner_sh = np.exp(-((cd1 - 0.22) / 0.10) ** 2) * (1 - arc) * 0.6
		gap = smoothstep(0.02, 0.10, cd2 - cd1)
		wf = (0.80 + 0.24 * pf) * (1.0 + 0.16 * ring * gap - 0.13 * inner_sh - 0.10 * (1 - gap))
		# hanging lock tips (low on the flanks / cuffs) a touch deeper
		wf = wf * (1.0 - 0.06 * smoothstep(-0.2, -0.75, up))
		col = col * np.where(woolly, wf, 1.0)[:, None]
		# --- head (short hair): its own face colour, blended in up the neck
		q = (p - HEAD0) / HS
		th = (q @ HD) / FACE_LEN
		fh = q @ HF
		head = np.isin(lab, ["head", "muzzle", "eye", "ear"])
		hf = np.clip(head + ((lab == "wool") & (z > 1.92)) * smoothstep(1.92, 2.02, z), 0, 1)
		face = mix(C(v["face"]) * 0.94, C(v["face"]) * 1.05, lit)
		col = mix(col, face, hf)
		mz = smoothstep(0.62, 0.86, th) * head
		col = mix(col, C(v["muzzle"]), mz * 0.8)
		for nq in self.nostrils:
			d = (p - nq) * np.array([1.6, 1.0, 0.6]) / HS
			col = mix(col, C(v["nose"]), smoothstep(0.022, 0.010, np.linalg.norm(d, axis=1)) * 0.9)
		# the split lip and the mouth line
		lip = smoothstep(0.007, 0.0, np.abs(x)) * smoothstep(0.88, 0.96, th) * (fh < -0.01) * head
		mouth = smoothstep(0.008, 0.0, np.abs(fh + 0.052 - (th - 0.9) * 0.03)) * smoothstep(0.70, 0.78, th) * head
		col = mix(col, C(v["nose"]), np.clip(lip + mouth, 0, 1) * 0.75)
		# ears: darker inside the cup
		ear = lab == "ear"
		inner = ear * smoothstep(0.2, 0.7, n[:, 1])
		col = mix(col, C(v["inner_ear"]), inner * 0.8)
		# feet: soft dark toe pads and nails
		foot = lab == "foot"
		col = mix(col, C(v["foot"]) * (0.9 + 0.15 * lit[:, None]), foot * smoothstep(HOOF_H + 0.01, HOOF_H - 0.01, z))
		col = mix(col, C(v["nail"]), (lab == "nail"))
		# --- eyes: big, dark and glossy with long lids, a soft socket, highlight
		for i, eq in enumerate(self.eyes):
			s = -1 if i == 0 else 1
			d = (p - eq) / HS
			a = d @ HD
			b = d @ HF
			side = (x * s) > 0.04
			e = np.sqrt((a / 0.030) ** 2 + (b / 0.025) ** 2 + (d[:, 0] / 0.04) ** 2)
			col = mix(col, col * 0.72, smoothstep(1.5, 1.12, e) * side)
			em = smoothstep(1.06, 0.9, e) * side
			# The white of the eye: the dark iris is narrower front to back than the eye, so off-white
			# corners show at the front and back of the Squint slit (the staredown always shows some
			# white); greyer up under the brow and toward the corners, the dark rim kept round the eye.
			ir = np.sqrt((a / 0.0175) ** 2 + (b / 0.026) ** 2 + (d[:, 0] / 0.04) ** 2)
			scl = mix(C((240, 236, 228)), C((204, 198, 190)), smoothstep(-0.004, 0.018, b))
			scl = mix(scl, C((196, 190, 182)), smoothstep(0.8, 1.0, e))
			eyec = mix(scl, np.tile(C(v["eye"]), (len(e), 1)), smoothstep(1.06, 0.94, ir))
			eyec = mix(eyec, C(v["eye"]), smoothstep(0.93, 1.04, e))
			col = mix(col, eyec, em)
			lash = smoothstep(0.006, 0.0, np.abs(b - 0.024 + 0.25 * (a / 0.03) ** 2 * 0.01)) * smoothstep(1.35, 1.0, np.abs(a) / 0.03) * side
			col = mix(col, C(v["eye"]), lash * 0.8)
			hi = np.sqrt(((a + 0.008) / 0.008) ** 2 + ((b - 0.008) / 0.0075) ** 2 + (d[:, 0] / 0.04) ** 2)
			col = mix(col, C((250, 248, 240)), smoothstep(1.0, 0.55, hi) * side * 0.9)
		# soft occlusion / creases
		shade = 0.74 + 0.26 * self.ao
		col = col * shade[:, None]
		img = np.zeros((TEX, TEX, 3))
		img[self.M] = np.clip(col, 0, 1)
		if self.lid_r is not None:
			img = lidkit.lid_overlay(img, self.lid_r, lift=v.get("lid_lift", 0.0))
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
	B = {
		"Root": ((0, 0, 0), (0, 0.3, 0), None),
		"Hips": ((0, -0.12, 1.30), (0, -0.56, 1.34), "Root"),
		"Spine": ((0, -0.12, 1.32), (0, 0.24, 1.34), "Hips"),
		"Chest": ((0, 0.24, 1.34), tuple(NECK_BASE), "Spine"),
		"Neck": (tuple(NECK_BASE), tuple(NECK_MID), "Chest"),
		"Neck2": (tuple(NECK_MID), tuple(POLL), "Neck"),
		"Head": (tuple(POLL), tuple(MUZZLE), "Neck2"),
		"Jaw": (tuple(hp(0.05, -0.05)), tuple(hp(0.265, -0.08)), "Head"),
		"Tail1": (TAIL_PTS[0], TAIL_PTS[1], "Hips"),
		"Tail2": (TAIL_PTS[1], TAIL_PTS[2], "Tail1"),
		"Tail3": (TAIL_PTS[2], TAIL_PTS[3], "Tail2"),
	}
	for side, s in SIDES.items():
		eb, et = ear_points(s)
		B["Ear" + side] = (tuple(eb), tuple(et), "Head")
		x = s * FX
		B[f"LegF{side}_Upper"] = ((x, 0.44, 1.12), (x, 0.457, 0.49), "Chest")
		B[f"LegF{side}_Lower"] = ((x, 0.457, 0.49), (x, 0.458, 0.13), f"LegF{side}_Upper")
		B[f"LegF{side}_Hoof"] = ((x, 0.458, 0.13), (x, FRONT_HOOF_Y + 0.04, 0.0), f"LegF{side}_Lower")
		x = s * BX
		B[f"LegB{side}_Upper"] = ((x, -0.52, 1.18), (x, -0.612, 0.48), "Hips")
		B[f"LegB{side}_Lower"] = ((x, -0.612, 0.48), (x, -0.60, 0.13), f"LegB{side}_Upper")
		B[f"LegB{side}_Hoof"] = ((x, -0.60, 0.13), (x, HIND_HOOF_Y + 0.04, 0.0), f"LegB{side}_Lower")
	if EYES:
		B.update(lidkit.lid_bone_table(EYES, LID_BONE_LEN))
	return B


# toe pivot used for heel-off (front edge of the toe pads), design units
TOE_FRONT = FRONT_HOOF_Y + 0.051
TOE_BACK = HIND_HOOF_Y + 0.051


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
	if LID_INDEX:
		lidkit.assign_lid_weights(ob, LID_INDEX)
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


def build_clip(rig, name, n, fn, loop=True):
	"""fn(t) -> (body dict, legs dict, dz_desired). Body height is limited by
	what the planted legs can reach, smoothed, then legs solved by IK.

	A leg entry is either (C target, hoof angle, planted) in studs, or
	("rel", f) for a leg in the air: f(A) -> (C target, hoof angle) is called
	with the leg's upper-bone head A (shoulder / hip, studs) in the final body
	pose, so a hoof can follow the body. dz may be ("reach", frac, dz_max): as
	high as the planted legs reach at frac of their full length.
	Looping clips sample t = f / n for n frames (the baker repeats frame 0);
	one-shots (loop=False) sample n + 1 frames, t = 0 .. 1 inclusive."""
	frames = []
	limits = []
	count = n if loop else n + 1
	for f in range(count):
		t = f / n
		body, legs, dz = fn(t)
		frac = 0.997
		if isinstance(dz, tuple):
			frac, dz = dz[1], dz[2]
		dz *= K  # clip functions work in design units
		for spec in body.values():
			if "loc" in spec:
				spec["loc"] = spec["loc"] * K
		body.setdefault("Hips", {})
		lim = 9.0
		for key, lv in legs.items():
			if lv[0] == "rel" or not lv[2]:
				continue
			Ct = lv[0]
			lg = rig.legs[key]
			b0 = dict(body)
			hl = body["Hips"].get("loc", Vector())
			b0["Hips"] = dict(body["Hips"], loc=Vector((hl.x, hl.y, 0)))
			A = rig.shoulder(b0, key)
			Lmax = (lg.L1 + lg.L2) * frac
			dy = A.y - Ct.y
			if abs(dy) < Lmax:
				lim = min(lim, Ct.z + math.sqrt(Lmax ** 2 - dy * dy) - A.z)
		frames.append((body, legs, dz))
		limits.append(lim)
	limits = np.array(limits)
	dzs = np.minimum(np.array([fr[2] for fr in frames]), limits)
	# smoothing (circular for loops), then re-apply the hard reach limit
	k = np.array([0.15, 0.7, 0.15])
	for _ in range(2):
		if loop:
			dzs = k[0] * np.roll(dzs, 1) + k[1] * dzs + k[2] * np.roll(dzs, -1)
		else:
			pad = np.concatenate([dzs[:1], dzs, dzs[-1:]])
			dzs = k[0] * pad[:-2] + k[1] * pad[1:-1] + k[2] * pad[2:]
	if not loop:  # a one-shot starts and ends exactly on its keyed pose
		dzs[0], dzs[-1] = frames[0][2], frames[-1][2]
	dzs = np.minimum(dzs, limits)
	out = []
	muz = []
	maxerr = 0.0
	for f, ((body, legs, _), dz) in enumerate(zip(frames, dzs)):
		hl = body["Hips"].get("loc", Vector())
		body["Hips"] = dict(body["Hips"], loc=Vector((hl.x, hl.y, float(dz))))
		targets = {}
		for key, lv in legs.items():
			if lv[0] == "rel":
				targets[key] = lv[1](rig.shoulder(body, key))
			else:
				targets[key] = (lv[0], lv[1])
		basis, posed, err = rig.solve(body, targets)
		maxerr = max([maxerr] + [e for k2, e in err.items() if legs[k2][0] != "rel" and legs[k2][2]])
		if "--debug" in sys.argv and max(err.values()) > 0.01:
			print("    ", name, f, {k2: round(e, 3) for k2, e in err.items()})
		out.append(basis)
		mz = (posed["Head"] @ Vector((0, rig.length["Head"], 0, 1))).to_3d()
		muz.append((mz.z, mz.y))
	muz = np.array(muz)
	print(f"  {name}: {count} frames, max planted-leg IK error {maxerr * 100:.2f} cm, body dz {dzs.min():+.3f}..{dzs.max():+.3f},"
		f" muzzle z {muz[:, 0].min():.2f}..{muz[:, 0].max():.2f} y {muz[:, 1].min():.2f}..{muz[:, 1].max():.2f}")
	return out


def clip_walk(rig):
	"""Camelid pace: the two legs of one side swing nearly together, so the
	body rocks from side to side; the long neck bobs gently, head steady."""
	g = dict(duty=0.62, travel=WALK_SPEED * 0.62 * WALK_FRAMES / FPS, reach_f=0.24, reach_b=0.30,
		heel_f=26, heel_b=24, lift_f=0.11, lift_b=0.10, flex_f=55, flex_b=46, peak_f=0.38, peak_b=0.45)
	phase = {"BL": 0.0, "FL": 0.08, "BR": 0.5, "FR": 0.58}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		c2 = math.cos(math.tau * 2 * t)
		s2 = math.sin(math.tau * 2 * t)
		s1 = math.sin(math.tau * (t - 0.08))
		body = {
			"Hips": {"rot": qy(3.2 * s1) @ qx(0.8 * s2), "loc": Vector((0.012 * s1, 0, 0))},
			"Chest": {"rot": qy(-1.0 * s1)},
			"Neck": {"rot": qx(-3.0 * math.sin(math.tau * 2 * t + 0.9) - 2.0) @ qy(-2.0 * s1)},
			"Neck2": {"rot": qx(1.5 * math.sin(math.tau * 2 * t + 0.3)) @ qz(2.0 * s1)},
			"Head": {"rot": qx(1.5 * math.sin(math.tau * 2 * t - 0.4) + 1.5) @ qz(-2.0 * s1)},
			"EarL": {"rot": qx(-4 - 3 * s2)}, "EarR": {"rot": qx(-4 + 3 * s2)},
			"Tail1": {"rot": qz(6 * s1) @ qx(-4)},
			"Tail2": {"rot": qz(6 * math.sin(math.tau * t - 0.6))},
			"Tail3": {"rot": qz(6 * math.sin(math.tau * t - 1.2))},
		}
		return body, legs, -0.012 + 0.010 * c2
	return build_clip(rig, "Walk", WALK_FRAMES, fn)


def clip_run(rig):
	"""Bouncy gallop: neck carried forward and pumping with the stride."""
	g = dict(duty=0.26, travel=RUN_SPEED * 0.26 * RUN_FRAMES / FPS, reach_f=0.30, reach_b=0.40,
		heel_f=36, heel_b=34, lift_f=0.30, lift_b=0.24, flex_f=110, flex_b=80, peak_f=0.34, peak_b=0.36)
	phase = {"BL": 0.0, "BR": 0.10, "FL": 0.32, "FR": 0.42}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		c = lambda d: math.cos(math.tau * (t - d))
		body = {
			"Hips": {"rot": qx(6.0 * c(0.06))},
			"Spine": {"rot": qx(-2.5 * c(0.25))},
			"Chest": {"rot": qx(2.0 * c(0.2))},
			"Neck": {"rot": qx(-12 + 6 * c(0.22))},
			"Neck2": {"rot": qx(-4 + 4 * c(0.30))},
			"Head": {"rot": qx(12 - 7 * c(0.36))},
			"EarL": {"rot": qx(-20)}, "EarR": {"rot": qx(-20)},
			"Tail1": {"rot": qx(-28 + 6 * c(0.5))},
			"Tail2": {"rot": qx(-8 + 8 * c(0.65))},
			"Tail3": {"rot": qx(4 + 10 * c(0.8))},
		}
		return body, legs, 0.035 + 0.06 * c(0.84)
	return build_clip(rig, "Run", RUN_FRAMES, fn)


def bump(t, c, w):
	d = (t - c + 0.5) % 1.0 - 0.5
	return math.exp(-(d / w) ** 2)


def clip_idle(rig):
	"""Standing tall: breathing, chewing the cud (jaw grinding side to side),
	the long neck swaying as the head looks around, ear flicks, tail twitch."""
	n = 72

	def fn(t):
		b = math.sin(math.tau * 2 * t)
		s1 = math.sin(math.tau * t)
		c1 = math.cos(math.tau * t)
		chew = math.sin(math.tau * 9 * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		flickL = bump(t, 0.28, 0.03)
		flickR = bump(t, 0.68, 0.03)
		look = math.sin(math.tau * t) * 0.6 + 0.4 * math.sin(math.tau * 2 * t + 1.0)
		body = {
			"Hips": {"rot": qx(-0.6)},
			"Spine": {"rot": qx(0.5 * b)},
			"Chest": {"rot": qx(-0.6 * b)},
			"Neck": {"rot": qz(4 * s1) @ qx(-2 + 3 * c1)},
			"Neck2": {"rot": qz(5 * look) @ qx(2 - 2 * c1)},
			"Head": {"rot": qz(12 * look) @ qx(2 * math.sin(math.tau * 2 * t + 0.5))},
			"Jaw": {"rot": qz(4 * chew) @ qx(-3 - 2 * abs(chew))},
			"EarL": {"rot": qy(-25 * flickL) @ qx(-28 * flickL - 3)},
			"EarR": {"rot": qy(25 * flickR) @ qx(-28 * flickR - 3)},
			"Tail1": {"rot": qz(5 * s1 + 14 * bump(t, 0.5, 0.05) * math.sin(math.tau * (t - 0.5) * 8)) @ qx(-2)},
			"Tail2": {"rot": qz(5 * math.sin(math.tau * t - 0.6))},
			"Tail3": {"rot": qz(5 * math.sin(math.tau * t - 1.2))},
		}
		return body, legs, -0.012 + 0.004 * b
	return build_clip(rig, "Idle", n, fn)


GRAZE_NECK = -112.0
GRAZE_NECK2 = -10.0
GRAZE_HEAD = 62.0


def clip_graze(rig):
	"""The long neck swings forward and down to the grass, lips nibbling,
	jaw grinding; ears and tail stay busy. Front feet spread a little."""
	n = 96

	def fn(t):
		s1 = math.sin(math.tau * t)
		chew = math.sin(math.tau * 8 * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		legs["FL"] = leg_rest(rig.legs["FL"], 0.20)
		legs["FR"] = leg_rest(rig.legs["FR"], -0.03)
		flick = bump(t, 0.72, 0.03)
		nib = bump(t, 0.25, 0.06) + bump(t, 0.62, 0.06)  # two little reaches for a tuft
		body = {
			"Hips": {"rot": qx(-2.0)},
			"Spine": {"rot": qx(-1.5)},
			"Chest": {"rot": qx(-9.0)},
			"Neck": {"rot": qz(5 * s1) @ qx(GRAZE_NECK + 2.0 * math.sin(math.tau * 2 * t) - 3 * nib)},
			"Neck2": {"rot": qz(5 * s1) @ qx(GRAZE_NECK2 + 2.0 * math.sin(math.tau * 2 * t + 0.6))},
			"Head": {"rot": qz(6 * s1) @ qx(GRAZE_HEAD + 1.5 * chew - 2.0 * math.sin(math.tau * 2 * t) + 4 * nib)},
			"Jaw": {"rot": qz(3 * chew) @ qx(-4 - 4 * abs(chew))},
			"EarL": {"rot": qx(-10) @ qy(-20 * flick)},
			"EarR": {"rot": qx(-10) @ qy(-6 * flick)},
			"Tail1": {"rot": qz(5 * s1) @ qx(-2)},
			"Tail2": {"rot": qz(5 * math.sin(math.tau * t - 0.6))},
			"Tail3": {"rot": qz(5 * math.sin(math.tau * t - 1.2))},
		}
		return body, legs, -0.05
	return build_clip(rig, "Graze", n, fn)


def clip_flee(rig):
	"""Flat-out gallop: long reach and suspension, neck stretched forward
	like a lance, ears pinned flat, tail up."""
	g = dict(duty=0.23, travel=FLEE_SPEED * 0.23 * FLEE_FRAMES / FPS, reach_f=0.36, reach_b=0.46,
		heel_f=44, heel_b=40, lift_f=0.32, lift_b=0.28, flex_f=124, flex_b=92, peak_f=0.30, peak_b=0.34)
	phase = {"BL": 0.0, "BR": 0.09, "FL": 0.34, "FR": 0.43}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		c = lambda d: math.cos(math.tau * (t - d))
		body = {
			"Hips": {"rot": qx(8.0 * c(0.04)) @ qz(1.5 * math.sin(math.tau * t))},
			"Spine": {"rot": qx(-5.0 * c(0.25))},
			"Chest": {"rot": qx(3.5 * c(0.2))},
			"Neck": {"rot": qx(-30 + 7 * c(0.2))},
			"Neck2": {"rot": qx(-14 + 6 * c(0.3))},
			"Head": {"rot": qx(26 - 8 * c(0.36))},
			"Jaw": {"rot": qx(-3 - 3 * c(0.3))},
			"EarL": {"rot": qy(-12) @ qx(62)}, "EarR": {"rot": qy(12) @ qx(62)},
			"Tail1": {"rot": qx(-45 + 6 * c(0.5))},
			"Tail2": {"rot": qx(-10 + 10 * c(0.62))},
			"Tail3": {"rot": qx(-4 + 12 * c(0.78))},
		}
		return body, legs, 0.018 + 0.075 * c(0.86)
	return build_clip(rig, "Flee", FLEE_FRAMES, fn)


def air_leg(rig, key, off_fn, rest, air):
	"""A leg that lifts off its rest spot into a body-relative pose and back:
	off_fn(A) -> (C target, hoof angle) in the air, blended by air (0..1)."""
	if air <= 1e-4:
		return rest
	Cr, pr = rest[0], rest[1]

	def f(A):
		Ca, pa = off_fn(A)
		return Cr.lerp(Ca, air), pr + (pa - pr) * air
	return ("rel", f)


def V(y, z):
	return Vector((0.0, y * K, z * K))


def clip_startle(rig):
	"""One-shot llama spook: the head jerks back on the tall neck (ears
	pinned, nose up, body recoiling onto the haunches), then snaps forward
	in a spit (mouth flung open, neck thrust out) with a whiplash recoil,
	a quick crouch and a stiff-legged bounce away, all four feet off the
	ground, a squashy landing and a settle back to the stand."""
	n = STARTLE_FRAMES

	def fn(w):
		jerk = curve([(0, 0), (0.04, 0.7), (0.10, 1.15), (0.17, 1.0), (0.24, -0.25), (0.30, 0.3), (0.40, 0.1), (0.58, 0.0), (1, 0)], w)
		spit = bump(w, 0.235, 0.035)
		hop = curve([(0, 0), (0.44, 0), (0.50, 0.4), (0.58, 1.0), (0.68, 0.9), (0.74, 0.3), (0.78, 0), (1, 0)], w)
		dz = curve([(0, 0), (0.08, -0.04), (0.16, -0.03), (0.30, 0.0), (0.42, -0.07), (0.48, -0.05), (0.58, 0.20), (0.64, 0.24),
			(0.72, 0.14), (0.78, -0.06), (0.84, -0.035), (0.92, 0.005), (1, 0)], w)
		hy = curve([(0, 0), (0.12, -0.08), (0.22, 0.03), (0.40, -0.02), (0.60, -0.10), (0.78, -0.12), (1, 0)], w)
		pitch = curve([(0, 0), (0.12, 8), (0.24, -3), (0.42, -3), (0.52, 7), (0.64, 2), (0.74, -5), (0.82, 1.5), (0.92, -0.5), (1, 0)], w)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		for key, lag in (("FL", 0.0), ("FR", 0.008), ("BL", 0.02), ("BR", 0.028)):
			lg = rig.legs[key]
			air = sstep((w - 0.47 - lag) / 0.05) * (1 - sstep((w - 0.72 - lag * 0.5) / 0.05))
			front = key[0] == "F"

			def off(A, front=front, h=hop):
				# stiff, slightly tucked legs under the body while in the air
				dy = (0.06 if front else -0.06) + (0.05 if front else -0.03) * h
				return A + V(dy, -(1.02 if front else 1.06) + 0.10 * h), (-25 if front else -15) * h
			legs[key] = air_leg(rig, key, off, legs[key], air)
		body = {
			"Hips": {"rot": qx(pitch) @ qz(3 * math.sin(math.tau * w * 1.5) * hop), "loc": Vector((0, hy, 0))},
			"Spine": {"rot": qx(-3 * hop)},
			"Chest": {"rot": qx(-3 * jerk + 2 * spit)},
			# jerk: neck thrown back, head tipped nose-up; spit: neck thrust forward, head snapping out
			"Neck": {"rot": qx(18 * jerk - 18 * spit - 6 * hop)},
			"Neck2": {"rot": qx(30 * jerk - 32 * spit + 4 * hop)},
			"Head": {"rot": qx(-18 * jerk + 44 * spit + 4 * hop)},
			"Jaw": {"rot": qx(-26 * spit - 6 * bump(w, 0.14, 0.05))},
			"EarL": {"rot": qy(-10 * jerk) @ qx(65 * max(jerk, 0) + 55 * spit + 30 * hop)},
			"EarR": {"rot": qy(10 * jerk) @ qx(65 * max(jerk, 0) + 55 * spit + 30 * hop)},
			"Tail1": {"rot": qx(-40 * max(jerk, 0) - 35 * hop)},
			"Tail2": {"rot": qx(-10 * hop) @ qz(14 * math.sin(math.tau * w * 3) * hop)},
			"Tail3": {"rot": qz(16 * math.sin(math.tau * w * 3 - 1.0) * hop)},
		}
		return body, legs, dz
	return build_clip(rig, "Startle", n, fn, loop=False)


def clip_struggle(rig):
	"""Looping fight while held: the long neck whips side to side in an S,
	head tossing; the llama hops up at the front, then bucks and kicks both
	hind feet out behind, ears pinned, with a spit-snap of the jaw."""
	n = STRUGGLE_FRAMES

	def fn(w):
		pitch = curve([(0, 6), (0.12, 12), (0.30, -18), (0.42, -22), (0.58, -4), (0.74, 10), (0.88, 12), (1, 6)], w)
		hy = curve([(0, -0.03), (0.30, 0.07), (0.45, 0.07), (0.62, 0.0), (0.80, -0.05), (1, -0.03)], w)
		dz = curve([(0, -0.06), (0.12, -0.08), (0.30, 0.15), (0.42, 0.18), (0.58, -0.02), (0.66, -0.08), (0.84, -0.05), (1, -0.06)], w)
		kick = curve([(0, 0), (0.24, 0), (0.40, 1), (0.48, 0.85), (0.58, 0), (1, 0)], w)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		for key, d in (("BL", 0.0), ("BR", 0.03)):
			air = sstep((w - 0.20 - d) / 0.08) * (1 - sstep((w - 0.52 - d) / 0.08))
			k = curve([(0, 0), (0.24 + d, 0), (0.40 + d, 1), (0.48 + d, 0.85), (0.58, 0), (1, 0)], w)

			def off(A, k=k):
				return A + V(-0.22 - 0.62 * k, -0.95 + 0.38 * k), -20 - 50 * k
			legs[key] = air_leg(rig, key, off, legs[key], air)
		for key, d in (("FL", 0.0), ("FR", 0.05)):
			air = sstep((w - 0.66 - d) / 0.07) * (1 - sstep((w - 0.88 - d * 0.5) / 0.08))
			p = math.sin(math.tau * (w - 0.70 - d) / 0.2)

			def off(A, p=p):
				return A + V(0.24 + 0.10 * p, -0.80 + 0.06 * p), -70 + 30 * p
			legs[key] = air_leg(rig, key, off, legs[key], air)
		twist = math.sin(math.tau * (w + 0.05))
		whip = math.sin(math.tau * 2 * w)
		body = {
			"Hips": {"rot": qx(pitch) @ qz(9 * twist) @ qy(4 * math.sin(math.tau * (w - 0.1))), "loc": Vector((0, hy, 0))},
			"Spine": {"rot": qx(-5 * kick) @ qz(-5 * twist)},
			"Chest": {"rot": qz(-4 * twist) @ qy(-4 * math.sin(math.tau * (w - 0.1)))},
			# S-curve whip of the long neck
			"Neck": {"rot": qz(18 * whip) @ qx(curve([(0, -6), (0.38, -24), (0.52, -20), (0.76, 6), (1, -6)], w))},
			"Neck2": {"rot": qz(-26 * math.sin(math.tau * 2 * w - 0.9)) @ qx(curve([(0, 4), (0.38, -6), (0.76, 14), (1, 4)], w))},
			"Head": {"rot": qz(18 * math.sin(math.tau * 2 * w - 1.8)) @ qx(curve([(0, 4), (0.40, 18), (0.76, -10), (1, 4)], w))},
			"Jaw": {"rot": qx(-22 * bump(w, 0.80, 0.05) - 6 * bump(w, 0.42, 0.06))},
			"EarL": {"rot": qy(-14) @ qx(62)}, "EarR": {"rot": qy(14) @ qx(62)},
			"Tail1": {"rot": qx(-40 * kick - 12) @ qz(22 * math.sin(math.tau * 2 * w))},
			"Tail2": {"rot": qx(-12 * kick) @ qz(22 * math.sin(math.tau * 2 * w - 0.9))},
			"Tail3": {"rot": qz(26 * math.sin(math.tau * 2 * w - 1.8))},
		}
		return body, legs, dz
	return build_clip(rig, "Struggle", n, fn)


def clip_exhausted(rig):
	"""Spent: the long neck sagging forward and low, head hanging, mouth
	open and panting, ears flopped out sideways, four heaving breaths, the
	weight rocking from side to side, one hind foot resting."""
	n = 72

	def fn(t):
		br = math.sin(math.tau * 4 * t)
		inh = max(br, 0.0)
		sway = math.sin(math.tau * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		legs["FL"] = leg_rest(rig.legs["FL"], 0.06)
		legs["FR"] = leg_rest(rig.legs["FR"], -0.02)
		lr = leg_rest(rig.legs["BL"], 0.05, -18.0)
		legs["BL"] = (lr[0], lr[1], False)
		body = {
			"Hips": {"rot": qx(0.8 + 1.0 * br) @ qy(3.0 * sway), "loc": Vector((0.03 * sway, -0.02, 0))},
			"Spine": {"rot": qx(-3.0 * br)},
			"Chest": {"rot": qx(0.5 + 3.0 * br) @ qy(-1.5 * sway)},
			"Neck": {"rot": qz(4 * math.sin(math.tau * t + 0.6)) @ qx(-34 + 3 * math.sin(math.tau * 4 * t - 0.7))},
			"Neck2": {"rot": qz(3 * sway) @ qx(-16 + 3 * math.sin(math.tau * 4 * t - 1.0))},
			"Head": {"rot": qz(3 * sway) @ qx(10 + 3 * math.sin(math.tau * 4 * t - 1.3))},
			"Jaw": {"rot": qx(-8 - 8 * inh)},
			"EarL": {"rot": qy(-40) @ qx(25)}, "EarR": {"rot": qy(40) @ qx(25)},
			"Tail1": {"rot": qx(8) @ qz(3 * sway)},
			"Tail2": {"rot": qz(3 * math.sin(math.tau * t - 0.6))},
			"Tail3": {"rot": qz(4 * math.sin(math.tau * t - 1.2))},
		}
		return body, legs, -0.012 - 0.012 * br
	return build_clip(rig, "Exhausted", n, fn)


def bake_action(arm, name, frames, loop=True):
	ad = arm.animation_data_create()
	ad.action = None
	n = len(frames) if loop else len(frames) - 1
	prev = {}
	lids = set(LID_NAMES)
	# unkeyed bones are sampled from their current pose on export: keep them at rest
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	for f in range(n + 1):  # loops: last frame == first frame
		basis = frames[f % len(frames)]
		for pb in arm.pose.bones:
			# Squint keys only the lids; every other clip leaves the lids alone (open)
			if (pb.name in lids) != (name == SQUINT):
				continue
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
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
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


def studs_eyes():
	"""The eyes scaled from design units into studs (for the checks on the exported files)."""
	import copy
	out = []
	for E in EYES:
		E2 = copy.copy(E)
		E2.O = E.O * K
		E2.samples = E.samples * K
		E2.R, E2.far = E.R * K, E.far * K
		out.append(E2)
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
		# a llama next to a 5.2-stud R15 player: ~4.6 at the back, ears ~6.9 up
		size_ok = 6.6 <= size.z <= 7.2 and 5.6 <= size.y <= 7.6 and 1.3 <= size.x <= 2.4
		ok = (not missing and not miss_act and not extra and kb < 1536 and abs(minz) <= 0.02
			and len(meshes) == 1 and size_ok)
		ok_all &= ok
		rows.append((base, tris, len(bones), " ".join(an), minz, size, kb, ok, missing, miss_act))
		# motion checks on one variant file
		if base == f"{SPECIES}_White.glb":
			body = meshes[0]
			if EYES:
				errs = []
				lidkit.lid_checks(arm, body, studs_eyes(), {c: acts[have.index(c)] for c in CLIPS}, errs,
					lambda a: list(range(int(a.frame_range[0]), int(a.frame_range[1]) + 1)), set_action, lidkit.eval_verts,
					hidden=0.5 * LIDS["sink"] * K)
				for e in errs:
					print("  LID CHECK FAILED:", e)
				ok_all &= not errs
			for cname in CLIPS:
				act = acts[have.index(cname)]
				f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
				cos = eval_minz(arm, body, act, range(f0, f1 + 1))
				lows = [c[:, 1 if False else 2].min() for c in cos]
				first_last = np.abs(cos[0] - cos[-1]).max()
				msg = f"  {cname:9} lowest vertex per frame: min {min(lows):+.3f} max {max(lows):+.3f}  first/last frame max diff {first_last:.4f}"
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
				# walk: never below -0.05; other clips only small hoof rolls / tail tips
				if min(lows) < (-0.05 if cname == "Walk" else -0.08):
					ok_all = False
					msg += "  BELOW GROUND"
				if cname not in ONE_SHOTS and first_last > 1e-3:
					ok_all = False
					msg += "  NOT LOOPING"
				print(msg)
	print()
	print(f"{'file':26} {'tris':>5} {'bones':>5} {'minZ':>6} {'size (x y z)':>18} {'KB':>6}  ok  actions")
	for r in rows:
		s = r[5]
		print(f"{r[0]:26} {r[1]:5d} {r[2]:5d} {r[4]:+6.3f} {s.x:5.2f} {s.y:5.2f} {s.z:5.2f} {r[6]:7.0f}  {'OK' if r[7] else 'BAD'}  {r[3]}")
		if r[8] or r[9]:
			print("   missing bones:", r[8], "missing actions:", r[9])
	if not ok_all:
		raise SystemExit("LLAMA CHECKS FAILED")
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
	sc.render.threads = 1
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


def import_animal(path, loc=(0, 0, 0), yaw=0.0):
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
	arm, acts = import_animal(os.path.join(OUT_ANIM, f"{SPECIES}_{var}.glb"), (0, 0, 0), yaw)
	set_action(arm, acts[clip])
	bpy.context.scene.frame_set(frame)
	if extra:
		extra()
	camera(*cam)
	render(path)


def contact_sheet(path, rows, cell=(240, 180), cam=None):
	"""rows: list of [(clip, frame, variant), ...]; side view cells, first row on top."""
	cw, ch = cell
	nc = max(len(r) for r in rows)
	sheet = np.ones((ch * len(rows), cw * nc, 4))
	for r, row in enumerate(rows):
		for c, (clip, f, var) in enumerate(row):
			p = f"/tmp/llama_cell_{clip}_{f}.png"
			still(p, var, clip, f, -90, cam[clip] if isinstance(cam, dict) else cam, cell, 10)
			y0 = (len(rows) - 1 - r) * ch  # bpy pixel rows start at the bottom
			sheet[y0:y0 + ch, c * cw:(c + 1) * cw] = load_png(p)
	im = bpy.data.images.new("sheet", cw * nc, ch * len(rows))
	im.pixels.foreach_set(sheet.ravel().astype(np.float32))
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()


def squint_sheet(path, variants=("White", "Black"), cell=(450, 250)):
	"""Head close-up, 3/4 front: rest pose next to Squint's last frame, a light and a dark variant."""
	cw, ch = cell
	sheet = np.ones((ch * len(variants), cw * 2, 4))
	for r, var in enumerate(variants):
		for c, f in enumerate((0, SQUINT_FRAMES)):
			clear()
			setup_render(cell, 14)
			arm, acts = import_animal(os.path.join(OUT_ANIM, f"{SPECIES}_{var}.glb"))
			set_action(arm, acts[SQUINT])
			bpy.context.scene.frame_set(f)
			eL = np.array(arm.data.bones["LidL"].head_local[:])
			eR = np.array(arm.data.bones["LidR"].head_local[:])
			mid = (eL + eR) / 2
			target = mid + (eR - mid) * 0.55 + np.array([0.0, 0.1, 0.0])
			d = np.array([0.75, 1.0, 0.25])
			d /= np.linalg.norm(d)
			camera(tuple(target + d * 3.2), tuple(target), 50)
			p = f"/tmp/llama_squint_{var}_{f}.png"
			render(p)
			y0 = (len(variants) - 1 - r) * ch
			sheet[y0:y0 + ch, c * cw:(c + 1) * cw] = load_png(p)
	sheet[:, cw - 1:cw + 1] = 1
	sheet[ch - 1:ch + 1, :] = 1
	im = bpy.data.images.new("sheet", cw * 2, ch * len(variants))
	im.pixels.foreach_set(sheet.ravel().astype(np.float32))
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()


def previews(only=None):
	os.makedirs(OUT_PREV, exist_ok=True)
	t0 = time.time()
	name = SPECIES.lower()
	side = ((0.3, -14.5, 3.6), (0.3, 0, 3.3), 40)
	cell = (240, 180)
	if only in (None, "lineup"):
		clear()
		setup_render((960, 384), 14)
		names = list(VARIANTS)
		for i, v in enumerate(names):
			arm, acts = import_animal(os.path.join(OUT_ANIM, f"{SPECIES}_{v}.glb"), ((i - 1.5) * 6.6, 0, 0), -62)
			set_action(arm, acts["Idle"])
		bpy.context.scene.frame_set(0)
		camera((0, -42.0, 8.0), (0, 0, 3.3), 50)
		render(os.path.join(OUT_PREV, f"{name}_lineup.png"))
		print(f"  lineup rendered ({time.time() - t0:.0f}s)")
	if only in (None, "motion"):
		contact_sheet(os.path.join(OUT_PREV, f"{name}_motion.png"), [
			[("Walk", f, "White") for f in (0, 6, 12, 18)],
			[("Run", f, "Brown") for f in (0, 4, 7, 11)],
			[("Graze", f, "Black") for f in (0, 30, 60, 80)]], cell=cell, cam=side)
		print(f"  motion sheet rendered ({time.time() - t0:.0f}s)")
	if only in (None, "action"):
		tall = ((0.0, -15.5, 3.9), (0.0, 0, 3.6), 40)
		contact_sheet(os.path.join(OUT_PREV, f"{name}_action.png"), [
			[("Startle", f, "White") for f in (3, 7, 12, 19, 22)],
			[("Flee", f, "Brown") for f in (0, 3, 6, 9, 11)],
			[("Struggle", f, "Patched") for f in (0, 6, 10, 15, 19)],
			[("Exhausted", f, "Black") for f in (0, 5, 9, 14, 40)]], cell=cell, cam={"Startle": tall, "Flee": side, "Struggle": tall, "Exhausted": side})
		print(f"  action sheet rendered ({time.time() - t0:.0f}s)")
	if only in (None, "squint"):
		squint_sheet(os.path.join(OUT_PREV, f"{name}_squint.png"))
		print(f"  squint sheet rendered ({time.time() - t0:.0f}s)")
	if only in (None, "scale"):
		still(os.path.join(OUT_PREV, f"{name}_scale.png"), "Brown", "Idle", 0, -90, ((1.6, -18.5, 3.5), (1.6, 0, 3.3), 40), (720, 420), 12,
			extra=lambda: capsule_player((6.6, 0.0)))
		print(f"  previews done ({time.time() - t0:.0f}s)")


# ---------------------------------------------------------------------------

def llama_eye_mask(eq, s):
	"""The painted dark eye (design units), as in Painter.paint."""
	def m(P):
		d = (P - eq) / HS
		a = d @ HD
		b = d @ HF
		e = np.sqrt((a / 0.030) ** 2 + (b / 0.025) ** 2 + (d[:, 0] / 0.04) ** 2)
		return smoothstep(1.06, 0.9, e) * ((P[:, 0] * s) > 0.04)
	return m


class LlamaEyes:
	"""What the eyelid helpers need to find the eyes (design units)."""
	EYE_R_GUESS = 0.06
	PIVOT_SCALE = 2.0

	def __init__(self, sdf):
		self.eq = eye_centers(sdf)

	def unwarp(self, Q):
		return np.asarray(Q, float)

	def eye_mask(self, parts, s, P):
		return llama_eye_mask(self.eq[0 if s == "L" else 1], SIDES[s])(P)


def build_scene():
	"""Mesh, textures, armature, weights and actions. Returns (body, arm, mat tex node)."""
	global PUFFS, EYES, LID_INDEX
	EYES, LID_INDEX = None, {}
	clear()
	prims = build_prims()
	PUFFS = Puffs(shell_sdf(prims), np.random.default_rng(SEED))
	carves = carve_prims()
	sdf0 = make_sdf(prims, carves)
	prims += mane_prims(sdf0)
	sdf1 = make_sdf(prims, carves)
	prims += eye_prims(sdf1)
	sdf = make_sdf(prims, carves)
	held = {}

	def lids(ob):
		global EYES, LID_INDEX
		EYES = lidkit.make_eyes(LlamaEyes(sdf), ob, None)
		held["bvh"] = lidkit.mesh_bvh(ob.data)
		LID_INDEX, held["attr"] = lidkit.add_lids(ob, EYES, dict(lidkit.LID_CFG, **LIDS))
		for E in EYES:
			print(f"  eye {E.side}: pivot {np.round(E.O * K, 3)} studs, radius {E.R * K:.3f}, eye {math.degrees(E.h):.0f} deg high, "
				f"{math.degrees(E.ph_hi - E.ph_lo):.0f} deg wide; squint: upper {math.degrees(E.up_alpha):.0f} deg, lower {math.degrees(E.low_alpha):.0f} deg")
	body = build_mesh(sdf, lids)
	upscale_head_uvs(body)
	print("  painting textures")
	painter = Painter(body, prims, sdf, held["attr"], held["bvh"])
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
	mat, texnode = make_material(tex_paths["White"])
	body.data.materials.append(mat)
	arm = build_armature()
	skin(body, arm, prims)
	rig = Rig(arm)
	clips = {"Idle": clip_idle(rig), "Walk": clip_walk(rig), "Run": clip_run(rig), "Graze": clip_graze(rig),
		"Startle": clip_startle(rig), "Flee": clip_flee(rig), "Struggle": clip_struggle(rig), "Exhausted": clip_exhausted(rig),
		SQUINT: [lidkit.squint_basis(EYES, rig.rest, f, unit=K) for f in range(SQUINT_FRAMES + 1)]}
	acts = {k: bake_action(arm, k, fr, loop=k not in ONE_SHOTS) for k, fr in clips.items()}
	return body, arm, texnode, tex_paths, acts


def mesh_preview():
	"""Quick look at the static mesh and the White / Patched paint (no rig): side and 3/4 views."""
	global PUFFS
	clear()
	prims = build_prims()
	PUFFS = Puffs(shell_sdf(prims), np.random.default_rng(SEED))
	carves = carve_prims()
	prims += eye_prims(make_sdf(prims, carves))
	sdf = make_sdf(prims, carves)
	body = build_mesh(sdf)
	upscale_head_uvs(body)
	painter = Painter(body, prims, sdf)
	var = next((a[6:] for a in sys.argv if a.startswith("--var=")), "Brown")
	pth = f"/tmp/llama_quick_{var}.png"
	save_png(painter.paint(VARIANTS[var]), pth, "q")
	me = body.data
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3)
	sel = (co[:, 1] > 0.12) & (co[:, 1] < 0.28) & (np.abs(co[:, 0]) < 0.05)
	print(f"  size: withers {co[sel, 2].max() * K:.2f}  ears {co[:, 2].max() * K:.2f}  "
		f"nose-tail {(co[:, 1].max() - co[:, 1].min()) * K:.2f}  width {(co[:, 0].max() - co[:, 0].min()) * K:.2f} studs")
	me.vertices.foreach_set("co", (co * K).ravel())
	me.update()
	mat, _ = make_material(pth)
	me.materials.append(mat)
	setup_render((900, 420), 10)
	for o in list(bpy.context.scene.objects):
		if o.name.startswith("Plane"):
			o.location.z = 0
	body.rotation_euler = (0, 0, math.radians(-90))
	b2 = body.copy()
	bpy.context.scene.collection.objects.link(b2)
	b2.location = (7.5, 0, 0)
	b2.rotation_euler = (0, 0, math.radians(-35))
	camera((3.8, -17.0, 3.8), (3.8, 0, 3.2), 40)
	render("/tmp/llama_quick.png")
	bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 500, 420
	camera((0.0, -7.5, 5.6), (1.2, 0, 4.6), 40)
	render("/tmp/llama_quick_head.png")


def main():
	args = sys.argv[1:]
	t0 = time.time()
	if "--mesh-only" in args:
		mesh_preview()
		return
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
		texnode.image = bpy.data.images.load(tex_paths["White"], check_existing=True)
		for c in CLIPS:
			set_action(arm, acts[c])
			bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, int(acts[c].frame_range[1])
			p = os.path.join(OUT_CLIPS, f"{SPECIES}_{c}.glb")
			export(p, "ACTIVE_ACTIONS", c)
			paths.append(p)
		print(f"  exported {len(paths)} files ({time.time() - t0:.0f}s)")
		verify(paths, {"Walk": WALK_SPEED, "Run": RUN_SPEED, "Flee": FLEE_SPEED})
	if "--preview" in args or "--preview-only" in args:
		only = next((a[7:] for a in args if a.startswith("--only=")), None)
		previews(only)
	print()
	print(f"Ground speed  Walk: {WALK_SPEED:.2f} studs/s   Run: {RUN_SPEED:.2f} studs/s   Flee: {FLEE_SPEED:.2f} studs/s")
	print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
	main()
