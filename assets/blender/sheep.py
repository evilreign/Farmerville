"""Farmerville sheep generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/sheep.py              # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/sheep.py --preview    # ...and the lineup / motion / graze / scale / action previews
    /tmp/bvenv/bin/python assets/blender/sheep.py --action     # chase-clip contact sheet only (no export)

Follows assets/blender/ANIMAL_SPEC.md (adapted from cow.py). Size next to a
Roblox R15 player (5.2 studs): about 3.0 studs at the top of the fleece,
4.3 long (nose to tail), 2.2 wide. Authored directly in studs (SCALE = 1).
Proportions of a well-fleeced Suffolk / Texel type, a little chibi: a big,
deep, round fleece, a smaller face poking out of the wool, short slim legs.

Mesh: a signed distance field: a deep cloud-like fleece (a body ellipsoid
covered with ~90 big wool lumps spread by blue-noise sampling, the lower rim
lumps hanging down over the tops of the legs, soft smooth-min creases), a
short neck buried in the wool with a ruff of curls framing the face, a round
skull with a woolly topknot, a short broad muzzle, flat droopy ears held out
sideways, a short woolly dock of a tail, slim shins under woolly sleeves and
britches. Polygonised with surface nets, smoothed and decimated to 3,600
triangles. Hoof soles are cut flat at z = 0.

Texture: smart-UV unwrap (face enlarged), every texel painted from its 3D
rest position: wool lighter on the lump crowns and warm-shadowed in the
creases between lumps, with soft curly locks (3D cell noise); a soft
wool/skin edge from the SDF part distances; nose pad, eyes with a highlight
(a pale rim on the dark faces), pink inner ears, dark hooves. Variants
(colour only):
    White    white wool, pale pink face and legs
    Cream    warm cream wool, tan face and legs
    Black    dark wool with sun-bleached tips, dark face and legs
    Suffolk  white wool, black face, ears and legs

Rig: the shared 24-bone quadruped armature (+ Jaw under Head).
Eyelids (sheep_goat_pig_lids.py): an upper and a lower lid per eye in the same
Body mesh (thin skin-coloured shells with a dark lash rim, own UV islands),
weighted 100 % to four extra deform bones under Head: LidL, LidR (upper),
LidLowL, LidLowR (lower), with their heads at the lid pivot behind each eye.
At rest the lids are tucked just under the skin, so the open eye looks as
before; only the Squint clip keys them, and Squint keys nothing else.

Clips (24 fps, first frame == last frame, in place):
    Idle   frames 0..72   breathing, look around, ear flicks, tail swish
    Walk   frames 0..24   four-beat lateral walk (LH, LF, RH, RF)
    Run    frames 0..14   bouncy canter with a short suspension
    Graze  frames 0..96   head down at the grass in front of the hooves, nibbling, chewing
  Chase clips:
    Startle   frames 0..30 (1.25 s, NOT looped; starts and ends at the stand)
              flinch with a bleat, bunch up (back hunched), a startled bounce
              straight up with all four hooves tucked together under the
              fleece (~0.7 studs), squashy landing, wool-shaking shiver, settle
    Flee      frames 0..12 (0.5 s)  flat-out bounding gallop, head forward, ears
              pinned back, tail lifted, spine flex
    Struggle  frames 0..24 (1 s)    plunge, buck and twist sideways, both hinds
              kick out behind, little front hop; head swings and bleats
    Exhausted frames 0..72 (3 s)    head low, 4 heavy breaths, weight shifting
  Standoff clip:
    Squint    frames 0..48 (2 s, NOT looped)  lid bones only: the lids come out
              from under the skin and ease slowly into a hard squint (upper lids
              over ~64 % of the eye height, tilted inner corner down = angry
              brow; lower lids rise a little) by frame 30, then hold perfectly
              still to frame 48 (the game freezes on the last frame).
Legs are solved with 2-bone IK every frame so planted hooves do not slide.

Ground speeds (studs per second at normal playback):
    Walk   1.20 studs/s   (24-frame loop, 0.78 stud hoof excursion, duty 0.65)
    Run    4.71 studs/s   (14-frame loop, 1.10 stud hoof excursion, duty 0.40)
    Flee   8.53 studs/s   (12-frame loop, 1.45 stud hoof excursion, duty 0.34)

Orientation: the sheep looks along +Y in Blender (= -Z, Roblox forward, after
the Y-up glTF export). The animal's left side (bones *L) is at -X in Blender.
1 m = 1 stud; origin on the ground between the hooves.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheep_goat_pig_lids as lidkit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIMALS = os.path.join(ROOT, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIMALS, "Clips")
OUT_TEX = os.path.join(ROOT, "textures")
OUT_PREV = os.path.join(ROOT, "previews")

SPECIES = "Sheep"
VARIANTS = ["White", "Cream", "Black", "Suffolk"]
FPS = 24
TEX = 512
VOXEL = 0.022
TARGET_TRIS = 3600

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]
CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72,
	"Squint": lidkit.SQUINT_FRAMES}
ONESHOT = {"Startle", "Squint"}  # not looped (Startle: frame 0 and the last frame are both the neutral stand)
BODY_CLIPS = {c: n for c, n in CLIPS.items() if c != "Squint"}
# Eyelids (see sheep_goat_pig_lids.py): painted-eye ellipsoid radii and tuning.
EYE_RADII = (0.06, 0.075, 0.08)
LID_CFG = dict(depth=0.16, cover=0.64)
LIDS = None  # LidSet of the current build
LID_RASTER = None

# Gait parameters (excursion = how far a planted hoof travels under the body).
# exc / lift are in studs (final size).
WALK = dict(duty=0.65, exc=0.78, lift=0.2, flex=50, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75})
GRAZE = dict(spine=-4.0, chest=-13.0, chest_z=-0.16, neck=-55, neck_fwd=0.12, head=4, stretch=0.14)
RUN = dict(duty=0.40, exc=1.1, lift=0.34, flex=75, phase={"BL": 0.0, "BR": 0.20, "FL": 0.26, "FR": 0.46})
# Flee: bounding gallop with a gathered suspension after the front pair.
FLEE = dict(duty=0.34, exc=1.45, lift=0.44, flex=100, phase={"BL": 0.0, "BR": 0.10, "FL": 0.38, "FR": 0.48})
GAITS = {"Walk": WALK, "Run": RUN, "Flee": FLEE}


def ground_speed(g, frames):
	return g["exc"] / (g["duty"] * frames / FPS)


def spline(x, pts, period=None):
	"""Smooth curve through (frame, value) keys (Catmull-Rom tangents, flat at the ends).
	With `period`, the keys repeat every `period` frames (seamless loop)."""
	pts = sorted(pts)
	if period is not None:
		x = x % period
		pts = [(a - period, v) for a, v in pts[-2:]] + pts + [(a + period, v) for a, v in pts[:2]]
	xs = [a for a, _ in pts]
	ys = [v for _, v in pts]
	if x <= xs[0]:
		return ys[0]
	if x >= xs[-1]:
		return ys[-1]
	i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
	x0, x1 = xs[i], xs[i + 1]
	dx = x1 - x0
	u = (x - x0) / dx

	def tan(j):
		if j <= 0 or j >= len(xs) - 1:
			return 0.0
		return (ys[j + 1] - ys[j - 1]) / (xs[j + 1] - xs[j - 1])
	m0, m1 = tan(i) * dx, tan(i + 1) * dx
	u2, u3 = u * u, u * u * u
	return (2 * u3 - 3 * u2 + 1) * ys[i] + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * ys[i + 1] + (u3 - u2) * m1


# ---------------------------------------------------------------------------
# Signed distance primitives (numpy, P is (N, 3))
# ---------------------------------------------------------------------------

def _len(a):
	return np.sqrt(np.sum(a * a, axis=-1))


def sd_ellipsoid(P, c, r, rot=None):
	q = P - np.asarray(c)
	if rot is not None:
		q = q @ np.asarray(rot)  # rows: world -> local (rot is local->world)
	r = np.asarray(r)
	k0 = _len(q / r)
	k1 = _len(q / (r * r))
	return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_roundbox(P, c, half, rad):
	q = np.abs(P - np.asarray(c)) - (np.asarray(half) - rad)
	return _len(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - rad


def sd_roundcone(P, a, b, r1, r2):
	a = np.asarray(a, float)
	b = np.asarray(b, float)
	ba = b - a
	l2 = float(ba @ ba)
	rr = r1 - r2
	a2 = l2 - rr * rr
	il2 = 1.0 / l2
	pa = P - a
	y = pa @ ba
	z = y - l2
	w = pa * l2 - np.outer(y, ba)
	x2 = np.sum(w * w, axis=-1)
	y2 = y * y * l2
	z2 = z * z * l2
	k = np.sign(rr) * rr * rr * x2
	d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
	d1 = np.sqrt(x2 + z2) * il2 - r2
	d2 = np.sqrt(x2 + y2) * il2 - r1
	return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))


HOOF_R = 0.1  # hoof radius (studs)
HOOF_H = 0.075  # hoof half height


def sd_hoof(P, c):
	"""Rounded, slightly oval cylinder, a little wider at the sole (a small cloven hoof)."""
	q = P - np.asarray(c)
	h = HOOF_H
	widen = 1.0 + 0.12 * np.clip((0.0 - q[:, 2]) / h, -1, 1)
	rxy = np.sqrt((q[:, 0] / 0.92) ** 2 + (q[:, 1] / 1.1) ** 2) / widen
	rr = 0.035
	dx = rxy - (HOOF_R - rr)
	dz = np.abs(q[:, 2]) - (h - rr)
	return np.minimum(np.maximum(dx, dz), 0) + np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dz, 0) ** 2) - rr


def seg_t(P, a, b):
	a = np.asarray(a, float)
	ba = np.asarray(b, float) - a
	return np.clip(((P - a) @ ba) / float(ba @ ba), 0.0, 1.0)


def smin(a, b, k):
	if k <= 0:
		return np.minimum(a, b)
	h = np.maximum(k - np.abs(a - b), 0.0) / k
	return np.minimum(a, b) - h * h * k * 0.25


def smoothstep(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def rot_y(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


# ---------------------------------------------------------------------------
# Anatomy: bones and SDF parts
# ---------------------------------------------------------------------------

LEG_X = 0.36
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)

# ---------------------------------------------------------------------------
# Design space -> final (stud) space.
#
# The sheep is authored directly in studs: `warp` is a plain uniform scale
# (SCALE = 1), kept so the shared code (paint, weights, checks) reads like the
# cow's and the horse's.
# ---------------------------------------------------------------------------

SCALE = 1.0
BODY_SY = 1.0


def _ss(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def warp(P):
	return np.asarray(P, float) * SCALE


def unwarp(Q):
	return np.asarray(Q, float) / SCALE


def final_bone_table():
	"""bone_table() mapped to final space."""
	return {n: (tuple(warp(h)), tuple(warp(t)), p) for n, (h, t, p) in bone_table().items()}


# Short, slim legs: only the shins and hooves show below the fleece.
FRONT = dict(shoulder=(0.9, 1.45), knee=(0.97, 0.6), fet=(0.93, 0.15), hoof=0.95)
BACK = dict(shoulder=(-0.92, 1.5), knee=(-1.1, 0.62), fet=(-1.0, 0.15), hoof=-1.0)

# Fleece: a deep, round cloud of big wool lumps over a body ellipsoid (also used by the paint).
FLEECE_C = np.array([0.0, -0.12, 1.77])
FLEECE_R = np.array([0.88, 1.58, 1.0])


def _fleece_lumps():
	"""Big wool lumps spread evenly (greedy blue noise) over the right half of the
	body ellipsoid and mirrored. The lower rim lumps hang a little lower, so the
	fleece skirt droops over the tops of the legs."""
	rng = np.random.default_rng(5)
	d = rng.normal(size=(6000, 3))
	d /= np.linalg.norm(d, axis=1, keepdims=True)
	d[:, 0] = np.abs(d[:, 0])
	pts = []
	for u in d:
		if u[2] < -0.8:
			continue  # under the belly (never seen; keeps the legs clean)
		p = FLEECE_C + u * FLEECE_R * 0.86
		if p[0] < 0.14:
			p[0] = 0.0
		if any(np.linalg.norm(p - q) < 0.46 for q, _, _ in pts):
			continue
		rad = 0.33 + 0.06 * rng.random() + 0.03 * max(u[2], 0.0)
		if u[2] < -0.3:
			p = p + np.array([0.04 * np.sign(u[0]), 0.0, -0.1 * (1 - u[2] * u[2])])
			rad += 0.02
		pts.append((p, rad, u))
	out = []
	for p, rad, _ in pts:
		out.append((p, rad))
		if p[0] > 0.0:
			q = p.copy()
			q[0] = -q[0]
			out.append((q, rad))
	return out


LUMPS = _fleece_lumps()
# Woolly topknot on the poll and a ruff of curls framing the face.
HEAD_LUMPS = [((0.0, 1.62, 2.58), 0.19), ((-0.15, 1.6, 2.52), 0.15), ((0.15, 1.6, 2.52), 0.15),
	((0.0, 1.76, 2.56), 0.13), ((-0.1, 1.73, 2.53), 0.11), ((0.1, 1.73, 2.53), 0.11)]
RUFF_LUMPS = []
for _a in range(9):
	_ang = math.radians(-100 + 25 * _a)  # around the neck, from one cheek over the top to the other
	RUFF_LUMPS.append(((0.34 * math.sin(_ang), 1.42, 2.25 + 0.34 * math.cos(_ang)), 0.2))
for _sx in (-1, 1):
	RUFF_LUMPS.append(((_sx * 0.22, 1.34, 1.88), 0.22))
RUFF_LUMPS.append(((0.0, 1.38, 1.8), 0.24))
EAR_C = 0.43  # |x| of the ear centre


def _lumps_sdf(P, lumps, k):
	d = None
	for c, r in lumps:
		ds = _len(P - np.asarray(c)) - r
		d = ds if d is None else smin(d, ds, k)
	return d


def sd_fleece(P):
	d = sd_ellipsoid(P, FLEECE_C, FLEECE_R)
	for c, r in LUMPS:
		q = P - c
		ds = np.sqrt(np.sum(q * q, -1)) - r
		d = smin(d, ds, 0.13)
	return d


def sd_topknot(P):
	return _lumps_sdf(P, HEAD_LUMPS, 0.06)


def sd_ruff(P):
	return _lumps_sdf(P, RUFF_LUMPS, 0.07)


def bone_table():
	"""name -> (head, tail, parent)."""
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.95, 1.85), (0, -0.15, 1.88), "Root"),
		"Spine": ((0, -0.15, 1.88), (0, 0.45, 1.9), "Hips"),
		"Chest": ((0, 0.45, 1.9), (0, 0.8, 1.95), "Spine"),
		"Neck": ((0, 0.8, 1.95), (0, 1.5, 2.3), "Chest"),
		"Head": ((0, 1.5, 2.3), (0, 2.3, 2.1), "Neck"),
		"Jaw": ((0, 1.95, 2.06), (0, 2.32, 2.0), "Head"),
		"Tail1": ((0, -1.55, 2.08), (0, -1.67, 1.93), "Hips"),
		"Tail2": ((0, -1.67, 1.93), (0, -1.71, 1.82), "Tail1"),
		"Tail3": ((0, -1.71, 1.82), (0, -1.72, 1.72), "Tail2"),
	}
	for s, sx in SIDES.items():
		B["Ear" + s] = ((sx * 0.2, 1.74, 2.42), (sx * 0.62, 1.72, 2.26), "Head")
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			x = sx * LEG_X
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			gr = (x, L["hoof"], 0.0)
			n = f"Leg{fb}{s}_"
			B[n + "Upper"] = (sh, kn, par)
			B[n + "Lower"] = (kn, fe, n + "Upper")
			B[n + "Hoof"] = (fe, gr, n + "Lower")
	return B


BONE_ORDER = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]


class Part:
	def __init__(self, name, sdf, k, bones, region, tau=0.02):
		self.name = name
		self.sdf = sdf  # P -> d
		self.k = k  # smooth-min radius with what came before
		self.bones = bones  # P -> {bone: weight array}
		self.region = region
		self.tau = tau


def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.1 - y) / 0.8, 0, 1)
	wc = np.clip((y - 0.25) / 0.5, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(2.15, 2.06, P[:, 2]) * smoothstep(1.95, 2.08, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


def chain_w(a, b, bone, parent=None, child=None, top=0.3, bottom=0.25):
	"""Weights along a round cone: blends into the parent at the top and the child at the bottom."""
	def f(P):
		t = seg_t(P, a, b)
		w = {bone: np.ones(len(P))}
		if parent:
			wp = 0.5 * np.clip(1 - t / top, 0, 1) if parent != "_full" else 0
			w[parent] = wp
			w[bone] = w[bone] - wp
		if child:
			wc = 0.5 * np.clip((t - (1 - bottom)) / bottom, 0, 1)
			w[child] = wc
			w[bone] = w[bone] - wc
		return w
	return f


def const_w(**kw):
	def f(P):
		return {b: np.full(len(P), float(v)) for b, v in kw.items()}
	return f


NECK_A, NECK_B = (0, 0.75, 1.95), (0, 1.42, 2.28)


def neck_w(P):
	t = seg_t(P, NECK_A, NECK_B)
	wc = np.clip(1 - t / 0.55, 0, 1)
	wh = np.clip((t - 0.85) / 0.15, 0, 1) * 0.5
	return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}


def build_parts():
	B = bone_table()
	parts = []
	add = parts.append
	# Fleece: one deep cloud of wool lumps.
	add(Part("fleece", sd_fleece, 0, torso_w, "wool", tau=0.03))
	# Short woolly neck, mostly buried in the fleece, and a ruff of curls around the face.
	add(Part("neck", lambda P: sd_roundcone(P, NECK_A, NECK_B, 0.5, 0.34), 0.12, neck_w, "wool", tau=0.03))
	add(Part("ruff", sd_ruff, 0.08, neck_w, "wool", tau=0.03))
	# Head: a round skull and a short, broad muzzle poking out of the wool.
	add(Part("skull", lambda P: sd_ellipsoid(P, (0, 1.72, 2.33), (0.28, 0.32, 0.29)), 0.1, head_w, "head"))
	add(Part("face", lambda P: sd_roundcone(P, (0, 1.86, 2.31), (0, 2.18, 2.14), 0.23, 0.18), 0.1, head_w, "head"))
	add(Part("nose", lambda P: sd_ellipsoid(P, (0, 2.24, 2.12), (0.185, 0.14, 0.145)), 0.08, head_w, "head"))
	add(Part("cheek", lambda P: sd_ellipsoid(P, (0, 1.9, 2.2), (0.215, 0.24, 0.15)), 0.08, head_w, "head"))
	add(Part("topknot", sd_topknot, 0.05, const_w(Head=1), "wool"))
	for s, sx in SIDES.items():
		# Ears: soft, flat, held out sideways and drooping.
		ea = Vector(B["Ear" + s][0])
		eb = Vector(B["Ear" + s][1])
		erot = rot_y(sx * 32) @ rot_z(-sx * 8)
		ec = (sx * EAR_C, 1.73, 2.34)
		add(Part("ear" + s, (lambda ec, erot: lambda P: sd_ellipsoid(P, ec, (0.22, 0.09, 0.06), erot))(ec, erot), 0.035,
			(lambda a, b, bn: lambda P: (lambda t: {bn: smoothstep(0.0, 0.35, t), "Head": 1 - smoothstep(0.0, 0.35, t)})(seg_t(P, a, b)))(ea, eb, "Ear" + s),
			"ear"))
	# Tail: a short, fat woolly dock hanging over the rump.
	t0, t1, t2, t3 = B["Tail1"][0], B["Tail1"][1], B["Tail2"][1], B["Tail3"][1]
	add(Part("tail1", lambda P: sd_roundcone(P, t0, t1, 0.19, 0.18), 0.12, chain_w(t0, t1, "Tail1", parent="Hips", child="Tail2"), "wool"))
	add(Part("tail2", lambda P: sd_roundcone(P, t1, t2, 0.18, 0.16), 0.06, chain_w(t1, t2, "Tail2", parent="Tail1", child="Tail3"), "wool"))
	add(Part("tail3", lambda P: sd_roundcone(P, t2, t3, 0.16, 0.13), 0.05, chain_w(t2, t3, "Tail3", parent="Tail2"), "wool"))
	# Legs: slim shins under woolly sleeves / britches that hang from the fleece.
	for s, sx in SIDES.items():
		x = sx * LEG_X
		for fb, L, par, r_top in (("F", FRONT, "Chest", 0.14), ("B", BACK, "Hips", 0.16)):
			n = f"Leg{fb}{s}_"
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
			if fb == "B":
				add(Part("britches" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.27, 0.34, 0.34)))((x * 1.05, -1.0, 0.9)), 0.1,
					const_w(**{par: 0.6, up: 0.4}), "wool", tau=0.03))
			else:
				add(Part("sleeve" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.23, 0.26, 0.3)))((x * 1.02, 0.92, 0.88)), 0.1,
					const_w(**{par: 0.6, up: 0.4}), "wool", tau=0.03))

			def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
				t = seg_t(P, sh, kn)
				wp = np.clip(1 - t / 0.45, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {par: wp, up: 1 - wp - wl, lo: wl}
			add(Part("upper" + fb + s, (lambda sh, kn, r: lambda P: sd_roundcone(P, sh, kn, r, 0.105))(sh, kn, r_top), 0.08, upper_w, "leg"))
			add(Part("lower" + fb + s, (lambda kn, fe: lambda P: sd_roundcone(P, kn, fe, 0.105, 0.088))(kn, fe), 0.04,
				chain_w(kn, fe, lo, parent=up, child=ho, top=0.25, bottom=0.25), "leg"))
			hc = (x, L["hoof"], HOOF_H)
			add(Part("hoof" + fb + s, (lambda hc: lambda P: sd_hoof(P, hc))(hc), 0.03,
				(lambda lo, ho: lambda P: {ho: smoothstep(0.2, 0.13, P[:, 2]), lo: 1 - smoothstep(0.2, 0.13, P[:, 2])})(lo, ho), "hoof"))
	return parts

def full_sdf(parts, P):
	d = None
	for p in parts:
		v = p.sdf(P)
		d = v if d is None else smin(d, v, p.k)
	# Flat hoof soles on the ground plane.
	return np.maximum(d, -P[:, 2])


# ---------------------------------------------------------------------------
# Surface nets
# ---------------------------------------------------------------------------

def surface_nets(parts, lo, hi, h):
	xs = np.arange(lo[0], hi[0] + h, h)
	ys = np.arange(lo[1], hi[1] + h, h)
	zs = np.arange(lo[2], hi[2] + h, h)
	nx, ny, nz = len(xs), len(ys), len(zs)
	G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1).reshape(-1, 3)
	F = np.empty(len(G))
	step = 400000
	for i in range(0, len(G), step):
		F[i:i + step] = full_sdf(parts, unwarp(G[i:i + step]))
	F = F.reshape(nx, ny, nz)
	G = G.reshape(nx, ny, nz, 3)
	inside = F < 0
	acc = np.zeros((nx - 1, ny - 1, nz - 1, 3))
	cnt = np.zeros((nx - 1, ny - 1, nz - 1))
	for ax in range(3):
		sl0 = [slice(None)] * 3
		sl1 = [slice(None)] * 3
		sl0[ax] = slice(0, -1)
		sl1[ax] = slice(1, None)
		f0, f1 = F[tuple(sl0)], F[tuple(sl1)]
		cross = inside[tuple(sl0)] != inside[tuple(sl1)]
		t = np.where(cross, f0 / np.where(cross, f0 - f1, 1.0), 0.0)
		pt = G[tuple(sl0)] + (G[tuple(sl1)] - G[tuple(sl0)]) * t[..., None]
		pt = pt * cross[..., None]
		others = [a for a in range(3) if a != ax]
		for d0 in (0, 1):
			for d1 in (0, 1):
				sl = [slice(None)] * 3
				sl[others[0]] = slice(d0, d0 + (F.shape[others[0]] - 1))
				sl[others[1]] = slice(d1, d1 + (F.shape[others[1]] - 1))
				acc += pt[tuple(sl)]
				cnt += cross[tuple(sl)]
	has = cnt > 0
	idx = -np.ones(cnt.shape, dtype=np.int64)
	idx[has] = np.arange(int(has.sum()))
	verts = acc[has] / cnt[has][:, None]
	quads = []
	for ax in range(3):
		o = [a for a in range(3) if a != ax]
		sl0 = [slice(None)] * 3
		sl1 = [slice(None)] * 3
		sl0[ax] = slice(0, -1)
		sl1[ax] = slice(1, None)
		cross = inside[tuple(sl0)] != inside[tuple(sl1)]
		ins0 = inside[tuple(sl0)]
		# Only edges with all four neighbouring cells inside the grid.
		m = np.zeros_like(cross)
		inner = [slice(None)] * 3
		inner[o[0]] = slice(1, -1)
		inner[o[1]] = slice(1, -1)
		m[tuple(inner)] = cross[tuple(inner)]
		e = np.argwhere(m)
		c = e.copy()

		def cell(d0, d1):
			cc = c.copy()
			cc[:, o[0]] -= d0
			cc[:, o[1]] -= d1
			return idx[cc[:, 0], cc[:, 1], cc[:, 2]]
		q = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], axis=1)
		flip = ins0[e[:, 0], e[:, 1], e[:, 2]]
		# Orientation: inside at the low end -> outward normal along +ax.
		v = verts[q]
		nrm = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
		want = np.where(flip, 1.0, -1.0)
		bad = np.sign(nrm[:, ax]) != want
		q[bad] = q[bad][:, ::-1]
		quads.append(q)
	return verts, np.concatenate(quads)


def laplacian_smooth(verts, faces, iters=4, lam=0.5, mu=-0.53):
	"""Taubin smoothing (no shrinking)."""
	n = len(verts)
	e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 3]], faces[:, [3, 0]]])
	e = np.concatenate([e, e[:, ::-1]])
	deg = np.bincount(e[:, 0], minlength=n).astype(float)
	V = verts.copy()
	for _ in range(iters):
		for f in (lam, mu):
			s = np.zeros_like(V)
			np.add.at(s, e[:, 0], V[e[:, 1]])
			avg = s / np.maximum(deg, 1)[:, None]
			V = V + f * (avg - V)
	return V


# ---------------------------------------------------------------------------
# Blender mesh
# ---------------------------------------------------------------------------

def clear_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)


def build_mesh(parts):
	lo = (-1.3, -2.15, -0.05)
	hi = (1.3, 2.6, 3.25)
	verts, quads = surface_nets(parts, lo, hi, VOXEL * SCALE)
	verts = laplacian_smooth(verts, quads)
	verts[:, 2] = np.maximum(verts[:, 2], 0.0)
	me = bpy.data.meshes.new("Body")
	me.from_pydata(verts.tolist(), [], quads.tolist())
	me.validate()
	me.update()
	ob = bpy.data.objects.new("Body", me)
	bpy.context.scene.collection.objects.link(ob)
	raw = len(me.polygons) * 2
	mod = ob.modifiers.new("Decimate", "DECIMATE")
	mod.ratio = TARGET_TRIS / raw
	mod.use_symmetry = True
	mod.symmetry_axis = "X"
	mod.use_collapse_triangulate = True
	dg = bpy.context.evaluated_depsgraph_get()
	me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
	ob.modifiers.clear()
	ob.data = me2
	bpy.data.meshes.remove(me)
	me2.name = "Body"
	for v in me2.vertices:
		if v.co.z < 0:
			v.co.z = 0.0
	me2.shade_smooth()
	return ob


def unwrap(ob):
	bpy.context.view_layer.objects.active = ob
	ob.select_set(True)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	# Give the face (eyes, muzzle) more texels, then repack.
	me = ob.data
	uv = me.uv_layers.active.data
	for poly in me.polygons:
		c = Vector(unwarp(np.array(poly.center[:])))
		if c.y > 1.75 and c.z > 1.92:
			s = 2.0 if c.y > 1.95 else 1.5
		elif c.z < 0.16:
			s = 1.3  # hooves
		else:
			continue
		for li in poly.loop_indices:
			uv[li].uv = uv[li].uv * s
	if LIDS is not None:
		LIDS.layout_uvs(ob)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.select_all(action="SELECT")
	bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
	bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Texture painting
# ---------------------------------------------------------------------------

def rasterize(ob, res):
	"""Per texel: rest position, normal and a filled mask (bottom-up rows)."""
	me = ob.data
	me.calc_loop_triangles()
	uvd = me.uv_layers.active.data
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	P = np.zeros((res, res, 3))
	N = np.zeros((res, res, 3))
	M = np.zeros((res, res), bool)
	for tri in me.loop_triangles:
		uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
		vi = list(tri.vertices)
		x0, y0 = np.floor(uv.min(0)).astype(int)
		x1, y1 = np.ceil(uv.max(0)).astype(int)
		x0, y0 = max(x0 - 1, 0), max(y0 - 1, 0)
		x1, y1 = min(x1 + 1, res - 1), min(y1 + 1, res - 1)
		xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
		px = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
		a, b, c = uv
		v0, v1 = b - a, c - a
		den = v0[0] * v1[1] - v1[0] * v0[1]
		if abs(den) < 1e-12:
			continue
		d = px - a
		l1 = (d[:, 0] * v1[1] - v1[0] * d[:, 1]) / den
		l2 = (v0[0] * d[:, 1] - d[:, 0] * v0[1]) / den
		l0 = 1 - l1 - l2
		# Slightly generous so edges are covered (dilation fills the rest).
		ok = (l0 > -0.02) & (l1 > -0.02) & (l2 > -0.02)
		if not ok.any():
			continue
		L = np.stack([l0, l1, l2], 1)[ok]
		pi = px[ok].astype(int)
		P[pi[:, 1], pi[:, 0]] = L @ co[vi]
		N[pi[:, 1], pi[:, 0]] = L @ vn[vi]
		M[pi[:, 1], pi[:, 0]] = True
	N /= np.maximum(_len(N), 1e-9)[..., None]
	return P, N, M


def dilate(img, mask, iters=8):
	img = img.copy()
	mask = mask.copy()
	for _ in range(iters):
		acc = np.zeros_like(img)
		cnt = np.zeros(mask.shape)
		for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
			m = np.roll(np.roll(mask, dy, 0), dx, 1)
			acc += np.roll(np.roll(img, dy, 0), dx, 1) * m[..., None]
			cnt += m
		new = (~mask) & (cnt > 0)
		img[new] = acc[new] / cnt[new][:, None]
		mask = mask | new
	img[~mask] = img[mask].mean(0)
	return img


def worley(P, cell, seed=0):
	"""Nearest and second-nearest distances to jittered feature points (3D cell noise)."""
	rng = np.random.default_rng(seed)
	J = rng.random((64, 64, 64, 3))
	g = np.floor(P / cell).astype(int)
	f1 = np.full(len(P), 9.0)
	f2 = np.full(len(P), 9.0)
	for dx in (-1, 0, 1):
		for dy in (-1, 0, 1):
			for dz in (-1, 0, 1):
				c = g + np.array([dx, dy, dz])
				j = J[c[:, 0] % 64, c[:, 1] % 64, c[:, 2] % 64]
				d = _len(P - (c + j) * cell)
				f2 = np.where(d < f1, f1, np.minimum(f2, d))
				f1 = np.minimum(f1, d)
	return f1, f2


def rgb(*c):
	return np.array(c, float) / 255.0


def mix(a, b, t):
	t = np.asarray(t)[..., None] if np.ndim(t) else t
	return a * (1 - t) + b * t


def feature_points(parts):
	"""Eye centres on the head surface (found by marching out from the skull)."""
	pts = {}
	for s, sx in SIDES.items():
		o = np.array([sx * 0.05, 1.93, 2.37])
		d = np.array([sx * 0.8, 0.45, 0.2])
		d /= np.linalg.norm(d)
		ts = np.linspace(0, 0.6, 601)
		P = o + ts[:, None] * d
		f = full_sdf(parts, P)
		i = int(np.argmax(f > 0))
		pts["eye" + s] = P[i]
		pts["eyedir" + s] = d
	return pts


VARIANT_COLS = {
	# wool, face/legs skin, nose, hoof
	"White": (rgb(248, 242, 226), rgb(230, 188, 172), rgb(214, 160, 160), rgb(96, 84, 80)),
	"Cream": (rgb(240, 222, 190), rgb(206, 168, 132), rgb(150, 108, 98), rgb(84, 70, 64)),
	"Black": (rgb(78, 68, 72), rgb(60, 54, 58), rgb(44, 40, 44), rgb(52, 46, 48)),
	"Suffolk": (rgb(244, 238, 222), rgb(58, 54, 60), rgb(40, 36, 42), rgb(46, 42, 46)),
}


def paint(parts, P, N, variant):
	"""Paint every texel from its rest position and normal."""
	n = len(P)
	x, y, z = P[:, 0], P[:, 1], P[:, 2]
	ax = np.abs(x)
	nz = N[:, 2]
	D = np.stack([p.sdf(P) for p in parts], 1)
	region = np.array([p.region for p in parts])[np.argmin(D, 1)]
	fp = feature_points(parts)
	wool_c, skin_c, nose_c, hoof_c = VARIANT_COLS[variant]

	def soft_ell(c, r, edge=0.25):
		q = _len((P - np.asarray(c)) / np.asarray(r))
		return smoothstep(1 + edge, 1 - edge, q)

	# Soft wool/skin boundary from the part distances.
	is_wool = np.array([p.region == "wool" for p in parts])
	dw = D[:, is_wool].min(1)
	ds = D[:, ~is_wool].min(1)
	wool = smoothstep(0.025, -0.025, dw - ds)
	# Wool: each lump lighter on its crown, a little deeper in the creases,
	# plus soft curly locks (long waves, no noise).
	allumps = LUMPS + [(np.asarray(c), r) for c, r in HEAD_LUMPS + RUFF_LUMPS]
	DL = np.stack([_len(P - np.asarray(c)) - r for c, r in allumps], 1)
	DL.sort(1)
	lump = np.zeros(n)
	for c, r in allumps:
		lump = np.maximum(lump, 1 - _len(P - np.asarray(c)) / (r + 0.12))
	# Creases where two big lumps meet, and small curly locks (cell noise) everywhere.
	crease = smoothstep(0.09, 0.0, DL[:, 1] - DL[:, 0])
	f1, f2 = worley(P, 0.12, seed=3)
	lock = smoothstep(0.0, 0.08, f2 - f1)  # 0 on the seams between locks
	tip = smoothstep(0.09, 0.0, f1)  # the round crown of each lock
	warm = wool_c * rgb(236, 224, 200) / rgb(248, 242, 226)
	wcol = wool_c * (0.86 + 0.12 * smoothstep(0.05, 0.45, lump) - 0.035 * (1 - lock) + 0.02 * tip)[:, None]
	wcol = mix(wcol, warm * 0.8, 0.45 * crease)
	wcol = mix(wcol, wool_c * 1.04, 0.3 * smoothstep(0.2, 0.9, nz))
	if variant == "Black":
		wcol = mix(wcol, rgb(110, 92, 86), 0.25 * smoothstep(0.3, 0.9, nz))  # sun-bleached tips
	# Skin (face, ears, legs).
	scol = np.tile(skin_c, (n, 1))
	if variant in ("White", "Cream"):
		scol = mix(scol, skin_c * 0.9, 0.5 * smoothstep(0.6, 0.2, z))
	col = mix(scol, wcol, wool)

	# Painterly light wash: lighter on top, a little deeper underneath.
	shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.1 * smoothstep(0.0, -0.8, nz)
	col = col * shade[:, None]

	is_head = (region == "head") | (region == "ear")
	# Nose pad and nostrils, a soft mouth line.
	pad = soft_ell((0, 2.38, 2.14), (0.14, 0.085, 0.09), 0.3) * is_head
	col = mix(col, nose_c, 0.8 * pad)
	for sx in (-1, 1):
		nost = soft_ell((sx * 0.062, 2.385, 2.155), (0.028, 0.03, 0.022), 0.4) * is_head
		col = mix(col, nose_c * 0.55, nost)
	mouth = soft_ell((0, 2.33, 2.03), (0.12, 0.08, 0.008), 0.6) * is_head
	col = mix(col, nose_c * 0.6, 0.7 * mouth)

	# Eyes: a dark iris with a white highlight, an off-white sclera showing at
	# the front and back corners (it stays visible in the squint slit), a thin
	# dark lid margin and a soft lid line.
	for s in SIDES:
		c = fp["eye" + s]
		e = soft_ell(c, (0.06, 0.075, 0.08), 0.14)
		if variant in ("Black", "Suffolk"):
			# A pale rim so the eye reads on a dark face.
			rim = soft_ell(c, (0.068, 0.086, 0.092), 0.12)
			col = mix(col, rgb(150, 136, 128), 0.7 * rim)
		margin = soft_ell(c, (0.064, 0.081, 0.086), 0.08) * (1 - e)
		col = mix(col, rgb(52, 42, 42), 0.7 * margin)
		q = _len((P - c) / np.array([0.06, 0.075, 0.08]))
		scl = rgb(242, 238, 230) * (1 - 0.1 * smoothstep(0.6, 1.0, q) - 0.06 * smoothstep(c[2], c[2] + 0.06, z))[:, None]
		col = mix(col, scl, e)
		iris = soft_ell(c + np.array([0, 0.075 * 0.1, 0]), (0.06, 0.075 * 0.54, 0.08 * 1.02), 0.1)  # a little toward the nose: it glares ahead
		col = mix(col, rgb(34, 26, 28), iris)
		hl = soft_ell(c + np.array([0, 0.02, 0.022]), (0.03, 0.018, 0.018), 0.3)
		col = mix(col, rgb(252, 250, 246), hl * iris)
		lid = soft_ell(c + np.array([0, -0.004, 0.02]), (0.06, 0.08, 0.075), 0.1) * (1 - e)
		col = mix(col, col * 0.78, 0.5 * lid * smoothstep(c[2] + 0.03, c[2] + 0.06, z))

	# Inner ears: pink on the forward/underside.
	ear = (region == "ear")
	inner = ear * smoothstep(0.1, 0.6, N[:, 1] - 0.4 * nz) * smoothstep(0.55, 0.3, _len(np.stack([(ax - EAR_C) * 0.9, (y - 1.73) * 2.2, (z - 2.34) * 2.2], 1)))
	ear_in = {"White": rgb(238, 168, 170), "Cream": rgb(226, 160, 150), "Black": rgb(118, 88, 92), "Suffolk": rgb(96, 74, 78)}[variant]
	col = mix(col, ear_in, 0.8 * inner)

	# Hooves.
	hoof = smoothstep(0.16, 0.13, z)
	col = mix(col, hoof_c * (0.9 + 0.15 * smoothstep(0, 0.15, z))[:, None], hoof)
	return np.clip(col, 0, 1)


def make_texture(parts, ob, variant, raster):
	P, N, M = raster
	img = np.zeros((TEX, TEX, 3))
	img[M] = paint(parts, unwarp(P[M]), N[M], variant)
	if LIDS is not None:
		img = LIDS.paint(img, LID_RASTER, lambda Q, NN: paint(parts, unwarp(Q), NN, variant))
	img = dilate(img, M)
	path = os.path.join(OUT_TEX, f"{SPECIES}_{variant}.png")
	os.makedirs(OUT_TEX, exist_ok=True)
	name = f"{SPECIES}_{variant}"
	im = bpy.data.images.get(name) or bpy.data.images.new(name, TEX, TEX, alpha=False)
	rgba = np.concatenate([img, np.ones((TEX, TEX, 1))], -1).astype(np.float32)
	im.pixels.foreach_set(rgba.ravel())
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()
	return path


def make_material(image_path):
	mat = bpy.data.materials.new(SPECIES)
	nt = mat.node_tree
	bsdf = nt.nodes.get("Principled BSDF")
	tex = nt.nodes.new("ShaderNodeTexImage")
	tex.name = "Tex"
	tex.image = bpy.data.images.load(image_path, check_existing=True)
	nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
	bsdf.inputs["Roughness"].default_value = 0.85
	if "Specular IOR Level" in bsdf.inputs:
		bsdf.inputs["Specular IOR Level"].default_value = 0.2
	mat.use_backface_culling = True
	return mat


def set_variant_image(mat, image_path):
	img = bpy.data.images.load(image_path, check_existing=True)
	img.reload()
	mat.node_tree.nodes["Tex"].image = img


# ---------------------------------------------------------------------------
# Armature and weights
# ---------------------------------------------------------------------------

def build_armature():
	B = final_bone_table()
	ad = bpy.data.armatures.new("Armature")
	arm = bpy.data.objects.new("Armature", ad)
	bpy.context.scene.collection.objects.link(arm)
	bpy.context.view_layer.objects.active = arm
	arm.select_set(True)
	bpy.ops.object.mode_set(mode="EDIT")
	for name in BONE_ORDER:
		h, t, par = B[name]
		eb = ad.edit_bones.new(name)
		eb.head = h
		eb.tail = t
		eb.roll = 0.0
		eb.use_deform = True
		if par:
			eb.parent = ad.edit_bones[par]
			eb.use_connect = False
	bpy.ops.object.mode_set(mode="OBJECT")
	for pb in arm.pose.bones:
		pb.rotation_mode = "QUATERNION"
	return arm


def skin(parts, ob, arm):
	me = ob.data
	P = unwarp(np.array([v.co[:] for v in me.vertices]))
	D = np.stack([p.sdf(P) for p in parts], 1)
	dmin = D.min(1, keepdims=True)
	taus = np.array([p.tau for p in parts])
	M = np.exp(-(D - dmin) / taus)
	M[(D - dmin) > 4 * taus] = 0
	W = {b: np.zeros(len(P)) for b in BONE_ORDER}
	for j, p in enumerate(parts):
		m = M[:, j]
		if not m.any():
			continue
		for b, w in p.bones(P).items():
			W[b] += m * w
	names = list(W)
	A = np.stack([W[b] for b in names], 1)
	A = np.maximum(A, 0)
	A /= A.sum(1, keepdims=True)
	# Keep the 4 largest, drop tiny ones, renormalise.
	order = np.argsort(-A, 1)
	keep = np.zeros_like(A, bool)
	np.put_along_axis(keep, order[:, :4], True, 1)
	A = np.where(keep & (A > 0.02), A, 0)
	A /= A.sum(1, keepdims=True)
	groups = {b: ob.vertex_groups.new(name=b) for b in names}
	for vi in range(len(P)):
		for bj in np.nonzero(A[vi])[0]:
			groups[names[bj]].add([vi], float(A[vi, bj]), "REPLACE")
	mod = ob.modifiers.new("Armature", "ARMATURE")
	mod.object = arm
	ob.parent = arm
	return A, names


# ---------------------------------------------------------------------------
# Animation: FK + leg IK
# ---------------------------------------------------------------------------

def Rx(deg):
	return Matrix.Rotation(math.radians(deg), 3, "X")


def Ry(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Y")


def Rz(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Z")


class Rig:
	def __init__(self, arm):
		self.arm = arm
		self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
		self.length = {b.name: b.length for b in arm.data.bones}

	def basis_from_axes(self, bone, R=None, t=None):
		"""Rotation R (3x3, armature axes) and translation t (armature axes), relative to the parent."""
		r3 = self.rest[bone].to_3x3()
		inv = r3.inverted()
		M = Matrix.Identity(4)
		if R is not None:
			M = (inv @ R @ r3).to_4x4()
		if t is not None:
			M.translation = inv @ Vector(t)
		return M

	def fk(self, basis, upto=None):
		P = {}
		for name in BONE_ORDER:
			par = self.parent[name]
			B = basis.get(name, Matrix.Identity(4))
			if par is None:
				P[name] = self.rest[name] @ B
			else:
				P[name] = P[par] @ self.rest[par].inverted() @ self.rest[name] @ B
		return P

	def frame0(self, P, name):
		"""Bone matrix with an identity basis, given the posed parent."""
		par = self.parent[name]
		return P[par] @ self.rest[par].inverted() @ self.rest[name]


def ease(s):
	return s * s * (3 - 2 * s)


def st(x, y, z):
	"""A body translation given in studs (body() translations are in design units)."""
	return Vector((x, y, z)) / SCALE


def rot2(v, ang):
	"""Rotate a (y, z) vector by ang (radians, y toward z)."""
	c, s = math.cos(ang), math.sin(ang)
	return Vector((v[0] * c - v[1] * s, v[0] * s + v[1] * c))


LEGS = {}
for _s, _sx in SIDES.items():
	for _fb, _L, _par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
		_fet = warp((_sx * LEG_X, *_L["fet"]))
		_gnd = warp((_sx * LEG_X, _L["hoof"], 0.0))
		LEGS[_fb + _s] = dict(
			x=float(_fet[0]), fb=_fb, parent=_par,
			up=f"Leg{_fb}{_s}_Upper", lo=f"Leg{_fb}{_s}_Lower", ho=f"Leg{_fb}{_s}_Hoof",
			g=float(_gnd[1]), fet=Vector((float(_fet[1]), float(_fet[2]))),
		)
TOE = 0.085  # edge of the flat sole
HEEL = -TOE
SHIFT_MAX = 0.12  # how far a shoulder / hip may slide toward a far hoof


class Animator:
	def __init__(self, rig):
		self.rig = rig
		self.reach = {}
		for k, leg in LEGS.items():
			self.reach[k] = rig.length[leg["up"]] + rig.length[leg["lo"]]

	# -- per clip body motion (armature-axis rotations relative to the parent) --
	def body(self, clip, t):
		"""t in [0,1) of the loop. Returns {bone: (R, translation)}."""
		tau = 2 * math.pi
		b = {}
		if clip == "Idle":
			br = math.sin(tau * t * 3)  # 3 breaths per loop
			b["Spine"] = (Rx(0.6 * br), None)
			b["Chest"] = (Rx(0.5 * br), Vector((0, 0, 0.006 * br)))
			look = math.sin(tau * t)
			b["Neck"] = (Rz(7 * look) @ Rx(2 * math.sin(tau * t * 2)), None)
			b["Head"] = (Rz(5 * look) @ Ry(-5 * math.sin(tau * t + 0.6)) @ Rx(3 * math.sin(tau * t * 2 + 1.0)), None)
			b["Jaw"] = (Rx(-2.5 * max(0, math.sin(tau * t * 6))), None)
			flickL = self.pulse(t, 0.28, 0.06)
			flickR = self.pulse(t, 0.68, 0.06)
			b["EarL"] = (Ry(-25 * flickL) @ Rz(-12 * flickL + 4 * math.sin(tau * t)), None)
			b["EarR"] = (Ry(25 * flickR) @ Rz(12 * flickR - 4 * math.sin(tau * t)), None)
			sw = math.sin(tau * t * 2)
			swish = self.pulse(t, 0.5, 0.12)
			b["Tail1"] = (Ry(8 * sw + 20 * swish), None)
			b["Tail2"] = (Ry(10 * math.sin(tau * t * 2 - 0.7) + 25 * self.pulse(t, 0.53, 0.12)), None)
			b["Tail3"] = (Ry(12 * math.sin(tau * t * 2 - 1.4) + 25 * self.pulse(t, 0.56, 0.12)), None)
		elif clip == "Walk":
			two = math.sin(tau * (2 * t + 0.1))
			b["Hips"] = (Rx(1.2 * math.sin(tau * 2 * t)) @ Ry(2.0 * math.sin(tau * t)), Vector((0, 0, -0.02 - 0.015 * math.cos(tau * 2 * t))))
			b["Spine"] = (Ry(-1.5 * math.sin(tau * t)) @ Rz(1.5 * math.sin(tau * t)), None)
			b["Chest"] = (Ry(-1.0 * math.sin(tau * t)) @ Rz(1.5 * math.sin(tau * t)), None)
			b["Neck"] = (Rx(-3 + 4 * two) @ Rz(-2.5 * math.sin(tau * t)), None)
			b["Head"] = (Rx(-2 * two), None)
			b["EarL"] = (Rz(-6 * math.sin(tau * t)), None)
			b["EarR"] = (Rz(6 * math.sin(tau * t + 0.5)), None)
			b["Tail1"] = (Ry(10 * math.sin(tau * t)), None)
			b["Tail2"] = (Ry(12 * math.sin(tau * t - 0.8)), None)
			b["Tail3"] = (Ry(14 * math.sin(tau * t - 1.6)), None)
		elif clip == "Run":
			c = math.cos(tau * (t - 0.02))
			b["Hips"] = (Rx(6.5 * c), Vector((0, 0, -0.05 + 0.055 * math.cos(tau * (t - 0.93)))))
			b["Spine"] = (Rx(-2.5 * math.cos(tau * (t - 0.1))), None)
			b["Chest"] = (Rx(-2.0 * math.cos(tau * (t - 0.15))), None)
			b["Neck"] = (Rx(-8 - 6.0 * math.cos(tau * (t - 0.1))), None)
			b["Head"] = (Rx(4 + 3 * math.cos(tau * (t - 0.25))), None)
			b["EarL"] = (Rz(-20 - 6 * c) @ Ry(-8), None)
			b["EarR"] = (Rz(20 + 6 * c) @ Ry(8), None)
			b["Tail1"] = (Rx(-14 - 8 * math.cos(tau * (t - 0.2))) @ Ry(5 * math.sin(tau * t)), None)
			b["Tail2"] = (Rx(-12 - 8 * math.cos(tau * (t - 0.35))), None)
			b["Tail3"] = (Rx(-8 - 10 * math.cos(tau * (t - 0.5))), None)
		elif clip == "Graze":
			nib = math.sin(tau * t * 4)
			chew = math.sin(tau * t * 10)
			side = math.sin(tau * t)
			G = GRAZE
			b["Spine"] = (Rx(G["spine"]), None)
			b["Chest"] = (Rx(G["chest"] + 0.4 * math.sin(tau * t * 3)), Vector((0, 0, G["chest_z"])))
			b["Neck"] = (Rz(6 * side) @ Rx(G["neck"] + 2.5 * nib), Vector((0, G["neck_fwd"], 0)))
			b["Head"] = (Rz(4 * math.sin(tau * t + 0.8)) @ Rx(G["head"] + 3 * math.sin(tau * t * 4 + 0.6)), Vector((0, G["stretch"], 0)))
			b["Jaw"] = (Rz(3 * math.sin(tau * t * 10 + 1.2)) @ Rx(-4 - 4 * chew), None)
			flick = self.pulse(t, 0.4, 0.05)
			b["EarL"] = (Ry(-10) @ Rz(-20 * flick), None)
			b["EarR"] = (Ry(10) @ Rz(25 * self.pulse(t, 0.8, 0.05)), None)
			b["Tail1"] = (Ry(9 * math.sin(tau * t * 2)), None)
			b["Tail2"] = (Ry(12 * math.sin(tau * t * 2 - 0.8) + 25 * self.pulse(t, 0.3, 0.1)), None)
			b["Tail3"] = (Ry(14 * math.sin(tau * t * 2 - 1.6) + 30 * self.pulse(t, 0.33, 0.1)), None)
		elif clip == "Startle":
			self.body_startle(b, t * CLIPS[clip])
		elif clip == "Flee":
			self.body_flee(b, t)
		elif clip == "Struggle":
			self.body_struggle(b, t * CLIPS[clip])
		elif clip == "Exhausted":
			self.body_exhausted(b, t)
		return b

	# -- chase clips (keys are in frames; translations in studs, see `st`) --
	@staticmethod
	def body_startle(b, f):
		k = lambda pts: spline(f, pts)
		# Flinch with a bleat, bunch up (back hunched, legs gathered), a startled
		# bounce straight up with all four hooves tucked under the fleece, a
		# squashy landing, then a wool-shaking shiver and settle.
		rise = k([(0, 0), (2, -0.06), (4, 0.0), (7, -0.2), (9, -0.17), (11, 0.28), (13, 0.62), (15, 0.6), (17, 0.26),
			(18.5, 0.0), (20, -0.19), (22.5, 0.03), (25, -0.03), (30, 0)])
		pitch = k([(0, 0), (2, 4), (4, 3), (7, -2), (9, 1), (11, 6), (14, 1), (17, -5), (20, -2.5), (23, 1), (26, -0.3), (30, 0)])
		shake = k([(0, 0), (20, 0), (21.5, 7), (23, -7), (24.5, 6), (26, -4), (27.5, 2), (30, 0)])
		b["Hips"] = (Ry(-0.5 * shake) @ Rx(pitch), st(0, 0, rise))
		hunch = k([(0, 0), (3, 2), (7, 6), (10, 4), (13, 9), (16, 7), (19, 3), (22, 4), (25, 1), (30, 0)])
		b["Spine"] = (Ry(shake) @ Rx(hunch), None)
		b["Chest"] = (Ry(-shake) @ Rx(-1.2 * hunch), None)
		neck = k([(0, 0), (2, 13), (5, 10), (8, 5), (12, 13), (16, 8), (19, -6), (22, 6), (26, -1), (30, 0)])
		b["Neck"] = (Rz(0.8 * shake) @ Rx(neck), None)
		head = k([(0, 0), (2, 12), (6, 4), (12, 10), (16, 6), (19, -8), (23, 4), (27, 0), (30, 0)])
		b["Head"] = (Rz(1.4 * shake) @ Ry(-shake) @ Rx(head), None)
		b["Jaw"] = (Rx(k([(0, 0), (2, -4), (4, -16), (8, -12), (11, -2), (13, 0), (30, 0)])), None)
		# Ears snap up, flap through the bounce and flop on the landing.
		ear = k([(0, 0), (2, 1), (8, 0.8), (12, 1.2), (17, 0.3), (20, -0.7), (23, 0.5), (26, -0.1), (30, 0)])
		b["EarL"] = (Rz(-20 * max(ear, 0)) @ Ry(32 * ear + 12 * shake / 7), None)
		b["EarR"] = (Rz(20 * max(ear, 0)) @ Ry(-32 * ear + 12 * shake / 7), None)
		t1 = k([(0, 0), (3, -15), (8, -24), (12, -40), (15, -42), (18, -18), (21, 0), (25, -4), (30, 0)])
		b["Tail1"] = (Ry(2.5 * shake) @ Rx(t1), None)
		b["Tail2"] = (Ry(2 * shake) @ Rx(k([(0, 0), (10, -10), (14, -20), (18, 10), (22, 8), (30, 0)])), None)
		b["Tail3"] = (Rx(k([(0, 0), (11, 10), (15, -15), (19, 12), (23, 6), (30, 0)])), None)

	@staticmethod
	def body_flee(b, t):
		tau = 2 * math.pi
		# Body pitch: nose up while the hinds push, nose down while the fronts push.
		b["Hips"] = (Rx(8 * math.cos(tau * (t - 0.28))), st(0, 0, -0.16 + 0.11 * math.cos(tau * (t - 0.88))))
		# The woolly back rounds in the gathered phase and stretches in the extended one.
		b["Spine"] = (Rx(-4.5 * math.cos(tau * (t - 0.12))), None)
		b["Chest"] = (Rx(-4 * math.cos(tau * (t - 0.18))), None)
		b["Neck"] = (Rx(-20 - 7 * math.cos(tau * (t - 0.22))), None)
		b["Head"] = (Rx(12 + 5 * math.cos(tau * (t - 0.35))), None)
		b["Jaw"] = (Rx(-5 - 3 * math.cos(tau * (t - 0.4))), None)
		# Ears pinned back, flat against the head.
		flap = 4 * math.sin(tau * t * 2)
		b["EarL"] = (Rz(58 + flap) @ Ry(-14), None)
		b["EarR"] = (Rz(-58 - flap) @ Ry(14), None)
		# Tail lifted and bouncing.
		b["Tail1"] = (Rx(-26 - 10 * math.cos(tau * (t - 0.2))) @ Ry(6 * math.sin(tau * t)), None)
		b["Tail2"] = (Rx(-10 - 12 * math.cos(tau * (t - 0.38))), None)
		b["Tail3"] = (Rx(-6 - 14 * math.cos(tau * (t - 0.55))), None)

	@staticmethod
	def body_struggle(b, f):
		n = CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		# Plunge forward, buck and twist sideways (rump up, hinds kick out), drop,
		# a little front hop; the head swings hard from side to side, bleating.
		pitch = k([(0, 1), (4, -3), (8, -13), (11, -15), (14, -6), (16, 0), (18, 6), (20, 5), (22, 2)])
		rise = k([(0, 0), (4, -0.08), (8, 0.3), (11, 0.36), (14, 0.06), (16, -0.07), (18, 0.0), (20, 0.02), (22, -0.02)])
		roll = k([(0, 0), (6, -7), (11, 8), (15, 3), (19, -8), (22, -3)])
		yaw = k([(0, -3), (6, -9), (12, 8), (18, 9), (22, -1)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (5, -2), (10, -6), (14, -2), (18, 4), (22, 1)])
		b["Spine"] = (Rz(-0.6 * yaw) @ Rx(arch), None)
		b["Chest"] = (Rz(-0.6 * yaw) @ Rx(arch), None)
		side = k([(0, -12), (6, -30), (11, 8), (17, 32), (21, 10)])
		side2 = k([(0, -4), (8, -24), (13, 12), (19, 26), (23, 2)])
		nod = k([(0, 0), (5, 8), (9, -20), (12, -14), (17, 18), (20, 8)])
		hnod = k([(0, 0), (6, 6), (10, -10), (13, -12), (18, 16), (21, 6)])
		b["Neck"] = (Rz(side) @ Rx(nod), None)
		b["Head"] = (Rz(side2) @ Ry(-0.5 * side2) @ Rx(hnod), None)
		b["Jaw"] = (Rx(k([(0, -2), (8, -1), (11, -18), (15, -4), (18, -14), (21, -2)])), None)
		flap = k([(0, 0), (6, 12), (11, -14), (17, 14), (21, -6)])
		b["EarL"] = (Rz(45 + flap) @ Ry(-10 + flap), None)
		b["EarR"] = (Rz(-45 + flap) @ Ry(10 + flap), None)
		t1 = k([(0, -14), (6, -22), (10, -40), (13, -44), (17, -22), (21, -12)])
		sw = k([(0, 10), (6, -20), (12, 22), (18, -25), (22, 5)])
		b["Tail1"] = (Ry(sw) @ Rx(t1), None)
		b["Tail2"] = (Ry(k([(0, 14), (8, -16), (14, 20), (20, -18)])) @ Rx(k([(0, -8), (10, -20), (14, 8), (20, -12)])), None)
		b["Tail3"] = (Ry(k([(0, 16), (9, -20), (15, 22), (21, -20)])) @ Rx(k([(0, -5), (11, -20), (15, 15), (21, -8)])), None)

	def body_exhausted(self, b, t):
		tau = 2 * math.pi
		th = tau * t * 4  # 4 deep breaths per loop
		br = math.sin(th) + 0.25 * math.sin(2 * th)  # quick in, long out
		shift = math.sin(tau * t)
		b["Hips"] = (Rz(1.5 * math.sin(tau * t + 0.5)) @ Ry(2.0 * shift) @ Rx(-1.5 + 0.5 * br),
			st(0, 0.07 * shift, -0.1 + 0.025 * br))
		b["Spine"] = (Rx(-1.0 + 1.6 * br), st(0, 0, 0.05 * br))
		b["Chest"] = (Rx(1.4 * br), st(0, 0, 0.04 * br))
		lag = math.sin(th - 0.7)
		b["Neck"] = (Rz(5 * math.sin(tau * t - 0.4)) @ Rx(-34 + 3.5 * lag), None)
		b["Head"] = (Rz(4 * math.sin(tau * t - 1.0)) @ Ry(3 * shift) @ Rx(-14 + 3 * math.sin(th - 1.2)), None)
		b["Jaw"] = (Rx(-8 - 6 * (0.5 + 0.5 * math.sin(th - 0.4))), None)
		flick = self.pulse(t, 0.62, 0.05)
		b["EarL"] = (Rz(18) @ Ry(-30 + 3 * br), None)
		b["EarR"] = (Rz(-18 - 25 * flick) @ Ry(30 - 3 * br + 20 * flick), None)
		swish = self.pulse(t, 0.3, 0.1)
		b["Tail1"] = (Ry(3 * shift + 14 * swish), None)
		b["Tail2"] = (Ry(4 * math.sin(tau * t - 0.6) + 16 * self.pulse(t, 0.33, 0.1)), None)
		b["Tail3"] = (Ry(5 * math.sin(tau * t - 1.2) + 18 * self.pulse(t, 0.36, 0.1)), None)

	@staticmethod
	def pulse(t, c, w):
		"""Smooth periodic bump centred at c with half-width w (loops at 1)."""
		d = (t - c + 0.5) % 1.0 - 0.5
		if abs(d) >= w:
			return 0.0
		return 0.5 * (1 + math.cos(math.pi * d / w))

	def body_basis(self, clip, t):
		basis = {}
		for name, (R, tr) in self.body(clip, t).items():
			# Translations are authored in design units.
			basis[name] = self.rig.basis_from_axes(name, R, None if tr is None else tr * SCALE)
		return basis

	# -- legs --
	def shoulder(self, P, leg):
		return self.rig.frame0(P, leg["up"]).translation

	standing = False  # posing a clip in which it stands still

	def stance(self, P, leg, key, g):
		"""Planted hoof with its centre at ground y = g. Returns (F, theta, shift)."""
		S = self.shoulder(P, leg)
		lim = 0.995 * self.reach[key]
		F0 = Vector((g + (leg["fet"][0] - leg["g"]), leg["fet"][1]))  # (y, z)
		s2 = Vector((S.y, S.z))
		if (F0 - s2).length <= lim:
			return F0, 0.0, Vector((0, 0))
		if self.standing and (F0 - s2).length <= lim + SHIFT_MAX:
			# Standing still, the shoulder gives a little instead: the hoof must not tip up with every breath.
			return F0, 0.0, (F0 - s2).normalized() * ((F0 - s2).length - lim)
		ahead = g > S.y
		piv = Vector((g + (HEEL if ahead else TOE), 0.0))
		sign = 1.0 if ahead else -1.0
		maxang = math.radians(35)

		def F(th):
			return piv + rot2(F0 - piv, th)
		lo_, hi_ = 0.0, maxang
		if (F(sign * hi_) - s2).length > lim:
			th = sign * hi_
		else:
			for _ in range(30):
				mid = 0.5 * (lo_ + hi_)
				if (F(sign * mid) - s2).length > lim:
					lo_ = mid
				else:
					hi_ = mid
			th = sign * hi_
		Fp = F(th)
		d = (Fp - s2).length
		shift = Vector((0, 0))
		if d > lim:
			shift = (Fp - s2).normalized() * min(d - lim, SHIFT_MAX)
		return Fp, th, shift

	def solve_leg(self, basis, P, leg, key, F, theta):
		rig = self.rig
		up, lo, ho = leg["up"], leg["lo"], leg["ho"]
		# Optional shoulder slide toward the target (scapula/hip motion).
		M0 = rig.frame0(P, up)
		S = M0.translation
		s2 = Vector((S.y, S.z))
		lim = 0.995 * self.reach[key]
		d = (F - s2).length
		shift3 = Vector((0, 0, 0))
		if d > lim:
			sh = (F - s2).normalized() * min(d - lim, SHIFT_MAX)
			shift3 = Vector((0, sh.x, sh.y))
		S = S + shift3
		s2 = Vector((S.y, S.z))
		L1, L2 = rig.length[up], rig.length[lo]
		dv = F - s2
		d = min(dv.length, L1 + L2 - 1e-4)
		a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		phi = math.atan2(dv.y, dv.x)
		cands = [s2 + L1 * Vector((math.cos(phi + a), math.sin(phi + a))), s2 + L1 * Vector((math.cos(phi - a), math.sin(phi - a)))]
		# Front knees bulge forward (lower leg folds back), hocks bulge back.
		if leg["fb"] == "F":
			K = max(cands, key=lambda k: k.x)
		else:
			K = min(cands, key=lambda k: k.x)
		x = S.x
		K3 = Vector((x, K.x, K.y))
		F3 = Vector((x, F.x, F.y))
		# Upper.
		r3 = M0.to_3x3()
		y0 = r3 @ Vector((0, 1, 0))
		q = y0.rotation_difference((K3 - S).normalized())
		Bu = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		Bu.translation = r3.inverted() @ shift3
		basis[up] = Bu
		P[up] = M0 @ Bu
		# Lower.
		M1 = rig.frame0(P, lo)
		r3 = M1.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((F3 - M1.translation).normalized())
		Bl = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		basis[lo] = Bl
		P[lo] = M1 @ Bl
		# Hoof: rest direction in armature space rotated by theta about X.
		M2 = rig.frame0(P, ho)
		r3 = M2.to_3x3()
		rest_dir = (rig.rest[ho].to_3x3() @ Vector((0, 1, 0)))
		want = Matrix.Rotation(theta, 3, "X") @ rest_dir
		q = (r3 @ Vector((0, 1, 0))).rotation_difference(want)
		# Keep the hoof's roll matching the rest frame (rotation about X only).
		Bh = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		basis[ho] = Bh
		P[ho] = M2 @ Bh

	def pose(self, clip, f):
		self.standing = clip in ("Idle", "Exhausted")
		n = CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in ONESHOT else (f % n) / n
		basis = self.body_basis(clip, t)
		P = self.rig.fk(basis)
		gait = GAITS.get(clip)
		for key, leg in LEGS.items():
			if gait is not None:
				F, th = self.gait_target(clip, gait, key, leg, t, P)
			elif clip in ("Startle", "Struggle"):
				F, th = self.air_target(clip, t * n, key, leg, P)
			else:
				F, th, _ = self.stance(P, leg, key, leg["g"])
			self.solve_leg(basis, P, leg, key, F, th)
		return basis

	def air_target(self, clip, f, key, leg, P):
		"""A hoof that stays planted until the body carries it off the ground.

		The airborne target is the rest fetlock carried rigidly by the posed
		Chest / Hips (stiff legs), plus a clip-specific offset (kick, tuck).
		While the carried target is below the planted one the hoof stays put, so
		it never slides; the lift-off and touch-down blend over the first 0.25
		studs of height."""
		fb = leg["fb"]
		if clip == "Startle":
			k = lambda pts: spline(f, pts)
			# Hooves bunch together under the fleece in the air.
			air = k([(0, 0), (9, 0), (11.5, 1), (15.5, 1), (18.5, 0), (30, 0)])
			dy = (-0.2 if fb == "F" else 0.18) * air
			dz = 0.1 * air
			th_air = math.radians(-35 if fb == "F" else 25) * air
		else:  # Struggle
			n = CLIPS[clip]
			k = lambda pts: spline(f, pts, n)
			if fb == "B":
				lag = 0.6 if key == "BR" else 0.0  # the two hinds fire a hair apart
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				# Tuck forward (wind-up), fire back and up, snap back under.
				dy = kk([(0, 0), (5, 0), (7.5, 0.2), (9.5, -0.35), (11, -0.85), (12.5, -0.7), (14.5, -0.1), (16, 0), (22, 0)])
				dz = kk([(0, 0), (5, 0), (7.5, 0.18), (9.5, 0.25), (11, 0.38), (12.5, 0.3), (14.5, 0.04), (16, 0), (22, 0)])
				th_air = math.radians(kk([(0, 0), (5, 0), (7.5, -70), (9.5, -30), (11, 25), (12.5, 15), (14.5, -10), (16, 0), (22, 0)]))
			else:
				lag = 0.7 if key == "FR" else 0.0
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				dy = kk([(0, 0), (15, 0), (17, 0.08), (19, 0.14), (21, 0.02), (22, 0)])
				dz = kk([(0, 0), (15, 0), (17, 0.18), (19, 0.22), (21, 0.02), (22, 0)])
				th_air = math.radians(kk([(0, 0), (15, 0), (17, -55), (19, -70), (21, -10), (22, 0)]))
		Fp, thp, _ = self.stance(P, leg, key, leg["g"])
		par = leg["parent"]
		M = P[par] @ self.rig.rest[par].inverted()
		Fb = M @ Vector((leg["x"], leg["fet"][0], leg["fet"][1]))
		Fc = Vector((Fb.y + dy, Fb.z + dz))
		h = Fc.y - Fp.y
		if h <= 0:
			return Fp, thp
		w = ease(min(1.0, h / 0.18))
		F = Vector((Fp.x + (Fc.x - Fp.x) * w, Fc.y))
		return F, thp + (th_air - thp) * w

	def gait_target(self, clip, g, key, leg, t, P):
		duty, E = g["duty"], g["exc"]
		u = (t - g["phase"][key]) % 1.0
		if u < duty:
			s = u / duty
			gy = leg["g"] + E / 2 - E * s
			F, th, _ = self.stance(P, leg, key, gy)
			return F, th
		s = (u - duty) / (1 - duty)
		# Stance solutions at lift-off and touch-down (body pose at those times).
		t_lift = (t - (u - duty)) % 1.0
		t_touch = (t + (1 - u)) % 1.0
		Pl = self.rig.fk(self.body_basis(clip, t_lift))
		Pt = self.rig.fk(self.body_basis(clip, t_touch))
		F1, th1, _ = self.stance(Pl, leg, key, leg["g"] - E / 2)
		F0, th0, _ = self.stance(Pt, leg, key, leg["g"] + E / 2)
		e = ease(s)
		F = F1.lerp(F0, e)
		F.y += g["lift"] * math.sin(math.pi * s) ** 0.9 * (1.0 if leg["fb"] == "F" else 0.85)
		# Pull the hoof slightly under the body mid-swing (tucked).
		th = th1 + (th0 - th1) * e - math.radians(g["flex"]) * math.sin(math.pi * min(1.0, s * 1.15)) ** 1.2
		return F, th

	def make_action(self, clip):
		arm = self.rig.arm
		if clip == lidkit.SQUINT:
			return LIDS.make_action(arm, iter_fcurves)
		act = bpy.data.actions.new(clip)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		n = CLIPS[clip]
		prevq = {}
		for f in range(n + 1):
			basis = self.pose(clip, f)
			for pb in arm.pose.bones:
				if lidkit.mark_lid_skip(pb.name, clip):
					continue  # the lids stay at rest (open) in the body clips
				B = basis.get(pb.name, Matrix.Identity(4))
				loc, q, _ = B.decompose()
				if pb.name in prevq and prevq[pb.name].dot(q) < 0:
					q = -q
				prevq[pb.name] = q
				pb.rotation_quaternion = q
				pb.location = loc
				pb.scale = (1, 1, 1)
				pb.keyframe_insert("rotation_quaternion", frame=f)
				pb.keyframe_insert("location", frame=f)
		act.use_frame_range = True
		act.frame_start = 0
		act.frame_end = n
		for fc in iter_fcurves(act):
			for kp in fc.keyframe_points:
				kp.interpolation = "LINEAR"
		return act


def iter_fcurves(act):
	if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
		yield from act.fcurves
		return
	for layer in act.layers:
		for strip in layer.strips:
			for cb in strip.channelbags:
				yield from cb.fcurves


# ---------------------------------------------------------------------------
# Build / export
# ---------------------------------------------------------------------------

def build_lids(parts, ob):
	global LIDS, LID_RASTER
	fp = feature_points(parts)
	eyes = {s: (warp(fp["eye" + s]), np.asarray(EYE_RADII) * SCALE) for s in SIDES}
	LIDS = lidkit.LidSet(ob, eyes, LID_CFG)
	LIDS.build(ob)
	return LIDS


def build_all():
	global LID_RASTER
	clear_scene()
	parts = build_parts()
	ob = build_mesh(parts)
	build_lids(parts, ob)
	unwrap(ob)
	raster = rasterize(ob, TEX)
	LID_RASTER = LIDS.raster(ob, TEX)
	tex_paths = {v: make_texture(parts, ob, v, raster) for v in VARIANTS}
	mat = make_material(tex_paths[VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = build_armature()
	LIDS.add_bones(arm)
	skin(parts, ob, arm)
	LIDS.skin(ob)
	rig = Rig(arm)
	anim = Animator(rig)
	return parts, ob, arm, mat, anim, tex_paths


def export(path, arm, ob):
	bpy.ops.object.select_all(action="DESELECT")
	arm.select_set(True)
	ob.select_set(True)
	bpy.context.view_layer.objects.active = arm
	os.makedirs(os.path.dirname(path), exist_ok=True)
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", use_selection=True, export_yup=True,
		export_apply=False, export_skins=True, export_animations=True,
		export_animation_mode="ACTIONS", export_force_sampling=True,
		export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO",
		export_normals=True, export_texcoords=True,
		# Only the bones an action keys get channels (the lid bones are in Squint only,
		# and Squint has nothing but the lid bones).
		export_optimize_animation_keep_anim_armature=False,
	)
	return path


def remove_actions():
	for a in list(bpy.data.actions):
		bpy.data.actions.remove(a)


def export_all(ob, arm, mat, anim, tex_paths):
	paths = []
	# Clip files: first variant's texture, exactly one action each.
	set_variant_image(mat, tex_paths[VARIANTS[0]])
	for clip in CLIPS:
		remove_actions()
		anim.make_action(clip)
		paths.append(export(os.path.join(OUT_CLIPS, f"{SPECIES}_{clip}.glb"), arm, ob))
	remove_actions()
	for clip in CLIPS:
		anim.make_action(clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	for v in VARIANTS:
		set_variant_image(mat, tex_paths[v])
		paths.append(export(os.path.join(OUT_ANIMALS, f"{SPECIES}_{v}.glb"), arm, ob))
	return paths


# ---------------------------------------------------------------------------
# Checks (re-import every file)
# ---------------------------------------------------------------------------

def find_action(name):
	for a in bpy.data.actions:
		if a.name == name or a.name.startswith(name + "_") or a.name.split("|")[0] == name:
			return a
	return None


def assign(arm, act):
	ad = arm.animation_data or arm.animation_data_create()
	ad.action = act
	if hasattr(ad, "action_slot") and act.slots and ad.action_slot is None:
		ad.action_slot = act.slots[0]


def eval_verts(ob):
	dg = bpy.context.evaluated_depsgraph_get()
	ev = ob.evaluated_get(dg)
	me = ev.to_mesh()
	co = np.array([(ev.matrix_world @ v.co)[:] for v in me.vertices])
	ev.to_mesh_clear()
	return co


def verify(paths, speeds):
	rows = []
	errors = []
	lid_info = LIDS.info()
	for path in paths:
		clear_scene()
		bpy.ops.import_scene.gltf(filepath=path)
		name = os.path.splitext(os.path.basename(path))[0]
		arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
		meshes = [o for o in bpy.context.scene.collection.objects if o.type == "MESH"]
		if len(arms) != 1 or len(meshes) != 1:
			errors.append(f"{name}: expected 1 armature + 1 mesh, got {len(arms)} / {len(meshes)}")
			continue
		arm, ob = arms[0], meshes[0]
		bones = [b.name for b in arm.data.bones]
		for b in REQUIRED_BONES:
			if b not in bones:
				errors.append(f"{name}: missing bone {b}")
		ob.data.calc_loop_triangles()
		tris = len(ob.data.loop_triangles)
		acts = {a.name: (int(a.frame_range[0]), int(a.frame_range[1])) for a in bpy.data.actions}
		is_clip = os.path.basename(os.path.dirname(path)) == "Clips"
		want = [name.split("_", 1)[1]] if is_clip else list(CLIPS)
		for w in want:
			if not find_action(w):
				errors.append(f"{name}: missing action {w}")
		if is_clip and len(acts) != 1:
			errors.append(f"{name}: expected exactly one action, got {list(acts)}")
		lidkit.check_file(name, arm, list(bpy.data.actions), not is_clip, iter_fcurves, errors)
		# Rest pose.
		ad = arm.animation_data
		if ad:
			ad.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		bpy.context.view_layer.update()
		co = eval_verts(ob)
		minz = co[:, 2].min()
		size = co.max(0) - co.min(0)
		if abs(minz) > 0.02:
			errors.append(f"{name}: rest min z {minz:.3f}")
		kb = os.path.getsize(path) / 1024
		if kb > 1536:
			errors.append(f"{name}: {kb:.0f} KB > 1.5 MB")
		if not 1200 <= tris <= 4500:
			errors.append(f"{name}: {tris} triangles (want 1,200..4,500)")
		# Size limits (studs): R15 player is ~5.2 tall; sheep ~3.0 at the back, ~4.3 long.
		if not (3.9 <= size[1] <= 4.7 and 2.8 <= size[2] <= 3.3 and 1.6 <= size[0] <= 2.4):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside the expected range")
		ngroups = len(ob.vertex_groups)
		rows.append((name, tris, len(bones), ngroups, " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb))
		# Hoof checks on the variant files (Walk and Run), plus graze muzzle height.
		if name == f"{SPECIES}_{VARIANTS[0]}":
			gait_checks(arm, ob, speeds, errors)
			lidkit.check_geometry(name, arm, ob, lid_info, find_action, assign, BODY_CLIPS, errors)
	print()
	print(f"{'file':18} {'tris':>5} {'bones':>5} {'vgrp':>4} {'minZ':>6} {'size (x,y,z) Blender':>22} {'KB':>6}  actions")
	for r in rows:
		print(f"{r[0]:18} {r[1]:5d} {r[2]:5d} {r[3]:4d} {r[5]:6.3f} {r[6][0]:6.2f} {r[6][1]:6.2f} {r[6][2]:6.2f}  {r[7]:6.0f}  {r[4]}")
	if errors:
		print("\nERRORS:")
		for e in errors:
			print("  " + e)
		raise SystemExit(1)
	print("\nall checks passed")
	return rows


def gait_checks(arm, ob, speeds, errors):
	co_rest = np.array([v.co[:] for v in ob.data.vertices])
	# glTF import is Y-up converted back to Z-up, so rest positions are in Blender axes.
	hoof_ids = {}
	for key, leg in LEGS.items():
		m = (co_rest[:, 2] < 0.05) & (np.abs(co_rest[:, 0] - leg["x"]) < 0.2) & (np.abs(co_rest[:, 1] - leg["g"]) < 0.2)
		hoof_ids[key] = np.nonzero(m)[0]
	for clip in ("Walk", "Run", "Flee"):
		act = find_action(clip)
		assign(arm, act)
		n = CLIPS[clip]
		g = GAITS[clip]
		v = speeds[clip]
		lows = []
		slide = []
		prev = None
		allids = np.concatenate(list(hoof_ids.values()))
		for f in range(n + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			lows.append(co[allids, 2].min())
			c = co[allids]
			if prev is not None:
				# Sole points on the ground in both frames must move back at the ground speed.
				both = (c[:, 2] < 0.004) & (prev[:, 2] < 0.004)
				if both.any():
					slide.append(np.abs((c[both, 1] - prev[both, 1]) + v / FPS).max())
			prev = c
		slide = max(slide) if slide else 0.0
		lo = min(lows)
		print(f"{clip}: lowest hoof z over the loop {lo:.3f} (highest frame-min {max(lows):.3f}), max planted sole slip {slide:.4f} studs/frame, ground speed {v:.2f} studs/s")
		if clip == "Walk" and lo < -0.05:
			errors.append(f"Walk: hoof below ground ({lo:.3f})")
		if clip == "Walk" and max(lows) > 0.03:
			errors.append(f"Walk: no hoof on the ground at some frame ({max(lows):.3f})")
		if clip == "Flee" and lo < -0.1:
			errors.append(f"Flee: hoof below ground ({lo:.3f})")
	# Chase clips: nothing sinks into the ground; Startle starts and ends at the stand.
	assign(arm, find_action("Idle"))
	bpy.context.scene.frame_set(0)
	stand = eval_verts(ob)
	for clip in ("Startle", "Struggle", "Exhausted"):
		assign(arm, find_action(clip))
		lows = []
		for f in range(CLIPS[clip] + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			lows.append(co[:, 2].min())
			if clip == "Startle" and f in (0, CLIPS[clip]):
				# Same leg/body stance as Idle frame 0 (Idle adds only small head/tail motion).
				legs = np.concatenate(list(hoof_ids.values()))
				dev = np.abs(co[legs] - stand[legs]).max()
				if dev > 0.03:
					errors.append(f"Startle frame {f}: hooves not at the standing pose ({dev:.3f})")
		air = max(lows)
		print(f"{clip}: lowest vertex z over the clip {min(lows):.3f}, highest frame-min {air:.3f}")
		if min(lows) < -0.1:
			errors.append(f"{clip}: mesh below ground ({min(lows):.3f})")
		if clip == "Startle" and air < 0.3:
			errors.append(f"Startle: the jump never leaves the ground ({air:.3f})")
	# Graze: the muzzle must reach down to the grass in front of the front hooves.
	act = find_action("Graze")
	assign(arm, act)
	muzzle = unwarp(co_rest)[:, 1] > 2.15
	front_y = max(LEGS["FL"]["g"], LEGS["FR"]["g"])
	mz, my = [], []
	for f in range(0, CLIPS["Graze"] + 1, 8):
		bpy.context.scene.frame_set(f)
		co = eval_verts(ob)
		head = co[muzzle]
		mz.append(head[:, 2].min())
		my.append(head[:, 1].mean())
	print(f"Graze: muzzle lowest z {min(mz):.3f}..{max(mz):.3f}, muzzle centre y {min(my):.2f}..{max(my):.2f} "
		f"(front hooves at y {front_y:.2f})")
	if max(mz) > 0.2:
		errors.append(f"Graze: muzzle does not reach the grass (lowest z up to {max(mz):.2f})")
	if min(my) < front_y + 0.2:
		errors.append(f"Graze: muzzle not in front of the front hooves (y {min(my):.2f} vs {front_y:.2f})")


# ---------------------------------------------------------------------------
# Previews (Cycles, low samples; this machine has no GPU for EEVEE)
# ---------------------------------------------------------------------------

def setup_render(res, samples=12):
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
	nt = world.node_tree
	bg = nt.nodes["Background"]
	tc = nt.nodes.new("ShaderNodeTexCoord")
	sep = nt.nodes.new("ShaderNodeSeparateXYZ")
	ramp = nt.nodes.new("ShaderNodeValToRGB")
	nt.links.new(tc.outputs["Generated"], sep.inputs[0])
	nt.links.new(sep.outputs["Z"], ramp.inputs[0])
	ramp.color_ramp.elements[0].position = 0.5
	ramp.color_ramp.elements[0].color = (0.5, 0.72, 1.0, 1)
	ramp.color_ramp.elements[1].position = 0.7
	ramp.color_ramp.elements[1].color = (0.12, 0.38, 0.9, 1)
	nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
	bg.inputs["Strength"].default_value = 1.6
	bg2 = nt.nodes.new("ShaderNodeBackground")
	nt.links.new(ramp.outputs["Color"], bg2.inputs["Color"])
	bg2.inputs["Strength"].default_value = 0.9
	lp = nt.nodes.new("ShaderNodeLightPath")
	mixs = nt.nodes.new("ShaderNodeMixShader")
	nt.links.new(lp.outputs["Is Camera Ray"], mixs.inputs["Fac"])
	nt.links.new(bg.outputs["Background"], mixs.inputs[1])
	nt.links.new(bg2.outputs["Background"], mixs.inputs[2])
	nt.links.new(mixs.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])
	sc.world = world
	sun_d = bpy.data.lights.new("Sun", "SUN")
	sun_d.energy = 3.6
	sun_d.angle = math.radians(12)
	sun_d.color = (1.0, 0.96, 0.88)
	sun = bpy.data.objects.new("Sun", sun_d)
	sun.rotation_euler = (math.radians(50), 0, math.radians(35))
	sc.collection.objects.link(sun)
	gme = bpy.data.meshes.new("Ground")
	s = 400
	gme.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
	g = bpy.data.objects.new("Ground", gme)
	sc.collection.objects.link(g)
	gm = bpy.data.materials.new("Ground")
	gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.45, 0.07, 1)
	gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
	gme.materials.append(gm)


def camera(loc, target, lens=50, ortho=None):
	sc = bpy.context.scene
	cd = bpy.data.cameras.new("Cam")
	cd.lens = lens
	if ortho:
		cd.type = "ORTHO"
		cd.ortho_scale = ortho
	cam = bpy.data.objects.new("Cam", cd)
	sc.collection.objects.link(cam)
	cam.location = loc
	cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	return cam


def render(path):
	bpy.context.scene.render.filepath = path
	bpy.ops.render.render(write_still=True)


def variant_copy(ob, arm, tex_path, name):
	"""A posable copy (armature + body) with its own material."""
	a2 = arm.copy()
	a2.data = arm.data
	a2.animation_data_clear()
	bpy.context.scene.collection.objects.link(a2)
	a2.hide_render = False
	b2 = ob.copy()
	b2.hide_render = False
	b2.data = ob.data.copy()
	b2.parent = a2
	b2.modifiers["Armature"].object = a2
	bpy.context.scene.collection.objects.link(b2)
	m = ob.data.materials[0].copy()
	m.node_tree.nodes["Tex"].image = bpy.data.images.load(tex_path, check_existing=True)
	b2.data.materials[0] = m
	return a2, b2


def apply_basis(arm, basis):
	for pb in arm.pose.bones:
		pb.matrix_basis = basis.get(pb.name, Matrix.Identity(4))


def capsule_player(x, y):
	"""A plain 5.2-stud capsule standing in for a Roblox R15 player (preview only)."""
	me = bpy.data.meshes.new("Player")
	ob = bpy.data.objects.new("Player", me)
	bpy.context.scene.collection.objects.link(ob)
	r, h = 0.85, 5.2
	verts, faces = [], []
	rings, seg = 24, 32
	for i in range(rings + 1):
		a = math.pi * i / rings  # 0 at top
		zc = (h - r) if a < math.pi / 2 else r
		for j in range(seg):
			b = 2 * math.pi * j / seg
			verts.append((r * math.sin(a) * math.cos(b), r * math.sin(a) * math.sin(b), zc + r * math.cos(a)))
	for i in range(rings):
		for j in range(seg):
			k = (j + 1) % seg
			faces.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k))
	me.from_pydata(verts, [], faces)
	me.shade_smooth()
	m = bpy.data.materials.new("PlayerMat")
	m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.95, 0.75, 0.2, 1)
	me.materials.append(m)
	ob.location = (x, y, 0)
	return ob


def grid_tiles(tiles, w, h, cols, out_path):
	rows = (len(tiles) + cols - 1) // cols
	sheet = np.ones((rows * h, cols * w, 4), np.float32)
	for i, p in enumerate(tiles):
		im = bpy.data.images.load(p)
		px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
		r, c = divmod(i, cols)
		sheet[(rows - 1 - r) * h:(rows - r) * h, c * w:(c + 1) * w] = px
		bpy.data.images.remove(im)
	for c in range(1, cols):
		sheet[:, c * w - 1:c * w + 1] = 1
	for r in range(1, rows):
		sheet[r * h - 1:r * h + 1, :] = 1
	out = bpy.data.images.new("sheet", cols * w, rows * h, alpha=False)
	out.pixels.foreach_set(sheet.ravel())
	out.filepath_raw = out_path
	out.file_format = "PNG"
	out.save()
	bpy.data.images.remove(out)


def previews(ob, arm, anim, tex_paths, extra=False):
	os.makedirs(OUT_PREV, exist_ok=True)
	sc = bpy.context.scene
	sp = SPECIES.lower()
	# Hide the source objects.
	for o in (ob, arm):
		o.hide_render = True
	setup_render((900, 360), 14)
	copies = []
	xs = [-4.5, -1.5, 1.5, 4.5]
	for i, v in enumerate(VARIANTS):
		a2, b2 = variant_copy(ob, arm, tex_paths[v], v)
		a2.location = (xs[i], 0, 0)
		a2.rotation_euler = (0, 0, math.radians(-130))
		apply_basis(a2, {})
		copies.append((a2, b2))
	camera((0.4, -19.5, 3.3), (0.4, 0, 1.4), lens=45)
	render(os.path.join(OUT_PREV, f"{sp}_lineup.png"))
	for a2, b2 in copies:
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	# Motion contact sheet: 4 Walk frames on top, 4 Run frames below (side view).
	tiles = []
	a2, b2 = variant_copy(ob, arm, tex_paths[VARIANTS[0]], "M")
	sc.render.resolution_x, sc.render.resolution_y = 320, 256
	camera((11.0, 0.25, 1.6), (0, 0.25, 1.45), lens=50)
	frames = [("Walk", f) for f in (0, 6, 12, 18)] + [("Run", f) for f in (0, 4, 7, 11)]
	for clip, f in frames:
		apply_basis(a2, anim.pose(clip, f))
		p = f"/tmp/{sp}_tile_{clip}_{f}.png"
		render(p)
		tiles.append(p)
	grid_tiles(tiles, 320, 256, 4, os.path.join(OUT_PREV, f"{sp}_motion.png"))
	# Graze: side and three-quarter views, two moments of the loop.
	tiles = []
	for f in (0, 48):
		apply_basis(a2, anim.pose("Graze", f))
		camera((11.0, 0.25, 1.6), (0, 0.25, 1.3), lens=50)
		p = f"/tmp/{sp}_graze_side_{f}.png"
		render(p)
		tiles.append(p)
		camera((6.5, 8.0, 2.8), (0, 0.6, 1.0), lens=50)
		p = f"/tmp/{sp}_graze_34_{f}.png"
		render(p)
		tiles.append(p)
	grid_tiles(tiles, 320, 256, 4, os.path.join(OUT_PREV, f"{sp}_graze.png"))
	# Scale shot: the animal beside a 5.2-stud capsule player (not exported).
	apply_basis(a2, {})
	player = capsule_player(0.0, 4.2)
	sc.render.resolution_x, sc.render.resolution_y = 900, 500
	camera((15.0, 1.3, 2.7), (0.0, 1.3, 2.4), lens=50)
	render(os.path.join(OUT_PREV, f"{sp}_scale.png"))
	bpy.data.objects.remove(player)
	if extra:
		# Debug renders (not committed): close-ups.
		sc.render.resolution_x, sc.render.resolution_y = 640, 480
		apply_basis(a2, {})
		camera((2.4, 4.6, 3.0), (0, 1.6, 2.2), lens=50)
		render(f"/tmp/{sp}_face.png")
		camera((-3.5, -5.5, 2.6), (0, -0.4, 1.4), lens=45)
		render(f"/tmp/{sp}_rear.png")


ACTION_FRAMES = [
	("Startle", (2, 7, 13, 20, 23), "side"),
	("Flee", (0, 3, 5, 8, 10), "side"),
	("Struggle", (5, 9, 11, 14, 18), "34"),
	("Exhausted", (0, 4, 9, 27, 54), "34"),
]


def action_sheet(ob, arm, anim, tex_paths, out=None):
	"""Contact sheet of the chase clips: one row per clip, 5 frames each."""
	sc = bpy.context.scene
	for o in (ob, arm):
		o.hide_render = True
	setup_render((360, 270), 12)
	a2, b2 = variant_copy(ob, arm, tex_paths[VARIANTS[0]], "A")
	tiles = []
	for clip, frames, view in ACTION_FRAMES:
		if view == "side":
			camera((13.0, 0.3, 2.0), (0, 0.3, 1.6), lens=42)
		else:
			camera((8.0, 9.5, 3.2), (0, 0.3, 1.4), lens=40)
		for f in frames:
			apply_basis(a2, anim.pose(clip, f))
			p = f"/tmp/{SPECIES.lower()}_act_{clip}_{f}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, 360, 270, 5, out or os.path.join(OUT_PREV, f"{SPECIES.lower()}_action.png"))
	bpy.data.objects.remove(b2)
	bpy.data.objects.remove(a2)


def chase_diag(ob, arm, anim):
	"""Lowest vertex per frame of the chase clips (Blender scene, no export)."""
	for clip in ("Startle", "Flee", "Struggle", "Exhausted"):
		lows = []
		for f in range(CLIPS[clip] + 1):
			apply_basis(arm, anim.pose(clip, f))
			bpy.context.view_layer.update()
			lows.append(eval_verts(ob)[:, 2].min())
		print(f"{clip:10s} min z per frame: " + " ".join(f"{v:+.2f}" for v in lows))
	apply_basis(arm, {})


def squint_preview():
	"""Head close-ups from the exported files: rest pose | Squint's last frame, light and dark variant."""
	def setup(res):
		clear_scene()
		setup_render(res, 12)
	head = Vector(LIDS.info()["centre"])
	lidkit.squint_preview(
		[os.path.join(OUT_ANIMALS, f"{SPECIES}_{v}.glb") for v in ("White", "Black")],
		os.path.join(OUT_PREV, f"{SPECIES.lower()}_squint.png"), setup, camera, render, grid_tiles,
		lambda acts, n: next(a for a in acts if a.name.split("|")[0].startswith(n)),
		head + Vector((0, 0.05, -0.02)), (0.9, 1.9, 0.3), lens=55)


def main():
	args = sys.argv[1:]
	parts, ob, arm, mat, anim, tex_paths = build_all()
	if "--squint" in args:
		squint_preview()
		return
	if "--action" in args:
		# Fast iteration on the chase clips: no export, only the action sheet.
		chase_diag(ob, arm, anim)
		action_sheet(ob, arm, anim, tex_paths)
		return
	me = ob.data
	me.calc_loop_triangles()
	print(f"Body: {len(me.vertices)} verts, {len(me.loop_triangles)} tris")
	speeds = {c: ground_speed(g, CLIPS[c]) for c, g in GAITS.items()}
	if "--no-export" not in args:
		paths = export_all(ob, arm, mat, anim, tex_paths)
		verify(paths, speeds)
	if "--preview" in args or "--extra" in args:
		# Re-build for the previews (verify cleared the scene).
		parts, ob, arm, mat, anim, tex_paths = build_all()
		previews(ob, arm, anim, tex_paths, extra="--extra" in args)
		# Fresh scene for the chase sheet (previews() leaves its own lights / copies behind).
		parts, ob, arm, mat, anim, tex_paths = build_all()
		action_sheet(ob, arm, anim, tex_paths)
		squint_preview()
	print(f"Ground speed: Walk {speeds['Walk']:.2f} studs/s, Run {speeds['Run']:.2f} studs/s, Flee {speeds['Flee']:.2f} studs/s")
	print("Clip lengths: " + ", ".join(f"{c} {CLIPS[c]} frames ({CLIPS[c] / FPS:.2f} s{'' if c in ONESHOT else ', loop'})" for c in CLIPS))


if __name__ == "__main__":
	main()
