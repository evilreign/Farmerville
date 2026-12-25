"""Farmerville cow generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/cow.py              # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/cow.py --preview    # ...and the lineup / motion / action previews
    /tmp/bvenv/bin/python assets/blender/cow.py --action     # chase-clip contact sheet only (no export)
    /tmp/bvenv/bin/python assets/blender/cow.py --bull [--preview]   # the Bull variant (Cow_Bull.glb) only

Bull (`--bull`): its own heavier body on the cow's exact armature (same 28
bone names and hierarchy, the rest pose uniformly 1.03x larger except the
four lid bones, which sit at the bull's own eyes) with the same
clips, so the Cow_<Clip>.glb clip files play on it (checked after export by
playing every Cow clip file on the re-imported bull). About 4.75 studs at the
crest, 7.6 long including the tail, 4.85 to the horns, deep brisket,
muscular crest over the withers and neck, big horns sweeping out and forward,
a brass nose ring, no udder, dark brown-black coat. Writes
Animals/Cow_Bull.glb (all clips), textures/Cow_Bull.png and
previews/cow_bull_*.png; it writes no clip files and leaves the four cow
variants untouched (without the flag the output is byte-identical to before).
Bull ground speeds: its own clips 2.00 / 8.36 / 12.94 studs/s (Walk / Run /
Flee, same as the cow); the shared Cow clips played on the 1.03x skeleton
give about 2.06 / 8.61 / 13.33 studs/s.

Follows assets/blender/ANIMAL_SPEC.md, except for size: the cow is built at
real size next to a Roblox R15 player (about 5.2 studs tall):
    about 4.2 studs at the back, 4.85 to the horn tips, 7.3 long (nose to
    tail; about 6.9 nose to rump), 2.4 wide.
The anatomy is authored in a compact design space and mapped to studs by
`warp` (smaller head, longer body, neck and legs, then a uniform scale).

Mesh: the cow is described as a signed distance field (rounded boxes,
ellipsoids and round cones blended with smooth-min, so every join is a soft
fillet), polygonised with surface nets, smoothed, then decimated to about
3,000 triangles in Blender. Hoof soles are cut flat at z = 0.

Texture: smart-UV unwrap (face islands enlarged so the eyes get more texels),
then every texel is painted from its 3D rest position and normal: soft base
coat with a light-top / darker-belly wash, variant patterns (Holstein patches,
Jersey shading, Highland strokes, Galloway belt), pink muzzle, eyes with a
highlight, ivory horns, dark hooves, pink udder and inner ears. No noise.

Rig: the shared 23-bone quadruped armature plus `Jaw` (child of Head), used
for chewing, and four eyelid bones under Head: `LidL` / `LidR` (upper lids)
and `LidLowL` / `LidLowR` (lower lids), 28 bones in all. Weights come from the same SDF parts (each part
knows its bone or bone gradient), blended softly where parts meet.

Clips (24 fps, first frame == last frame, in place):
    Idle   frames 0..72   breathing, look around, ear flicks, tail swish
    Walk   frames 0..24   four-beat lateral walk (LH, LF, RH, RF)
    Run    frames 0..14   lumbering right-lead canter with a short suspension
    Graze  frames 0..96   head down at the grass, chewing, tail swish
  Chase clips (action-movie timing: anticipation, overshoot, follow-through):
    Startle   frames 0..29 (1.21 s, NOT looped; starts and ends at the stand)
              flinch, crouch, stiff-legged hop with all four hooves ~0.8 studs
              up, head toss with the mouth open, tail flicked straight up,
              front-first landing, squash, rebound and a head shake
    Flee      frames 0..12 (0.5 s)  flat-out rotary gallop with a gathered
              suspension: longer stride than Run, head forward and low, ears
              pinned back, tail up and streaming, big pitch and spine flex
    Struggle  frames 0..24 (1 s)    load the front, buck (rump up), both hinds
              kick out behind, drop, small front hop; head thrashes side to side
    Exhausted frames 0..72 (3 s)    head hanging low, 4 heavy breaths (back
              and barrel heave, panting mouth), slow fore-aft weight shift
  Stand-off clip (the chase opens on an extreme close-up of the face):
    Squint    frames 0..48 (2 s, NOT looped) keys only the four lid bones:
              frames 0..30 the lids ease shut into a hard, angry squint (upper
              lids cover about 60-65% of each eye, nose-side corner lower; the
              lower lids rise a little), frames 30..48 hold it still (the game
              freezes on the last frame). No other clip keys the lid bones.
Eyelids: an upper and a lower lid per eye in the Body mesh (closed shells,
312 triangles in all, columns closer toward the corners for a smooth outline, a light coat / skin tone (LID_TONE)
with a dark lash line), tucked under the skin above and
below the painted eye at rest (LID_SINK) and shaped to hug the eye when shut; see add_lids(). Each export is post-processed
(prune_lid_channels) because the glTF exporter samples every bone in every
action: the lid channels are kept only in Squint, and Squint keeps only them.
`--squint` renders only previews/<species>_squint.png (rest | Squint end).
Legs are solved with 2-bone IK every frame so planted hooves do not slide:
the hoof pivots on its heel/toe at the ends of the stance. In Startle and
Struggle a hoof stays planted until the body carries it off the ground
(`Animator.air_target`), then follows the body stiffly plus a kick / tuck.
`--action` renders only the chase contact sheet (previews/cow_action.png).

Ground speeds (studs per second at normal playback):
    Walk   2.00 studs/s   (24-frame loop, 1.30 stud hoof excursion, duty 0.65)
    Run    8.36 studs/s   (14-frame loop, 1.95 stud hoof excursion, duty 0.40)
    Flee  12.94 studs/s   (12-frame loop, 2.20 stud hoof excursion, duty 0.34)
Planted sole points slip at most ~0.008 studs/frame in Walk (only on the
frames where a hoof pivots on its heel/toe; ~0.018 in Run); the lowest hoof
vertex dips to about -0.05 (Walk) / -0.09 (Run) when a hoof rolls over its
rounded heel/toe.

Graze: the neck reaches forward and down; the muzzle touches the grass about
1.1 to 1.5 studs in front of the front hooves (checked after export).

Orientation: the cow looks along +Y in Blender (= -Z, Roblox forward, after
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIMALS = os.path.join(ROOT, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIMALS, "Clips")
OUT_TEX = os.path.join(ROOT, "textures")
OUT_PREV = os.path.join(ROOT, "previews")

SPECIES = "Cow"
# `--bull` builds the Bull variant instead: its own heavier body and texture on
# the same 28-bone armature (same names, hierarchy and rest pose, uniformly
# BULL_K larger), with the same procedural clips. The four cow variants are
# not affected by the flag.
BULL = "--bull" in sys.argv
BULL_K = 1.03
VARIANTS = ["Bull"] if BULL else ["Holstein", "Brown", "Highland", "Belted"]
SQUINT_PREVIEW = ["Bull"] if BULL else ["Holstein", "Belted"]  # one light, one dark
PREFIX = "cow_bull" if BULL else "cow"  # preview file names
FPS = 24
TEX = 512
VOXEL = 0.02
TARGET_TRIS = 3000

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]
CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 29, "Flee": 12, "Struggle": 24, "Exhausted": 72, "Squint": 48}
# Not looped: Startle (frame 0 and the last frame are both the neutral stand) and
# Squint (the lids close over frames 0..30, then hold; the game freezes on the last frame).
ONESHOT = {"Startle", "Squint"}

# Gait parameters (excursion = how far a planted hoof travels under the body).
# exc / lift are in studs (final size).
WALK = dict(duty=0.65, exc=1.30, lift=0.34, flex=50, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75})
GRAZE = dict(spine=-2.5, chest=-7.0, chest_z=-0.05, neck=-60, neck_fwd=0.06, head=-15, stretch=0.2)
RUN = dict(duty=0.40, exc=1.95, lift=0.58, flex=75, phase={"BL": 0.0, "BR": 0.20, "FL": 0.26, "FR": 0.46})
# Flee: rotary gallop with a long gathered suspension after the front pair.
FLEE = dict(duty=0.34, exc=2.2, lift=0.8, flex=100, phase={"BL": 0.0, "BR": 0.10, "FL": 0.38, "FR": 0.48})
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


def sd_hoof(P, c):
	"""Rounded, slightly oval cylinder, a little wider at the sole."""
	q = P - np.asarray(c)
	h = 0.13
	widen = 1.0 + 0.12 * np.clip((0.0 - q[:, 2]) / h, -1, 1)
	rxy = np.sqrt((q[:, 0] / 0.95) ** 2 + (q[:, 1] / 1.08) ** 2) / widen
	rr = 0.06
	dx = rxy - (0.155 - rr)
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
# All anatomy, paint and weight numbers below are authored in a compact
# "design" space (a 2.2-high toy cow). `warp` maps design points to the final
# model: a smaller head (scaled about the Head joint), a longer body and neck,
# longer legs (the leg between the fetlock and the belly is stretched), then a
# uniform scale to Roblox size. Everything that is evaluated on the final mesh
# (SDF, paint, weights) is evaluated at `unwarp(P)`, so the cow keeps its
# look; bones are placed with `warp`. All warps are smooth and monotone.
# ---------------------------------------------------------------------------

SCALE = 1.72 * (BULL_K if BULL else 1.0)  # uniform design -> studs
HEAD_S = 0.88  # head size relative to the design
HEAD_C = np.array([0.0, 1.38, 2.0])  # head pivot (Head bone head, design)
BODY_SY = 1.14  # body length stretch
NECK_DY = 0.26  # extra neck length (design units), blended in over y 0.7..1.4
LEG_DZ = 0.24  # extra leg length (design units), blended in over z 0.22..0.8


def _ss(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def _head_k(y):
	return 1.0 - (1.0 - HEAD_S) * _ss(1.15, 1.5, y)


def warp(P):
	"""Design -> final (studs). P (N, 3) or (3,)."""
	P = np.asarray(P, float)
	one = P.ndim == 1
	P = np.atleast_2d(P).copy()
	k = _head_k(P[:, 1])
	P = HEAD_C + (P - HEAD_C) * k[:, None]
	P[:, 1] = BODY_SY * P[:, 1] + NECK_DY * _ss(0.7, 1.4, P[:, 1])
	P[:, 2] = P[:, 2] + LEG_DZ * _ss(0.22, 0.8, P[:, 2])
	P *= SCALE
	return P[0] if one else P


def unwarp(Q):
	"""Final (studs) -> design. Inverse of `warp` (fixed-point iterations)."""
	Q = np.asarray(Q, float)
	one = Q.ndim == 1
	Q = np.atleast_2d(Q) / SCALE
	z = Q[:, 2].copy()
	y = Q[:, 1] / BODY_SY
	for _ in range(40):
		z = Q[:, 2] - LEG_DZ * _ss(0.22, 0.8, z)
		y = (Q[:, 1] - NECK_DY * _ss(0.7, 1.4, y)) / BODY_SY
	P = np.stack([Q[:, 0], y, z], 1)
	yd = P[:, 1].copy()
	for _ in range(40):
		yd = HEAD_C[1] + (P[:, 1] - HEAD_C[1]) / _head_k(yd)
	P = HEAD_C + (P - HEAD_C) / _head_k(yd)[:, None]
	return P[0] if one else P


def final_bone_table():
	"""bone_table() mapped to final space."""
	return {n: (tuple(warp(h)), tuple(warp(t)), p) for n, (h, t, p) in bone_table().items()}

FRONT = dict(shoulder=(0.72, 1.25), knee=(0.81, 0.55), fet=(0.74, 0.21), hoof=0.76)
BACK = dict(shoulder=(-0.72, 1.35), knee=(-0.90, 0.60), fet=(-0.80, 0.21), hoof=-0.78)


def bone_table():
	"""name -> (head, tail, parent)."""
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.6, 1.6), (0, -0.05, 1.62), "Root"),
		"Spine": ((0, -0.05, 1.62), (0, 0.5, 1.65), "Hips"),
		"Chest": ((0, 0.5, 1.65), (0, 0.85, 1.72), "Spine"),
		"Neck": ((0, 0.85, 1.72), (0, 1.38, 2.0), "Chest"),
		"Head": ((0, 1.38, 2.0), (0, 2.0, 1.9), "Neck"),
		"Jaw": ((0, 1.72, 1.76), (0, 2.12, 1.68), "Head"),
		"Tail1": ((0, -1.1, 2.0), (0, -1.24, 1.72), "Hips"),
		"Tail2": ((0, -1.24, 1.72), (0, -1.28, 1.38), "Tail1"),
		"Tail3": ((0, -1.28, 1.38), (0, -1.28, 1.02), "Tail2"),
	}
	for s, sx in SIDES.items():
		B["Ear" + s] = ((sx * 0.36, 1.52, 2.17), (sx * 0.70, 1.50, 2.07), "Head")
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
	"LidL", "LidR", "LidLowL", "LidLowR",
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
	wh = np.clip((0.15 - y) / 0.65, 0, 1)
	wc = np.clip((y - 0.15) / 0.45, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(1.76, 1.68, P[:, 2]) * smoothstep(1.78, 1.92, P[:, 1])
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


def build_parts():
	if BULL:
		return build_parts_bull()
	B = bone_table()
	parts = []
	add = parts.append
	# Torso: boxy-but-rounded barrel, round belly, withers and hip humps.
	add(Part("barrel", lambda P: sd_roundbox(P, (0, -0.1, 1.52), (0.6, 1.05, 0.58), 0.42), 0, torso_w, "torso"))
	add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.08, 1.25), (0.66, 0.9, 0.45)), 0.25, torso_w, "torso"))
	add(Part("withers", lambda P: sd_ellipsoid(P, (0, 0.5, 1.98), (0.45, 0.42, 0.22)), 0.15, torso_w, "torso"))
	add(Part("hipbump", lambda P: sd_ellipsoid(P, (0, -0.78, 1.98), (0.5, 0.38, 0.22)), 0.15, torso_w, "torso"))
	# Neck and dewlap.
	na, nb = (0, 0.7, 1.6), (0, 1.35, 1.98)

	def neck_w(P):
		t = seg_t(P, na, nb)
		wc = np.clip(1 - t / 0.45, 0, 1)
		wh = np.clip((t - 0.8) / 0.2, 0, 1) * 0.5
		return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
	add(Part("neck", lambda P: sd_roundcone(P, na, nb, 0.47, 0.36), 0.12, neck_w, "torso"))
	add(Part("dewlap", lambda P: sd_ellipsoid(P, (0, 1.1, 1.5), (0.2, 0.26, 0.2)), 0.12,
		lambda P: {"Neck": smoothstep(0.95, 1.3, P[:, 1]), "Chest": 1 - smoothstep(0.95, 1.3, P[:, 1])}, "torso"))
	# Head: big rounded skull, broad muzzle, a soft forelock.
	add(Part("skull", lambda P: sd_roundbox(P, (0, 1.58, 2.06), (0.37, 0.33, 0.32), 0.26), 0.1, head_w, "head"))
	add(Part("muzzle", lambda P: sd_roundbox(P, (0, 1.98, 1.8), (0.31, 0.22, 0.22), 0.19), 0.14, head_w, "head"))
	add(Part("fringe", lambda P: sd_ellipsoid(P, (0, 1.79, 2.33), (0.25, 0.14, 0.1)), 0.06, head_w, "fringe"))
	for s, sx in SIDES.items():
		# Horns: short, curving up and slightly forward.
		h0, h1, h2 = (sx * 0.25, 1.5, 2.3), (sx * 0.43, 1.5, 2.43), (sx * 0.48, 1.6, 2.64)
		add(Part("horn" + s, (lambda h0, h1, h2: lambda P: np.minimum(sd_roundcone(P, h0, h1, 0.07, 0.05), sd_roundcone(P, h1, h2, 0.05, 0.03)))(h0, h1, h2),
			0.04, const_w(Head=1), "horn"))
		# Ears: flattened ellipsoids, drooping a little.
		ea = Vector(B["Ear" + s][0])
		eb = Vector(B["Ear" + s][1])
		erot = rot_z(sx * 8) @ rot_y(sx * 16)
		ec = (sx * 0.55, 1.5, 2.12)
		add(Part("ear" + s, (lambda ec, erot: lambda P: sd_ellipsoid(P, ec, (0.2, 0.065, 0.11), erot))(ec, erot), 0.04,
			(lambda a, b, bn: lambda P: (lambda t: {bn: smoothstep(0.0, 0.35, t), "Head": 1 - smoothstep(0.0, 0.35, t)})(seg_t(P, a, b)))(ea, eb, "Ear" + s),
			"ear"))
	# Udder and teats (pink, between the hind legs).
	add(Part("udder", lambda P: sd_ellipsoid(P, (0, -0.4, 0.88), (0.25, 0.25, 0.17)), 0.1, const_w(Hips=1), "udder"))
	for tx in (-0.09, 0.09):
		for ty in (-0.49, -0.31):
			add(Part("teat", (lambda tx, ty: lambda P: sd_roundcone(P, (tx, ty, 0.82), (tx, ty, 0.68), 0.05, 0.042))(tx, ty), 0.03, const_w(Hips=1), "udder"))
	# Tail: thin hanging rope with a tuft, kept clear of the rump.
	t0, t1, t2, t3 = B["Tail1"][0], B["Tail1"][1], B["Tail2"][1], B["Tail3"][1]
	add(Part("tail1", lambda P: sd_roundcone(P, t0, t1, 0.075, 0.055), 0.06, chain_w(t0, t1, "Tail1", parent="Hips", child="Tail2"), "tail"))
	add(Part("tail2", lambda P: sd_roundcone(P, t1, t2, 0.055, 0.05), 0.03, chain_w(t1, t2, "Tail2", parent="Tail1", child="Tail3"), "tail"))
	add(Part("tail3", lambda P: sd_roundcone(P, t2, t3, 0.05, 0.048), 0.03, chain_w(t2, t3, "Tail3", parent="Tail2"), "tail"))
	add(Part("tuft", lambda P: sd_ellipsoid(P, (0, -1.28, 0.97), (0.1, 0.1, 0.17)), 0.05, const_w(Tail3=1), "tuft"))
	# Legs.
	for s, sx in SIDES.items():
		x = sx * LEG_X
		for fb, L, par, r_top in (("F", FRONT, "Chest", 0.2), ("B", BACK, "Hips", 0.27)):
			n = f"Leg{fb}{s}_"
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
			if fb == "B":
				add(Part("thigh" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.27, 0.42, 0.42)))((x * 1.05, -0.68, 1.3)), 0.12,
					const_w(**{par: 0.6, up: 0.4}), "torso"))

			def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
				t = seg_t(P, sh, kn)
				wp = np.clip(1 - t / 0.45, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {par: wp, up: 1 - wp - wl, lo: wl}
			add(Part("upper" + fb + s, (lambda sh, kn, r: lambda P: sd_roundcone(P, sh, kn, r, 0.16))(sh, kn, r_top), 0.17, upper_w, "leg"))
			add(Part("lower" + fb + s, (lambda kn, fe: lambda P: sd_roundcone(P, kn, fe, 0.15, 0.125))(kn, fe), 0.06,
				chain_w(kn, fe, lo, parent=up, child=ho, top=0.25, bottom=0.25), "leg"))
			hc = (x, L["hoof"], 0.08)
			add(Part("hoof" + fb + s, (lambda hc: lambda P: sd_hoof(P, hc))(hc), 0.04,
				(lambda lo, ho: lambda P: {ho: smoothstep(0.24, 0.17, P[:, 2]), lo: 1 - smoothstep(0.24, 0.17, P[:, 2])})(lo, ho), "hoof"))
	return parts


def build_parts_bull():
	"""The bull: same skeleton, heavier body. Deep brisket and shoulders, a
	muscular crest over the withers and neck, a broad short-faced head with a
	curly poll, big horns sweeping out and forward, a nose ring, no udder."""
	B = bone_table()
	parts = []
	add = parts.append

	def crest_w(P):
		t = smoothstep(0.75, 1.25, P[:, 1])
		return {"Chest": 1 - t, "Neck": t}
	# Torso: front-heavy barrel, lean loins, a smaller rump.
	add(Part("barrel", lambda P: sd_roundbox(P, (0, -0.08, 1.54), (0.6, 1.04, 0.6), 0.44), 0, torso_w, "torso"))
	add(Part("belly", lambda P: sd_ellipsoid(P, (0, 0.02, 1.28), (0.64, 0.86, 0.44)), 0.25, torso_w, "torso"))
	add(Part("brisket", lambda P: sd_ellipsoid(P, (0, 0.66, 1.3), (0.56, 0.48, 0.5)), 0.25, torso_w, "torso"))
	add(Part("withers", lambda P: sd_ellipsoid(P, (0, 0.56, 2.0), (0.52, 0.55, 0.32)), 0.2, torso_w, "torso"))
	add(Part("crest", lambda P: sd_ellipsoid(P, (0, 0.82, 2.12), (0.42, 0.56, 0.3), rot_x_np(-12)), 0.2, crest_w, "torso"))
	add(Part("hipbump", lambda P: sd_ellipsoid(P, (0, -0.78, 1.98), (0.46, 0.36, 0.2)), 0.15, torso_w, "torso"))
	for s, sx in SIDES.items():
		add(Part("shoulder" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.26, 0.46, 0.46)))((sx * 0.44, 0.6, 1.62)), 0.2, torso_w, "torso"))
	# Thick, short neck and a deep dewlap.
	na, nb = (0, 0.7, 1.62), (0, 1.33, 1.96)

	def neck_w(P):
		t = seg_t(P, na, nb)
		wc = np.clip(1 - t / 0.45, 0, 1)
		wh = np.clip((t - 0.8) / 0.2, 0, 1) * 0.5
		return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
	add(Part("neck", lambda P: sd_roundcone(P, na, nb, 0.56, 0.42), 0.14, neck_w, "torso"))
	add(Part("dewlap", lambda P: sd_ellipsoid(P, (0, 1.02, 1.44), (0.24, 0.34, 0.26)), 0.14,
		lambda P: {"Neck": smoothstep(0.95, 1.3, P[:, 1]), "Chest": 1 - smoothstep(0.95, 1.3, P[:, 1])}, "torso"))
	# Head: broad, short face; wide muzzle; a curly poll between the horns.
	add(Part("skull", lambda P: sd_roundbox(P, (0, 1.57, 2.06), (0.42, 0.34, 0.34), 0.27), 0.12, head_w, "head"))
	add(Part("muzzle", lambda P: sd_roundbox(P, (0, 1.96, 1.8), (0.34, 0.23, 0.23), 0.2), 0.14, head_w, "head"))
	add(Part("fringe", lambda P: sd_ellipsoid(P, (0, 1.72, 2.36), (0.32, 0.18, 0.12)), 0.08, head_w, "fringe"))
	for s, sx in SIDES.items():
		# Horns: thick at the base, sweeping out, then forward and up.
		h0, h1, h2, h3 = (sx * 0.3, 1.52, 2.3), (sx * 0.62, 1.48, 2.34), (sx * 0.86, 1.64, 2.42), (sx * 0.8, 1.98, 2.54)
		add(Part("horn" + s, (lambda h0, h1, h2, h3: lambda P: np.minimum.reduce([
			sd_roundcone(P, h0, h1, 0.11, 0.08), sd_roundcone(P, h1, h2, 0.08, 0.058), sd_roundcone(P, h2, h3, 0.058, 0.03)]))(h0, h1, h2, h3),
			0.05, const_w(Head=1), "horn"))
		ea = Vector(B["Ear" + s][0])
		eb = Vector(B["Ear" + s][1])
		erot = rot_z(sx * 8) @ rot_y(sx * 22)
		ec = (sx * 0.58, 1.46, 2.1)
		add(Part("ear" + s, (lambda ec, erot: lambda P: sd_ellipsoid(P, ec, (0.19, 0.065, 0.1), erot))(ec, erot), 0.04,
			(lambda a, b, bn: lambda P: (lambda t: {bn: smoothstep(0.0, 0.35, t), "Head": 1 - smoothstep(0.0, 0.35, t)})(seg_t(P, a, b)))(ea, eb, "Ear" + s),
			"ear"))
	# Nose ring through the septum (brass, painted).
	add(Part("ring", lambda P: sd_torus_y(P, (0, 2.21, 1.7), 0.095, 0.032), 0.01, const_w(Head=1), "ring"))
	# Tail: thin rope with a tuft.
	t0, t1, t2, t3 = B["Tail1"][0], B["Tail1"][1], B["Tail2"][1], B["Tail3"][1]
	add(Part("tail1", lambda P: sd_roundcone(P, t0, t1, 0.08, 0.058), 0.06, chain_w(t0, t1, "Tail1", parent="Hips", child="Tail2"), "tail"))
	add(Part("tail2", lambda P: sd_roundcone(P, t1, t2, 0.058, 0.052), 0.03, chain_w(t1, t2, "Tail2", parent="Tail1", child="Tail3"), "tail"))
	add(Part("tail3", lambda P: sd_roundcone(P, t2, t3, 0.052, 0.05), 0.03, chain_w(t2, t3, "Tail3", parent="Tail2"), "tail"))
	add(Part("tuft", lambda P: sd_ellipsoid(P, (0, -1.28, 0.97), (0.11, 0.11, 0.18)), 0.05, const_w(Tail3=1), "tuft"))
	# Legs: heavier forearms and gaskins.
	for s, sx in SIDES.items():
		x = sx * LEG_X
		for fb, L, par, r_top in (("F", FRONT, "Chest", 0.25), ("B", BACK, "Hips", 0.28)):
			n = f"Leg{fb}{s}_"
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
			if fb == "B":
				add(Part("thigh" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.27, 0.42, 0.42)))((x * 1.05, -0.68, 1.3)), 0.12,
					const_w(**{par: 0.6, up: 0.4}), "torso"))

			def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
				t = seg_t(P, sh, kn)
				wp = np.clip(1 - t / 0.45, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {par: wp, up: 1 - wp - wl, lo: wl}
			add(Part("upper" + fb + s, (lambda sh, kn, r: lambda P: sd_roundcone(P, sh, kn, r, 0.175))(sh, kn, r_top), 0.17, upper_w, "leg"))
			add(Part("lower" + fb + s, (lambda kn, fe: lambda P: sd_roundcone(P, kn, fe, 0.165, 0.135))(kn, fe), 0.06,
				chain_w(kn, fe, lo, parent=up, child=ho, top=0.25, bottom=0.25), "leg"))
			hc = (x, L["hoof"], 0.08)
			add(Part("hoof" + fb + s, (lambda hc: lambda P: sd_hoof(P, hc))(hc), 0.04,
				(lambda lo, ho: lambda P: {ho: smoothstep(0.24, 0.17, P[:, 2]), lo: 1 - smoothstep(0.24, 0.17, P[:, 2])})(lo, ho), "hoof"))
	return parts


def rot_x_np(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def sd_torus_y(P, c, R, r):
	"""Torus with its axis along Y (a ring seen face-on from the front)."""
	q = P - np.asarray(c)
	d = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - R
	return np.sqrt(d * d + q[:, 1] ** 2) - r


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
	lo = (-0.85 * SCALE, -1.5 * BODY_SY * SCALE, -0.05 * SCALE)
	hi = (0.85 * SCALE, (2.35 * BODY_SY + NECK_DY) * SCALE, (2.8 + LEG_DZ) * SCALE)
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
		if min(poly.vertices) >= LIDS.get("first_vert", 1 << 30):
			s = 3.0  # the lids: small faces, give them plenty of texels
		elif c.y > 1.4 and c.z > 1.5:
			s = 1.9 if c.y > 1.65 else 1.5
		elif c.z < 0.25:
			s = 1.3  # hooves
		else:
			continue
		for li in poly.loop_indices:
			uv[li].uv = uv[li].uv * s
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
	# Per-vertex lid data (see add_lids), interpolated like the position.
	XA = LIDS.get("attr")
	if XA is None or len(XA) != len(co):
		XA = np.zeros((len(co), 9))
	X = np.zeros((res, res, XA.shape[1]))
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
		X[pi[:, 1], pi[:, 0]] = L @ XA[vi]
		M[pi[:, 1], pi[:, 0]] = True
	N /= np.maximum(_len(N), 1e-9)[..., None]
	return P, N, M, X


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


def rgb(*c):
	return np.array(c, float) / 255.0


def mix(a, b, t):
	t = np.asarray(t)[..., None] if np.ndim(t) else t
	return a * (1 - t) + b * t


def feature_points(parts):
	"""Eye centres on the head surface (found by marching out from the skull)."""
	pts = {}
	for s, sx in SIDES.items():
		o = np.array([sx * 0.1, 1.62, 2.1])
		d = np.array([sx * 0.62, 0.62, 0.12])
		d /= np.linalg.norm(d)
		ts = np.linspace(0, 0.8, 801)
		P = o + ts[:, None] * d
		f = full_sdf(parts, P)
		i = int(np.argmax(f > 0))
		pts["eye" + s] = P[i]
		pts["eyedir" + s] = d
	return pts


# Eyelid shape (see add_lids).
EYE_RAD = np.array((0.06, 0.085, 0.095))  # the painted eye ellipse (design units, as in paint())
LID_MARGIN = 0.2  # rest clearance of the lash line from the eye's outline (share of the eye's half-height)
LID_WIDTH = 1.1  # lid width (share of the eye's half-width)
LID_GAP = 0.012 if BULL else 0.005  # studs between head and lid (the bull also plays the cow's Squint: more room)
LID_THICK = 0.016  # studs, at the lash (thinner toward the far edge)
SQUINT_TILT = 14.0  # degrees the shut upper lid tilts, nose-side corner lower (angry brow)
LID_SLANT = 6.0  # degrees the upper lash line slants down toward the nose (rest shape)
LID_ARCH = {"Lid": 0.8, "LidLow": 0.6}  # lash line flatness (1 = straight)
LID_COLS = {"Lid": 9, "LidLow": 7}  # vertex columns across the lid (closer toward the corners: a smooth outline)
LASH_W = 0.2  # width of the dark lash band (share of the lid's height)
# At rest the lids are tucked under the skin: the bind shape is the skin-hugging
# shell pushed LID_SINK studs into the head along the eye's normal (so the open
# eye looks exactly as before and the lids can be coloured to stand out). The
# Squint clip pushes them back out over e in [0, LID_EMERGE] (the lash still
# clear of the eye), then closes them as before.
LID_SINK = 0.065  # studs (the bull plays the cow's Squint too: one value for both)
LID_HIDE = 0.003  # studs every lid point stays under the skin at rest (at least)
LID_EMERGE = 0.1  # share of the Squint swing over which the lids come out of the skin
# Lid colour per variant: lighter than the eye and its patch (the coat, or a
# warm skin tone on the dark coats), so the squint reads in the close-up.
LID_TONE = {
	"Holstein": (238, 230, 214), "Brown": (216, 166, 118), "Highland": (236, 156, 92),
	"Belted": (150, 126, 126), "Bull": (150, 110, 92),
}

# ---------------------------------------------------------------------------
# Eyelids (the chase opens on an extreme close-up: the animal squints)
#
# Each eye gets an upper and a lower lid in the Body mesh: a thin closed shell
# (thick at the lash, thin at its far edge) laid on the head just clear of it,
# the upper one folded above the eye and the lower one below it, so at rest
# the eye looks as before. Lid shapes are patches of a sphere about a pivot C
# inside the head behind the eye (depth fitted to the head's vertical profile
# through the eye); the lids turn about C to close (the upper one also tilts,
# nose-side corner lower, for an angry glare) and their bone lifts them out
# along the eye's normal just enough that no point of a lid ever dips into the
# head mesh on the way (the eye sits in a shallow hollow, so the shut lids
# stand a little proud of it). Lid bones (LidL / LidR upper, LidLowL / LidLowR
# lower; children of Head, just behind each eye, pointing out through it) carry
# their lid's vertices at 100%. Only `Squint` keys the lid bones; the other
# clips leave them at rest (open).
# ---------------------------------------------------------------------------

LID_BONES = ["LidL", "LidR", "LidLowL", "LidLowR"]
SQUINT_N = 48  # frames (24 fps, not looped)
SQUINT_CLOSE = 30  # frames 0..30 the lids close, 30..48 they hold still
SQUINT_UP = 0.6  # share of the eye's height the upper lid covers (at the middle)
SQUINT_LOW = 0.15  # ... and the lower lid
LIDS = {}  # filled by add_lids(); read by the rig, the Squint clip, the texture and the checks


def _sdf_final(parts, Q):
	return full_sdf(parts, unwarp(np.atleast_2d(Q)))


def _surf_normal(parts, Q, h=0.003):
	"""Outward unit normal(s) of the body at Q (3,) or (N, 3)."""
	Q = np.asarray(Q, float)
	Q2 = np.atleast_2d(Q)
	g = np.zeros(Q2.shape)
	for i in range(3):
		e = np.zeros(3)
		e[i] = h
		g[:, i] = _sdf_final(parts, Q2 + e) - _sdf_final(parts, Q2 - e)
	g /= _len(g)[:, None]
	return g[0] if Q.ndim == 1 else g


def _ray_exit(parts, O, D, t1):
	"""Per ray O + t D (rows, O inside the head), the distance to where it leaves
	the Body mesh (the decimated mesh itself, not the SDF), or nan past t1."""
	O = np.broadcast_to(O, D.shape)
	bvh = LIDS["bvh"]
	out = np.full(len(D), np.nan)
	for k in range(len(D)):
		hit = bvh.ray_cast(Vector(O[k]), Vector(D[k]), t1)
		if hit[0] is not None:
			out[k] = hit[3]
	return out


def _rot(axis, ang):
	return np.array(Matrix.Rotation(ang, 3, Vector(axis)))


def _unit(v):
	return v / np.linalg.norm(v)


def eye_frame(parts, s):
	"""The painted eye on side s: centre E, surface normal n, up / toward-the-nose
	tangents a / b, the pivot C (centre of the sphere fitted to the head around
	the eye) and the eye's angular outline around C."""
	fp = feature_points(parts)
	ce = fp["eye" + s]
	es = float(EYE_RAD[2] * SCALE * HEAD_S)  # half-height of the eye in studs (about)
	E = warp(ce)
	n = _surf_normal(parts, E)
	a = _unit(np.array([0.0, 0.0, 1.0]) - n[2] * n)
	b = _unit(np.cross(a, n))
	if b[1] < 0:
		b = -b
	# Surface points on a tangent grid around the eye, projected along n.
	g = np.linspace(-2.4 * es, 2.4 * es, 49)
	U, W = np.meshgrid(g, g)
	U, W = U.ravel(), W.ravel()
	O = E + U[:, None] * b + W[:, None] * a - n * 1.2 * es
	t = _ray_exit(parts, O, np.tile(n, (len(O), 1)), 2.4 * es)
	if np.isnan(t).mean() > 0.2:
		raise SystemExit(f"eye {s}: the head surface around the eye was not found")
	ok = ~np.isnan(t)
	S = O[ok] + t[ok, None] * n
	d = S - E
	# Pivot depth from the head's vertical profile through the eye (the lids
	# turn about a horizontal axis, so they slide along this profile).
	h, w2 = d @ n, (d @ a) ** 2
	near = (np.abs(d @ b) < 0.6 * es) & (d @ a > -1.3 * es) & (d @ a < 2.6 * es)
	k = -np.sum(h[near] * w2[near]) / np.sum(w2[near] ** 2)
	R_fit = 1.0 / (2.0 * max(k, 1e-6))
	R = float(np.clip(R_fit, 1.4 * es, 6.0 * es))
	C = E - n * R
	q = _len((unwarp(S) - ce) / EYE_RAD)
	dc = S - C
	al = np.arctan2(dc @ a, dc @ n)
	ph = np.arctan2(dc @ b, dc @ n)
	ext = q < 1.04
	f = dict(E=E, n=n, a=a, b=b, C=C, R=R, es=es, H=E - n * 0.6 * es, ce=ce,
		al_c=0.5 * (al[ext].max() + al[ext].min()), al_h=0.5 * (al[ext].max() - al[ext].min()),
		ph_c=0.5 * (ph[ext].max() + ph[ext].min()), ph_h=0.5 * (ph[ext].max() - ph[ext].min()),
		eye_pts=S[q < 1.0])
	return f


def _lid_dir(f, ph, al):
	d = f["n"][None, :] + np.tan(ph)[:, None] * f["b"][None, :] + np.tan(al)[:, None] * f["a"][None, :]
	return d / _len(d)[:, None]


def lid_paths(f, s):
	"""Squint motion (armature axes) of the two lids of side s, as functions of
	e in [0, 1] returning (R, t): a lid point x goes to R x + t. The upper lid
	turns down about the pivot C, then tilts about the eye's own normal (the
	nose-side corner lower); the lower lid turns up about C."""
	n, a, b, C, E = f["n"], f["a"], f["b"], f["C"], f["E"]
	m = LID_MARGIN * f["al_h"]
	d_up = 2 * SQUINT_UP * f["al_h"] + m
	d_low = 2 * SQUINT_LOW * f["al_h"] + m
	ax_dn = _unit(np.cross(n, -a))  # turns the eye normal down
	ax_tilt = _unit(np.cross(b, -a))  # turns the nose-side corner down
	tilt = math.radians(SQUINT_TILT)

	def up(e):
		Rc, Rt = _rot(ax_dn, d_up * e), _rot(ax_tilt, tilt * e)
		return Rt @ Rc, Rt @ (C - Rc @ C - E) + E

	def low(e):
		R = _rot(-ax_dn, d_low * e)
		return R, C - R @ C
	return {"Lid" + s: up, "LidLow" + s: low}, d_up, d_low


def _lid_fine(P, nu, nv, k=5):
	"""Points spread over each quad of a (nu * nv, 3) vertex grid (bilinear),
	and for each the indices of its quad's four corners."""
	G = P.reshape(nu, nv, 3)
	t = np.linspace(0.0, 1.0, k)
	S, T = np.meshgrid(t, t, indexing="ij")
	S, T = S.ravel(), T.ravel()
	pts, cells = [], []
	for i in range(nu - 1):
		for j in range(nv - 1):
			c = [i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1]
			q = ((1 - S) * (1 - T))[:, None] * G[i, j] + (S * (1 - T))[:, None] * G[i + 1, j] + (S * T)[:, None] * G[i + 1, j + 1] + ((1 - S) * T)[:, None] * G[i, j + 1]
			pts.append(q)
			cells.extend([c] * len(q))
	return np.concatenate(pts), np.array(cells)


def _slab(top, bot):
	"""Closed slab between two (nu, nv, 3) grids: verts, faces (orientation fixed later)."""
	nu, nv = top.shape[:2]
	verts = np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)])
	off = nu * nv

	def T(i, j):
		return i * nv + j
	faces = []
	for i in range(nu - 1):
		for j in range(nv - 1):
			faces.append((T(i, j), T(i + 1, j), T(i + 1, j + 1), T(i, j + 1)))
			faces.append((off + T(i, j + 1), off + T(i + 1, j + 1), off + T(i + 1, j), off + T(i, j)))
	loop = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + \
		[(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
	for k in range(len(loop)):
		p, q = T(*loop[k]), T(*loop[(k + 1) % len(loop)])
		faces.append((p, q, off + q, off + p))
	return verts, faces


def add_lids(parts, ob):
	"""Append the four lids to the Body mesh; fill LIDS."""
	import bmesh
	from mathutils.bvhtree import BVHTree
	LIDS.clear()
	LIDS.update(frames={}, paths={}, bones={}, vbone={}, angles={})
	me = ob.data
	LIDS["bvh"] = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [list(p.vertices) for p in me.polygons])
	nbody = len(me.vertices)
	all_v, all_f, attr, vb, vnorm, fkind = [], [], [], [], [], []
	for s in SIDES:
		f = eye_frame(parts, s)
		LIDS["frames"][s] = f
		paths, d_up, d_low = lid_paths(f, s)
		LIDS["paths"].update(paths)
		LIDS["angles"][s] = (math.degrees(d_up), math.degrees(d_low), SQUINT_TILT)
		C, es, al_c, al_h, ph_c, ph_h = f["C"], f["es"], f["al_c"], f["al_h"], f["ph_c"], f["ph_h"]
		m = LID_MARGIN * al_h
		for kind, sign, rows, hgt in (("Lid", 1.0, (0.0, 0.5, 1.0), d_up + 0.14 * al_h), ("LidLow", -1.0, (0.0, 1.0), d_low + 0.2 * al_h)):
			bone = kind + s
			x = np.linspace(-1.0, 1.0, LID_COLS[kind])
			u = LID_WIDTH * (0.4 * x + 0.6 * np.sin(0.5 * math.pi * x))  # columns crowd toward the corners
			arc = np.sqrt(np.maximum(0.0, 1.0 - u * u))
			taper = 1.0 - 0.55 * (u / LID_WIDTH) ** 4  # rounded: lower at the corners
			ph = ph_c + u * ph_h
			# Lash line: a flat arch just clear of the eye's outline (flat so the
			# squint reads as a hard, straight glare). The upper lash also slants a
			# little, lower toward the nose (the angry brow), never touching the eye.
			edge = LID_ARCH[kind] + (1.0 - LID_ARCH[kind]) * arc
			al0 = al_c + sign * (al_h * edge + m)
			if kind == "Lid":
				al0 = np.maximum(al0 - math.tan(math.radians(LID_SLANT)) * u * ph_h, al_c + al_h * arc + 0.5 * m)
				# Height per column: when shut, the lid still reaches a little above the eye's top.
				R1, t1 = paths[bone](1.0)
				dc = (C + _lid_dir(f, ph, al0) * f["R"]) @ R1.T + t1 - C
				al_shut = np.arctan2(dc @ f["a"], dc @ f["n"])
				need_top = al0 + np.maximum(al_c + al_h * arc + 0.1 * al_h - al_shut, 0.3 * al_h)
				# A smooth far edge over those heights (each column at least what it needs).
				pad = np.concatenate([need_top[:1], need_top, need_top[-1:]])
				top_edge = np.maximum(need_top, 0.25 * pad[:-2] + 0.5 * pad[1:-1] + 0.25 * pad[2:])
				hgt = top_edge - al0
				taper = 1.0
			V = np.array(rows)
			AL = al0[:, None] + sign * V[None, :] * (hgt * taper)[:, None]
			PH = np.broadcast_to(ph[:, None], AL.shape)
			D0 = _lid_dir(f, PH.ravel(), AL.ravel())
			path = paths[bone]
			r_rest = _ray_exit(parts, C, D0, 3.5 * f["R"])
			if np.isnan(r_rest).any():
				raise SystemExit(f"lid {bone}: no head surface under the lid")
			# Shape: the lid hugs the head (gap only) in its SHUT pose, so the
			# squinting lid lies on the eye and the skin around it instead of
			# standing off them. A point C + D0 r at rest goes to C1 + D1 r shut
			# (lines through the pivot stay lines through the moved pivot).
			R1, t1 = path(1.0)
			C1 = R1 @ C + t1
			D1 = D0 @ R1.T
			r_end = _ray_exit(parts, C1, D1, 3.5 * f["R"])
			if np.isnan(r_end).any():
				raise SystemExit(f"lid {bone}: no head surface under the shut lid")
			r_in = r_end + LID_GAP
			# The head has bumps finer than the lid's few faces: test points all
			# over each face of the underside and raise its corners until every
			# one clears the head in the shut pose.
			nu, nv = AL.shape
			for _ in range(6):
				P_in, cell = _lid_fine(C1 + D1 * r_in[:, None], nu, nv)
				Q = P_in - C1
				rq = _len(Q)
				r = _ray_exit(parts, C1, Q / rq[:, None], 3.5 * f["R"])
				need = np.nan_to_num(r + LID_GAP - rq, nan=0.0)
				if need.max() <= 1e-4:
					break
				bump = np.zeros(len(r_in))
				for k in np.nonzero(need > 1e-4)[0]:
					bump[cell[k]] = np.maximum(bump[cell[k]], need[k] * 1.1)
				r_in += bump
			P_in, cell = _lid_fine(C + D0 * r_in[:, None], nu, nv)
			# Along the Squint path the bone lifts the lid out along the eye
			# normal just enough that no part of it dips into the EYE (over the
			# skin around it the lid may slide under the skin, like a real lid
			# coming out from under the brow); none once shut.
			e_s = np.linspace(0.0, 1.0, 21)
			lift = []
			for e in e_s:
				Re, te = path(e)
				Q = P_in @ Re.T + te - C
				rq = _len(Q)
				De = Q / rq[:, None]
				r = _ray_exit(parts, C, De, 3.5 * f["R"])
				if np.isnan(r).any():
					raise SystemExit(f"lid {bone}: no head surface along a lid ray")
				on_eye = _len((unwarp(C + De * r[:, None]) - f["ce"]) / EYE_RAD) < 1.1
				need = (r + LID_GAP - rq) / np.maximum(De @ f["n"], 0.3)
				need = np.where(on_eye, need, 0.0)
				lift.append(max(0.0, float(need.max())) * 1.1)
			# Ramp into each needed lift (no pops): L(e) >= need(e) everywhere.
			lift = np.array(lift)
			ramp = np.clip(1.0 - np.abs(e_s[:, None] - e_s[None, :]) / 0.25, 0.0, 1.0)
			lift = (ramp * lift[None, :]).max(1)
			LIDS.setdefault("lift", {})[bone] = (e_s, lift)
			shp = AL.shape + (3,)
			nwall = 2 * (AL.shape[0] + AL.shape[1]) - 4
			bot = (C + D0 * r_in[:, None]).reshape(shp)
			# Thick at the lash, thinning toward the far edge and the corners (a soft fold).
			thick = LID_THICK * (1.0 - 0.8 * np.broadcast_to(V[None, :], AL.shape)) * (1.0 - 0.6 * (np.broadcast_to(u[:, None], AL.shape) / LID_WIDTH) ** 2)
			top = (C + D0 * (r_in + thick.ravel())[:, None]).reshape(shp)
			# Tuck the lid under the skin at rest (checked: every point of both faces).
			hid = []
			for g in (top, bot):
				Pf, _ = _lid_fine(g.reshape(-1, 3) - f["n"] * LID_SINK, nu, nv)
				Q = Pf - C
				rq = _len(Q)
				rx = _ray_exit(parts, C, Q / rq[:, None], 3.5 * f["R"])
				hid.append(np.nanmin(rx - rq))
			LIDS.setdefault("rest_depth", {})[bone] = float(min(hid))
			if min(hid) < LID_HIDE:
				print(f"   WARNING lid {bone}: only {min(hid):.4f} under the skin at rest")
			top = top - f["n"] * LID_SINK
			bot = bot - f["n"] * LID_SINK
			v, fc = _slab(top, bot)
			base = nbody + len(all_v)
			all_v.extend(v.tolist())
			w0 = len(all_f) + len(fc) - nwall  # first wall face; the first nu - 1 walls run along the lash
			LIDS.setdefault("wall_faces", []).extend(range(w0, w0 + AL.shape[0] - 1))
			all_f.extend([tuple(base + i for i in q) for q in fc])
			anchor = C + D0 * r_rest[:, None]
			# Shading normals: the head's own normal under the lid (top face) so
			# the folded lid blends into the head; flipped on the underside.
			an = _surf_normal(parts, anchor)
			vnorm.extend(an.tolist() + an.tolist())
			nq = (AL.shape[0] - 1) * (AL.shape[1] - 1)
			fkind.extend(["top", "bot"] * nq + ["wall"] * nwall)
			vv = np.broadcast_to(V[None, :], AL.shape).ravel()
			for under in (0.0, 1.0):
				for j in range(len(D0)):
					attr.append([1.0, vv[j], under, *anchor[j], *D0[j]])
			vb.extend([bone] * len(v))
		# The bones sit just behind the painted eye; the Squint pose turns the lids
		# about the pivot C (rotation plus the matching offset).
		H = f["H"]
		LIDS["bones"]["Lid" + s] = (H, H + f["n"] * 0.8 * es, f["a"])
		LIDS["bones"]["LidLow" + s] = (H, H + f["n"] * 0.8 * es, f["a"])
	nbf = len(me.polygons)
	bm = bmesh.new()
	bm.from_mesh(me)
	bm.verts.ensure_lookup_table()
	new_v = [bm.verts.new(p) for p in all_v]
	new_f = [bm.faces.new([new_v[i - nbody] for i in q]) for q in all_f]
	for fa in new_f:
		fa.smooth = True
	bmesh.ops.recalc_face_normals(bm, faces=new_f)
	bm.to_mesh(me)
	bm.free()
	me.update()
	# Custom shading normals: lid faces take the head's normal under them; the
	# lash wall is shaded flat (a crisp lash rim). The head keeps its own.
	cn = np.array([c.vector[:] for c in me.corner_normals])
	VN = np.array(vnorm)
	lash = set(LIDS["wall_faces"])
	for k in range(len(all_f)):
		poly = me.polygons[nbf + k]
		for li in poly.loop_indices:
			vn = VN[me.loops[li].vertex_index - nbody]
			cn[li] = poly.normal[:] if k in lash else (-vn if fkind[k] == "bot" else vn)
	me.normals_split_custom_set(cn.tolist())
	vb = np.array(vb)
	LIDS["vbone"] = {b: nbody + np.nonzero(vb == b)[0] for b in LID_BONES}
	A = np.zeros((len(me.vertices), 9))
	A[nbody:] = np.array(attr)
	LIDS["attr"] = A
	LIDS["ntris"] = sum(len(q) - 2 for q in all_f)
	LIDS["first_vert"] = nbody


def print_lids(rep):
	"""The eyelid check results (see lid_checks)."""
	if not rep:
		return
	print("\nEyelids (share of each eye's painted area under a lid, seen along the eye's normal; L / R):")
	for name, r in rep.items():
		if "rest" not in r:
			continue
		w, cu, ca = r["rest"]
		line = f"  {name:18} rest covered {ca[0]:.0%} / {ca[1]:.0%}"
		if "squint" in r:
			w2, cu2, ca2 = r["squint"]
			line += f"; Squint end: upper lids {cu2[0]:.0%} / {cu2[1]:.0%}, all lids {ca2[0]:.0%} / {ca2[1]:.0%}"
		line += f"; lids under the skin at rest / in the other clips (furthest out {r.get('out', 0):+.3f} studs)"
		line += f"; Squint: lid furthest out of the skin {r.get('sq_out', 0):+.3f} studs, eye poke-through {r.get('pokes', 0)}"
		print(line)


def paint_lids(parts, X, variant):
	"""Lid texels: the coat colour of the head under the lid at rest (no eye),
	with a dark lash line along the lid's edge and a dark underside."""
	anchor = X[:, 3:6]
	v, under = X[:, 1], X[:, 2]
	# Colour: toward the lash, the skin right around the eye (where the shut lid
	# lies); toward the far edge, the head under the lid at rest.
	E = np.where((anchor[:, 0] < 0)[:, None], LIDS["frames"]["L"]["E"], LIDS["frames"]["R"]["E"])
	# Mostly the variant's lid tone (lighter than the eye patch), a touch of
	# the real coat under the lid at rest toward the far edge (tucked away).
	pp = E + (anchor - E) * (0.4 + 0.6 * v)[:, None]
	nrm = _surf_normal(parts, anchor)
	coat = paint(parts, unwarp(pp), nrm, variant, eyes=False)
	tone = rgb(*LID_TONE[variant])
	col = mix(np.broadcast_to(tone, coat.shape), coat, 0.25 * smoothstep(0.5, 1.0, v))
	col = col * (1.0 - 0.1 * smoothstep(0.3, 0.9, v))[:, None]  # a soft crease toward the fold
	lash = smoothstep(LASH_W, 0.0, v)
	dark = rgb(30, 22, 22)
	# The underside stays light (it shows edge-on where the eye is on the
	# silhouette); the dark lash line is on the top face and the rim.
	col = mix(col * (1.0 - 0.15 * under)[:, None], dark, 0.95 * lash * (1.0 - 0.8 * under))
	return np.clip(col, 0, 1)


def squint_e(f):
	"""Share of the Squint swing at frame f (smootherstep over frames 0..SQUINT_CLOSE)."""
	x = min(max(f, 0), SQUINT_CLOSE) / SQUINT_CLOSE
	return x * x * x * (x * (6 * x - 15) + 10)


def lid_emerge(e):
	"""How far out of the skin (0 tucked, 1 out) the lids are at swing share e."""
	x = min(max(e / LID_EMERGE, 0.0), 1.0)
	return x * x * (3 - 2 * x)


def squint_basis(rig, f):
	"""Pose of the lid bones at Squint frame f (only the lid bones)."""
	e = squint_e(f)  # smootherstep: slow start, slow settle
	out = {}
	for b in LID_BONES:
		f = LIDS["frames"][b[-1]]
		R, t0 = LIDS["paths"][b](e)
		e_s, lift = LIDS["lift"][b]
		t = R @ f["H"] + t0 - f["H"] + f["n"] * float(np.interp(e, e_s, lift))
		t = t + R @ f["n"] * (LID_SINK * lid_emerge(e))  # out of the skin first
		out[b] = rig.basis_from_axes(b, Matrix(R.tolist()), Vector(t))
	return out


def prune_lid_channels(path):
	"""The exporter samples every bone in every action; keep the lid bones only
	in Squint and leave them out of every other clip (so they stay at rest)."""
	import json
	import struct
	data = open(path, "rb").read()
	magic, version, _ = struct.unpack_from("<III", data, 0)
	jlen, jtype = struct.unpack_from("<II", data, 12)
	js = json.loads(data[20:20 + jlen])
	rest = data[20 + jlen:]
	names = [nd.get("name") for nd in js["nodes"]]
	for an in js.get("animations", []):
		sq = an.get("name", "").split("|")[0] == "Squint"
		keep = [c for c in an["channels"] if (names[c["target"]["node"]] in LID_BONES) == sq]
		used = sorted({c["sampler"] for c in keep})
		remap = {o: i for i, o in enumerate(used)}
		an["samplers"] = [an["samplers"][o] for o in used]
		for c in keep:
			c["sampler"] = remap[c["sampler"]]
		an["channels"] = keep
	body = json.dumps(js, separators=(",", ":")).encode()
	body += b" " * ((4 - len(body) % 4) % 4)
	out = struct.pack("<III", magic, version, 12 + 8 + len(body) + len(rest))
	out += struct.pack("<II", len(body), jtype) + body + rest
	with open(path, "wb") as fh:
		fh.write(out)


def lid_checks(arm, ob, errors, label, eye_frames=None):
	"""Re-imported file: lid bones under Head; lids open in the rest pose and in
	every clip; Squint's last frame covers a good part of each eye; no lid vertex
	(or face centre) ever sinks into the head."""
	from mathutils.bvhtree import BVHTree
	eye_frames = eye_frames or LIDS["frames"]
	bones = arm.data.bones
	for b in LID_BONES:
		if b not in bones:
			errors.append(f"{label}: missing bone {b}")
			return {}
		if not bones[b].parent or bones[b].parent.name != "Head":
			errors.append(f"{label}: {b} is not a child of Head")
	me = ob.data
	gi = {g.index: g.name for g in ob.vertex_groups}
	vb = np.full(len(me.vertices), "", dtype=object)
	for v in me.vertices:
		for g in v.groups:
			if gi[g.group] in LID_BONES and g.weight > 0.001:
				if g.weight < 0.999:
					errors.append(f"{label}: lid vertex {v.index} only {g.weight:.2f} on {gi[g.group]}")
				vb[v.index] = gi[g.group]
	is_lid = vb != ""
	polys = [list(p.vertices) for p in me.polygons]
	body_f = [p for p in polys if not is_lid[p].any()]
	lid_f = [p for p in polys if is_lid[p].all()]
	up_f = [p for p in lid_f if vb[p[0]] in ("LidL", "LidR")]
	if any(is_lid[p].any() and not is_lid[p].all() for p in polys):
		errors.append(f"{label}: a face mixes lid and head vertices")
	lid_ids = np.nonzero(is_lid)[0]
	hb = arm.pose.bones["Head"]

	def measure():
		bpy.context.view_layer.update()
		co = eval_verts(ob)
		body = BVHTree.FromPolygons(co.tolist(), body_f)
		pts = np.concatenate([co[lid_ids], np.array([co[p].mean(0) for p in lid_f])])
		worst, most_out = 1.0, -1.0
		for p in pts:
			loc, nrm, _, dist = body.find_nearest(Vector(p))
			if loc is not None:
				sd = float((Vector(p) - loc) @ nrm)
				worst, most_out = min(worst, sd), max(most_out, sd)
		up = BVHTree.FromPolygons(co.tolist(), up_f)
		alll = BVHTree.FromPolygons(co.tolist(), lid_f)
		M = arm.matrix_world @ hb.matrix @ hb.bone.matrix_local.inverted()
		R3 = M.to_3x3()
		cov_up, cov_any = [], []
		poke = 0
		for s, f in eye_frames.items():
			nn = (R3 @ Vector(f["n"])).normalized()
			cu = ca = 0
			for p in f["eye_pts"]:
				o = M @ Vector(p) + nn * 0.002
				cu += up.ray_cast(o, nn, 1.0)[0] is not None
				ca += alll.ray_cast(o, nn, 1.0)[0] is not None
				# a lid just under the eye's surface: poking through the eye
				poke += alll.ray_cast(M @ Vector(p) - nn * 0.0005, -nn, 0.03)[0] is not None
			cov_up.append(cu / len(f["eye_pts"]))
			cov_any.append(ca / len(f["eye_pts"]))
		return worst, cov_up, cov_any, most_out, poke

	ad = arm.animation_data or arm.animation_data_create()
	ad.action = None
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	res = {}
	w, cu, ca, out, poke = measure()
	res["rest"] = (w, cu, ca)
	res["rest_out"] = out
	if max(ca) > 0.05:
		errors.append(f"{label}: rest pose: lids cover {max(ca):.0%} of an eye (want open)")
	# At rest the lids are tucked under the skin (hidden).
	if out > 0.0:
		errors.append(f"{label}: rest pose: a lid shows {out:.3f} out of the skin (want tucked under it)")
	worst_all = 1.0
	out_all = out
	pokes = poke
	sq_out = -1.0
	for a in bpy.data.actions:
		base = a.name.split("|")[0].split(".")[0]
		clip = next((c for c in CLIPS if base == c or base.startswith(c + "_")), a.name)
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		assign(arm, a)
		f0, f1 = int(a.frame_range[0]), int(a.frame_range[1])
		frames = sorted(set(list(range(f0, f1 + 1, 4)) + [f1]))
		for fr in frames:
			bpy.context.scene.frame_set(fr)
			w, cu, ca, out, poke = measure()
			pokes += poke
			if poke:
				errors.append(f"{label}: {clip} frame {fr}: a lid pokes through the eye ({poke} eye points)")
			if clip != "Squint":
				out_all = max(out_all, out)
				if out > 0.002:
					errors.append(f"{label}: {clip} frame {fr}: a lid shows {out:.3f} out of the skin")
			else:
				# Squinting: over the eye the lids clear it (checked above); over
				# the skin around it they lie on it or slide under it.
				worst_all = min(worst_all, w)
				sq_out = max(sq_out, out)
			if clip != "Squint" and max(ca) > 0.05:
				errors.append(f"{label}: {clip} frame {fr}: lids cover {max(ca):.0%} of an eye (want open)")
			if clip == "Squint" and fr == f1:
				res["squint"] = (w, cu, ca)
				if min(cu) < 0.5 or max(cu) > 0.8:
					errors.append(f"{label}: Squint last frame: upper lids cover {cu[0]:.0%} / {cu[1]:.0%} of the eyes (want 50..80%)")
				if max(ca) > 0.9:
					errors.append(f"{label}: Squint last frame: eyes {ca[0]:.0%} / {ca[1]:.0%} covered (closed shut)")
		if clip == "Squint" and f1 - f0 != SQUINT_N:
			errors.append(f"{label}: Squint is {f1 - f0} frames (want {SQUINT_N})")
	res["worst"] = worst_all
	res["out"] = out_all
	res["sq_out"] = sq_out
	res["pokes"] = pokes
	ad.action = None
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	return res


def eye_whites(col, P, z, c, e, soft_ell, iris_c):
	"""Paint one eye (EYE_RAD ellipse e around c): a thin dark lid margin, an
	off-white sclera, then the dark iris a little narrower than the eye and a
	little toward the nose (it glares ahead), so white shows at the front and
	back corners, which stay open in the Squint slit. Returns (col, iris)."""
	r = EYE_RAD
	margin = soft_ell(c, r * np.array([1.07, 1.07, 1.06]), 0.08) * (1 - e)
	col = mix(col, rgb(50, 40, 40), 0.65 * margin)
	q = _len((P - c) / r)
	scl = rgb(240, 236, 228) * (1 - 0.1 * smoothstep(0.6, 1.0, q) - 0.06 * smoothstep(c[2], c[2] + r[2] * 0.7, z))[:, None]
	col = mix(col, scl, e)
	iris = soft_ell(c + np.array([0, r[1] * 0.1, 0]), r * np.array([1.0, 0.56, 1.02]), 0.1)
	col = mix(col, iris_c, iris)
	return col, iris


def paint(parts, P, N, variant, eyes=True):
	"""Paint every texel from its rest position and normal (eyes=False: no eyes, for the lids)."""
	if variant == "Bull":
		return paint_bull(parts, P, N, eyes)
	n = len(P)
	x, y, z = P[:, 0], P[:, 1], P[:, 2]
	ax = np.abs(x)
	nz = N[:, 2]
	D = np.stack([p.sdf(P) for p in parts], 1)
	region = np.array([p.region for p in parts])[np.argmin(D, 1)]
	pname = np.array([p.name for p in parts])[np.argmin(D, 1)]
	fp = feature_points(parts)

	def soft_ell(c, r, edge=0.25):
		q = _len((P - np.asarray(c)) / np.asarray(r))
		return smoothstep(1 + edge, 1 - edge, q)

	is_leg = np.isin(region, ["leg", "hoof"])
	is_head = np.isin(region, ["head", "fringe", "ear", "horn"]) | (y > 1.45) & (z > 1.45)
	if variant == "Holstein":
		base = rgb(246, 240, 226)
		dark = rgb(54, 52, 60)
		# Soft black patches: a sum of blobs, thresholded with a soft edge.
		rng = random.Random(7)
		field = np.zeros(n)
		blobs = [
			((0.5, 0.35, 1.75), 0.42), ((0.55, -0.55, 1.55), 0.38), ((-0.55, 0.05, 1.7), 0.45),
			((-0.45, -0.75, 1.9), 0.3), ((0.2, -0.15, 2.1), 0.32), ((-0.6, 0.6, 1.35), 0.26),
			((0.62, -0.1, 1.15), 0.22), ((0, 1.1, 1.9), 0.3), ((-0.35, -0.95, 1.2), 0.3),
			((-0.64, 0.5, 1.55), 0.3), ((-0.66, -0.4, 1.4), 0.26),
		]
		for c, r in blobs:
			c = np.array(c) + np.array([rng.uniform(-0.03, 0.03) for _ in range(3)])
			field = np.maximum(field, 1 - _len((P - c) / np.array([r, r * 1.25, r])))
		patch = smoothstep(0.03, 0.08, field) * smoothstep(0.55, 0.7, z)
		# Face: black ears and a patch around the left eye, white blaze.
		eye_patch = soft_ell(fp["eyeL"] + np.array([0.02, -0.02, 0.03]), (0.16, 0.2, 0.17), 0.15)
		ears = np.isin(region, ["ear"]).astype(float)
		poll = soft_ell((0, 1.45, 2.2), (0.45, 0.22, 0.25), 0.2)
		patch = np.where(is_head, np.maximum.reduce([eye_patch, ears, poll]), patch)
		col = mix(base, dark, patch)
		muzzle_c = rgb(236, 168, 168)
		tuft_c = rgb(70, 66, 74)
	elif variant == "Brown":
		base = rgb(196, 138, 84)
		col = np.tile(base, (n, 1))
		# Jersey: darker face and haunches, pale belly and inner legs.
		col = mix(col, rgb(150, 98, 60), 0.55 * smoothstep(1.5, 1.85, y) * is_head)
		col = mix(col, rgb(170, 112, 66), 0.45 * smoothstep(-0.5, -1.0, y) * (z > 0.8))
		col = mix(col, rgb(232, 202, 156), 0.55 * smoothstep(1.0, 0.8, z) * smoothstep(-0.1, -0.6, nz) * (~is_leg))
		col = mix(col, rgb(226, 194, 150), 0.35 * is_leg * smoothstep(0.75, 0.35, z))
		muzzle_c = rgb(214, 156, 150)
		tuft_c = rgb(92, 62, 44)
	elif variant == "Highland":
		base = rgb(206, 112, 52)
		col = np.tile(base, (n, 1))
		# Shaggy coat: long soft brush strokes running down the body.
		# Layered shaggy locks: each row lighter at its root, deeper at its tip.
		f = (z * 5.5 + 0.22 * np.sin(17 * ax + 9 * y) + 0.12 * np.sin(23 * y - 7 * ax)) % 1.0
		lock = smoothstep(0.0, 0.18, f) * (1 - f)
		col = col * (0.95 + 0.11 * lock)[:, None]
		col = mix(col, rgb(226, 132, 64), 0.25 * (0.5 + 0.5 * np.sin(13 * y + 11 * ax)))
		col = mix(col, rgb(236, 156, 84), 0.45 * smoothstep(0.2, 0.9, nz))
		col = mix(col, rgb(170, 84, 38), 0.4 * smoothstep(0.9, 0.4, z))
		fringe = (pname == "fringe") | (soft_ell((0, 1.8, 2.3), (0.3, 0.2, 0.15), 0.2) > 0.5)
		col = mix(col, rgb(240, 164, 92), 0.7 * fringe)
		muzzle_c = rgb(204, 146, 124)
		tuft_c = rgb(232, 148, 80)
	else:  # Belted
		base = rgb(56, 52, 60)
		col = np.tile(base, (n, 1))
		col = mix(col, rgb(78, 72, 82), 0.5 * smoothstep(0.3, 1.0, nz))
		yb = -0.08 + 0.05 * np.sin(z * 5 + ax * 3)
		belt = smoothstep(0.46, 0.38, np.abs(y - yb)) * smoothstep(0.72, 0.86, z) * (np.isin(region, ["torso", "udder"]))
		col = mix(col, rgb(246, 238, 220), belt)
		muzzle_c = rgb(178, 132, 136)
		tuft_c = rgb(60, 56, 64)

	# Painterly light wash: lighter on top, a little deeper underneath.
	shade = 0.92 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
	col = col * shade[:, None]

	# Muzzle: pink-ish nose pad with a softer ring; nostrils.
	if variant == "Brown":
		ring = soft_ell((0, 2.08, 1.8), (0.4, 0.26, 0.29), 0.2) * is_head
		col = mix(col, rgb(240, 226, 204), ring)
	pad = soft_ell((0, 2.16, 1.82), (0.34, 0.16, 0.23), 0.2) * is_head
	col = mix(col, muzzle_c, pad)
	for sx in (-1, 1):
		nost = soft_ell((sx * 0.12, 2.2, 1.84), (0.05, 0.08, 0.035), 0.3) * is_head
		col = mix(col, muzzle_c * 0.6, nost)
	mouth = soft_ell((0, 2.12, 1.66), (0.22, 0.12, 0.012), 0.6) * is_head
	col = mix(col, muzzle_c * 0.7, 0.6 * mouth)

	# Eyes: big dark irises with a white highlight and a soft lid line, a thin dark
	# lid margin and an off-white sclera at the front and back corners (eye_whites).
	for s in (SIDES if eyes else ()):
		c = fp["eye" + s]
		e = soft_ell(c, (0.06, 0.085, 0.095), 0.12)
		col, iris = eye_whites(col, P, z, c, e, soft_ell, rgb(36, 28, 30))
		hl = soft_ell(c + np.array([0, 0.03, 0.035]), (0.04, 0.025, 0.025), 0.3)
		col = mix(col, rgb(252, 250, 246), hl * iris)
		lid = soft_ell(c + np.array([0, -0.005, 0.03]), (0.08, 0.11, 0.1), 0.1) * (1 - e)
		col = mix(col, col * 0.75, 0.5 * lid * smoothstep(c[2] + 0.04, c[2] + 0.09, z))

	# Inner ears: pink on the forward-facing side.
	ear = (region == "ear")
	inner = ear * smoothstep(0.2, 0.6, N[:, 1]) * smoothstep(0.62, 0.5, _len(np.stack([ax - 0.6, (y - 1.5) * 1.6, (z - 2.08) * 1.4], 1)) * 3.2)
	col = mix(col, rgb(240, 170, 170), 0.85 * inner)

	# Horns: ivory to a darker tip.
	horn = (region == "horn")
	ht = smoothstep(0.3, 0.5, ax) * smoothstep(2.38, 2.65, z)
	col = np.where(horn[:, None], mix(rgb(240, 230, 204), rgb(150, 130, 108), ht), col)

	# Hooves.
	hoof = smoothstep(0.215, 0.185, z)
	col = mix(col, rgb(84, 70, 66) * (0.9 + 0.15 * smoothstep(0, 0.2, z))[:, None], hoof)

	# Udder and teats.
	ud = (region == "udder") & (z < 0.98)
	col = np.where(ud[:, None], mix(rgb(240, 176, 176), rgb(226, 150, 156), smoothstep(0.9, 0.7, z)), col)

	# Tail tuft.
	tuft = (region == "tuft") | ((region == "tail") & (z < 1.12))
	col = np.where(tuft[:, None], tuft_c * (0.92 + 0.12 * smoothstep(0.8, 1.1, z))[:, None], col)
	return np.clip(col, 0, 1)


def paint_bull(parts, P, N, eyes=True):
	"""Deep brown-black coat with a warm sheen on the crest and back, a curly
	poll, slate muzzle, ivory horns with dark tips and a brass nose ring."""
	n = len(P)
	x, y, z = P[:, 0], P[:, 1], P[:, 2]
	ax = np.abs(x)
	nz = N[:, 2]
	D = np.stack([p.sdf(P) for p in parts], 1)
	region = np.array([p.region for p in parts])[np.argmin(D, 1)]
	pname = np.array([p.name for p in parts])[np.argmin(D, 1)]
	fp = feature_points(parts)

	def soft_ell(c, r, edge=0.25):
		q = _len((P - np.asarray(c)) / np.asarray(r))
		return smoothstep(1 + edge, 1 - edge, q)

	is_leg = np.isin(region, ["leg", "hoof"])
	is_head = np.isin(region, ["head", "fringe", "ear", "horn", "ring"]) | (y > 1.45) & (z > 1.45)
	col = np.tile(rgb(46, 33, 30), (n, 1))
	# Warm chestnut sheen over the crest, withers and back; deeper belly and legs.
	sheen = smoothstep(0.1, 0.9, nz) * smoothstep(1.6, 2.1, z)
	col = mix(col, rgb(108, 74, 54), 0.6 * sheen)
	col = mix(col, rgb(92, 64, 50), 0.35 * soft_ell((0, 0.8, 2.1), (0.6, 0.7, 0.4), 0.3))
	col = mix(col, rgb(40, 32, 32), 0.5 * smoothstep(1.1, 0.75, z) * (~is_leg))
	col = mix(col, rgb(44, 34, 34), 0.45 * is_leg * smoothstep(0.9, 0.4, z))
	# Soft muscle strokes on the shoulders and neck (painterly, low contrast).
	f = (y * 4.2 + 0.3 * np.sin(7 * z + 5 * ax)) % 1.0
	stroke = smoothstep(0.0, 0.25, f) * (1 - f) * smoothstep(0.2, 0.7, y) * smoothstep(1.4, 1.9, z) * (region == "torso")
	col = col * (1.0 + 0.1 * stroke)[:, None]
	# Curly poll: lighter rings of curls between the horns.
	poll = (pname == "fringe") | (soft_ell((0, 1.72, 2.34), (0.34, 0.22, 0.16), 0.2) > 0.5)
	curl = 0.5 + 0.5 * np.sin(38 * x) * np.sin(34 * y + 20 * z)
	col = np.where(poll[:, None], mix(rgb(96, 68, 52), rgb(128, 92, 66), 0.6 * curl), col)

	shade = 0.92 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
	col = col * shade[:, None]

	# Muzzle: slate-grey pad, darker nostrils.
	muzzle_c = rgb(104, 92, 96)
	pad = soft_ell((0, 2.14, 1.82), (0.37, 0.17, 0.24), 0.2) * is_head
	col = mix(col, muzzle_c, pad)
	for sx in (-1, 1):
		nost = soft_ell((sx * 0.13, 2.18, 1.84), (0.055, 0.08, 0.04), 0.3) * is_head
		col = mix(col, muzzle_c * 0.5, nost)
	mouth = soft_ell((0, 2.1, 1.66), (0.24, 0.12, 0.012), 0.6) * is_head
	col = mix(col, muzzle_c * 0.6, 0.6 * mouth)

	# Eyes with a faint warm rim so they read on the dark coat.
	for s in (SIDES if eyes else ()):
		c = fp["eye" + s]
		rim = soft_ell(c, (0.085, 0.115, 0.125), 0.12)
		col = mix(col, rgb(120, 84, 66), 0.6 * rim)
		e = soft_ell(c, (0.06, 0.085, 0.095), 0.12)
		col, iris = eye_whites(col, P, z, c, e, soft_ell, rgb(26, 20, 22))
		hl = soft_ell(c + np.array([0, 0.03, 0.035]), (0.04, 0.025, 0.025), 0.3)
		col = mix(col, rgb(252, 250, 246), hl * iris)

	ear = (region == "ear")
	inner = ear * smoothstep(0.2, 0.6, N[:, 1]) * smoothstep(0.62, 0.5, _len(np.stack([ax - 0.62, (y - 1.46) * 1.6, (z - 2.08) * 1.4], 1)) * 3.2)
	col = mix(col, rgb(160, 110, 104), 0.8 * inner)

	# Horns: ivory with a soft caramel base and a dark tip (by length along the horn).
	horn = (region == "horn")
	hb = np.stack([ax - 0.3, y - 1.52, z - 2.3], 1)
	along = _len(hb) / 0.8
	hc = mix(rgb(214, 190, 150), rgb(246, 238, 216), smoothstep(0.05, 0.35, along))
	hc = mix(hc, rgb(70, 58, 54), smoothstep(0.7, 1.0, along))
	col = np.where(horn[:, None], hc, col)

	# Brass nose ring.
	ring = (region == "ring")
	col = np.where(ring[:, None], mix(rgb(176, 132, 58), rgb(236, 200, 112), smoothstep(-0.2, 0.8, nz)), col)

	hoof = smoothstep(0.215, 0.185, z)
	col = mix(col, rgb(76, 68, 66) * (0.9 + 0.15 * smoothstep(0, 0.2, z))[:, None], hoof)

	tuft = (region == "tuft") | ((region == "tail") & (z < 1.12))
	col = np.where(tuft[:, None], rgb(36, 28, 28) * (0.92 + 0.12 * smoothstep(0.8, 1.1, z))[:, None], col)
	return np.clip(col, 0, 1)


def make_texture(parts, ob, variant, raster):
	P, N, M, X = raster
	img = np.zeros((TEX, TEX, 3))
	lid = M & (X[..., 0] > 0.5)
	body = M & ~lid
	img[body] = paint(parts, unwarp(P[body]), N[body], variant)
	if lid.any():
		img[lid] = paint_lids(parts, X[lid], variant)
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
		if name in LID_BONES:
			# At the eye's pivot, pointing out through the eye, Z up the face.
			h, t, zax = LIDS["bones"][name]
			eb = ad.edit_bones.new(name)
			eb.head = tuple(h)
			eb.tail = tuple(t)
			eb.align_roll(Vector(zax))
			eb.use_deform = True
			eb.parent = ad.edit_bones["Head"]
			eb.use_connect = False
			continue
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
	# Lid vertices: 100% on their lid bone (and nothing else is on the lid bones).
	for b, idx in LIDS["vbone"].items():
		A[idx] = 0.0
		A[idx, names.index(b)] = 1.0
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
TOE = 0.115 * SCALE * BODY_SY  # edge of the flat sole (hooves are stretched with the body)
HEEL = -TOE
SHIFT_MAX = 0.18 * SCALE  # how far a shoulder / hip may slide toward a far hoof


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
			b["Tail1"] = (Rx(-35 - 8 * math.cos(tau * (t - 0.2))) @ Ry(5 * math.sin(tau * t)), None)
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
		# Flinch, crouch (anticipation), stiff-legged launch, hang at the apex,
		# front-first landing, squash, rebound, settle.
		rise = k([(0, 0), (2, 0.03), (6, -0.24), (8, -0.2), (10, 0.3), (13, 0.82), (15, 0.74), (17, 0.14), (18, -0.02),
			(20, -0.26), (23, 0.05), (26, -0.02), (29, 0)])
		pitch = k([(0, 0), (2, 2), (6, -4), (9, 5), (12, 7.5), (15, 2), (17, -5), (20, -3), (23, 1.5), (26, -0.5), (29, 0)])
		b["Hips"] = (Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (6, -2.5), (12, 4), (17, -3), (21, 1), (29, 0)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Rx(arch * 0.8), None)
		neck = k([(0, 0), (2, 12), (4, 13), (7, -8), (10, 10), (13, 16), (16, 11), (19, -12), (23, 6), (26, -2), (29, 0)])
		shake = k([(0, 0), (19, 0), (21, 9), (23, -7), (25, 3.5), (27, -1), (29, 0)])
		b["Neck"] = (Rz(0.5 * shake) @ Rx(neck), None)
		head = k([(0, 0), (3, 10), (8, -10), (12, 12), (15, 20), (18, 4), (21, -14), (24, 4), (27, -1), (29, 0)])
		b["Head"] = (Rz(shake) @ Ry(-0.6 * shake) @ Rx(head), None)
		b["Jaw"] = (Rx(k([(0, 0), (10, 0), (13, -14), (16, -10), (19, -2), (22, 0), (29, 0)])), None)
		# Ears snap up and forward, flap in the air, flop on landing.
		ear = k([(0, 0), (2, 1), (10, 0.9), (13, 1.3), (17, 0.4), (20, -0.6), (23, 0.4), (26, -0.1), (29, 0)])
		b["EarL"] = (Rz(-22 * max(ear, 0)) @ Ry(30 * ear), None)
		b["EarR"] = (Rz(22 * max(ear, 0)) @ Ry(-30 * ear), None)
		# Tail: flicks straight up, whips back down after the landing.
		t1 = k([(0, 0), (3, -12), (8, -30), (12, -100), (15, -115), (18, -60), (21, -18), (25, -6), (29, 0)])
		t2 = k([(0, 0), (9, -10), (12, -45), (15, -40), (18, 15), (21, 18), (25, -4), (29, 0)])
		t3 = k([(0, 0), (10, 10), (13, -30), (16, -45), (19, 10), (22, 25), (26, -4), (29, 0)])
		sw = k([(0, 0), (17, 0), (20, 12), (23, -10), (26, 4), (29, 0)])
		b["Tail1"] = (Ry(sw) @ Rx(t1), None)
		b["Tail2"] = (Rx(t2), None)
		b["Tail3"] = (Rx(t3), None)

	@staticmethod
	def body_flee(b, t):
		tau = 2 * math.pi
		# Body pitch: nose up while the hinds push, nose down while the fronts push.
		b["Hips"] = (Rx(8.5 * math.cos(tau * (t - 0.28))), st(0, 0, -0.24 + 0.16 * math.cos(tau * (t - 0.88))))
		# Spine flexes in the gathered phase, extends in the stretched phase.
		b["Spine"] = (Rx(-4.5 * math.cos(tau * (t - 0.12))), None)
		b["Chest"] = (Rx(-4 * math.cos(tau * (t - 0.18))), None)
		b["Neck"] = (Rx(-32 - 7 * math.cos(tau * (t - 0.22))), None)
		b["Head"] = (Rx(20 + 5 * math.cos(tau * (t - 0.35))), None)
		b["Jaw"] = (Rx(-7 - 4 * math.cos(tau * (t - 0.4))), None)
		# Ears pinned back, flat against the head.
		flap = 4 * math.sin(tau * t * 2)
		b["EarL"] = (Rz(62 + flap) @ Ry(-12), None)
		b["EarR"] = (Rz(-62 - flap) @ Ry(12), None)
		# Tail up and streaming.
		b["Tail1"] = (Rx(-100 - 8 * math.cos(tau * (t - 0.2))) @ Ry(6 * math.sin(tau * t)), None)
		b["Tail2"] = (Rx(-12 - 14 * math.cos(tau * (t - 0.38))), None)
		b["Tail3"] = (Rx(-8 - 20 * math.cos(tau * (t - 0.55))), None)

	@staticmethod
	def body_struggle(b, f):
		n = CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		# Load the front, buck (rump up, hinds kick out behind), drop, little front hop.
		pitch = k([(0, 1), (4, -4), (8, -16), (11, -19), (14, -8), (16, 0), (18, 7), (20, 6), (22, 2)])
		rise = k([(0, 0), (4, -0.1), (8, 0.42), (11, 0.52), (14, 0.08), (16, -0.08), (18, 0.0), (20, 0.02), (22, -0.02)])
		roll = k([(0, 0), (6, -4), (11, 5), (15, 2), (19, -5), (22, -2)])
		b["Hips"] = (Ry(roll) @ Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (5, -2), (10, -6), (14, -2), (18, 3), (22, 1)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Rx(arch), None)
		side = k([(0, -10), (6, -26), (11, 6), (17, 28), (21, 8)])
		side2 = k([(0, -4), (8, -22), (13, 10), (19, 24), (23, 2)])
		nod = k([(0, 0), (5, 6), (9, -26), (12, -20), (17, 16), (20, 8)])
		hnod = k([(0, 0), (6, 4), (10, -12), (13, -16), (18, 18), (21, 6)])
		b["Neck"] = (Rz(side) @ Rx(nod), None)
		b["Head"] = (Rz(side2) @ Ry(-0.5 * side2) @ Rx(hnod), None)
		b["Jaw"] = (Rx(k([(0, -2), (8, -1), (11, -15), (15, -4), (18, -11), (21, -2)])), None)
		flap = k([(0, 0), (6, 10), (11, -12), (17, 12), (21, -6)])
		b["EarL"] = (Rz(55 + flap) @ Ry(-10 + flap), None)
		b["EarR"] = (Rz(-55 + flap) @ Ry(10 + flap), None)
		t1 = k([(0, -30), (6, -45), (10, -95), (13, -105), (17, -45), (21, -25)])
		sw = k([(0, 10), (6, -18), (12, 20), (18, -25), (22, 5)])
		b["Tail1"] = (Ry(sw) @ Rx(t1), None)
		b["Tail2"] = (Ry(k([(0, 18), (8, -20), (14, 24), (20, -22)])) @ Rx(k([(0, -10), (10, -30), (14, 10), (20, -15)])), None)
		b["Tail3"] = (Ry(k([(0, 22), (9, -26), (15, 28), (21, -26)])) @ Rx(k([(0, -5), (11, -35), (15, 20), (21, -10)])), None)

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
		b["Neck"] = (Rz(5 * math.sin(tau * t - 0.4)) @ Rx(-40 + 3.5 * lag), None)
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

	def stance(self, P, leg, key, g):
		"""Planted hoof with its centre at ground y = g. Returns (F, theta, shift)."""
		S = self.shoulder(P, leg)
		lim = 0.995 * self.reach[key]
		F0 = Vector((g + (leg["fet"][0] - leg["g"]), leg["fet"][1]))  # (y, z)
		s2 = Vector((S.y, S.z))
		if (F0 - s2).length <= lim:
			return F0, 0.0, Vector((0, 0))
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
		if clip == "Squint":
			return squint_basis(self.rig, f)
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
			air = k([(0, 0), (9, 0), (12, 1), (15, 1), (18, 0), (29, 0)])
			dy = (0.14 if fb == "F" else -0.12) * air
			dz = 0.0
			th_air = math.radians(-12 if fb == "F" else 8) * air
		else:  # Struggle
			n = CLIPS[clip]
			k = lambda pts: spline(f, pts, n)
			if fb == "B":
				lag = 0.6 if key == "BR" else 0.0  # the two hinds fire a hair apart
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				# Tuck forward (wind-up), fire back and up, snap back under.
				dy = kk([(0, 0), (5, 0), (7.5, 0.3), (9.5, -0.5), (11, -1.35), (12.5, -1.15), (14.5, -0.15), (16, 0), (22, 0)])
				dz = kk([(0, 0), (5, 0), (7.5, 0.25), (9.5, 0.35), (11, 0.55), (12.5, 0.45), (14.5, 0.05), (16, 0), (22, 0)])
				th_air = math.radians(kk([(0, 0), (5, 0), (7.5, -70), (9.5, -30), (11, 25), (12.5, 15), (14.5, -10), (16, 0), (22, 0)]))
			else:
				lag = 0.7 if key == "FR" else 0.0
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				dy = kk([(0, 0), (15, 0), (17, 0.12), (19, 0.2), (21, 0.02), (22, 0)])
				dz = kk([(0, 0), (15, 0), (17, 0.25), (19, 0.32), (21, 0.02), (22, 0)])
				th_air = math.radians(kk([(0, 0), (15, 0), (17, -55), (19, -70), (21, -10), (22, 0)]))
		Fp, thp, _ = self.stance(P, leg, key, leg["g"])
		par = leg["parent"]
		M = P[par] @ self.rig.rest[par].inverted()
		Fb = M @ Vector((leg["x"], leg["fet"][0], leg["fet"][1]))
		Fc = Vector((Fb.y + dy, Fb.z + dz))
		h = Fc.y - Fp.y
		if h <= 0:
			return Fp, thp
		w = ease(min(1.0, h / 0.25))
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
		act = bpy.data.actions.new(clip)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		n = CLIPS[clip]
		prevq = {}
		for f in range(n + 1):
			basis = self.pose(clip, f)
			for pb in arm.pose.bones:
				# Squint keys only the lid bones; no other clip keys them (open).
				if (pb.name in LID_BONES) != (clip == "Squint"):
					continue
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

def build_all():
	clear_scene()
	parts = build_parts()
	ob = build_mesh(parts)
	add_lids(parts, ob)
	unwrap(ob)
	raster = rasterize(ob, TEX)
	tex_paths = {v: make_texture(parts, ob, v, raster) for v in VARIANTS}
	mat = make_material(tex_paths[VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = build_armature()
	skin(parts, ob, arm)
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
	)
	prune_lid_channels(path)
	return path


def remove_actions():
	for a in list(bpy.data.actions):
		bpy.data.actions.remove(a)


def export_all(ob, arm, mat, anim, tex_paths):
	paths = []
	# Clip files: Holstein texture, exactly one action each. The bull plays
	# these same Cow_<Clip> files, so it writes no clip files of its own.
	set_variant_image(mat, tex_paths[VARIANTS[0]])
	for clip in ([] if BULL else CLIPS):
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
	lids_report = {}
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
		if not 1500 <= tris <= 3500:
			errors.append(f"{name}: {tris} triangles (want 1,500..3,500)")
		# Size limits (studs): R15 player is ~5.2 tall; cow ~7 long, ~4.1 at the back, horns ~4.8.
		# Bull: ~4.7 at the back, ~7.4 nose to rump, horns ~5.1.
		lim = (6.9, 8.3, 4.8, 5.5, 2.3, 3.6) if BULL else (6.4, 7.8, 4.4, 5.2, 2.0, 3.2)
		if not (lim[0] <= size[1] <= lim[1] and lim[2] <= size[2] <= lim[3] and lim[4] <= size[0] <= lim[5]):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside the expected range")
		ngroups = len(ob.vertex_groups)
		rows.append((name, tris, len(bones), ngroups, " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb))
		# Hoof checks on the variant files (Walk and Run), plus graze muzzle height.
		if name == f"{SPECIES}_{VARIANTS[0]}":
			gait_checks(arm, ob, speeds, errors)
		# Eyelids: on the first variant (every clip) and on the Squint clip file.
		if name in (f"{SPECIES}_{VARIANTS[0]}", f"{SPECIES}_Squint"):
			lids_report[name] = lid_checks(arm, ob, errors, name)
	if BULL and paths:
		cow_clips_on_bull(paths[0], errors)
	print()
	print(f"{'file':18} {'tris':>5} {'bones':>5} {'vgrp':>4} {'minZ':>6} {'size (x,y,z) Blender':>22} {'KB':>6}  actions")
	for r in rows:
		print(f"{r[0]:18} {r[1]:5d} {r[2]:5d} {r[3]:4d} {r[5]:6.3f} {r[6][0]:6.2f} {r[6][1]:6.2f} {r[6][2]:6.2f}  {r[7]:6.0f}  {r[4]}")
	if errors:
		print_lids(lids_report)
		print("\nERRORS:")
		for e in errors:
			print("  " + e)
		raise SystemExit(1)
	print_lids(lids_report)
	print("\nall checks passed")
	return rows


def cow_clips_on_bull(bull_path, errors):
	"""Play every Clips/Cow_<Clip>.glb (exported from the cow) on the re-imported
	bull: the clips must bind (same bone names) and keep the hooves on the ground."""
	clear_scene()
	bpy.ops.import_scene.gltf(filepath=bull_path)
	arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
	ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
	bull_bones = {b.name for b in arm.data.bones}
	print("\nCow clips on the bull:")
	for clip in CLIPS:
		path = os.path.join(OUT_CLIPS, f"{SPECIES}_{clip}.glb")
		if not os.path.exists(path):
			errors.append(f"cow clip file missing: {path}")
			continue
		objs, acts = set(bpy.data.objects), set(bpy.data.actions)
		bpy.ops.import_scene.gltf(filepath=path)
		new = [o for o in bpy.data.objects if o not in objs]
		cow_bones = {b.name for o in new if o.type == "ARMATURE" for b in o.data.bones}
		for o in new:
			bpy.data.objects.remove(o)
		act = [a for a in bpy.data.actions if a not in acts][0]
		if cow_bones != bull_bones:
			errors.append(f"Cow_{clip}: bone names differ from the bull's ({sorted(cow_bones ^ bull_bones)})")
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		ad = arm.animation_data or arm.animation_data_create()
		ad.action = act
		if hasattr(ad, "action_slot") and act.slots:
			ad.action_slot = act.slots[0]
		lows = []
		for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
			bpy.context.scene.frame_set(f)
			lows.append(eval_verts(ob)[:, 2].min())
		print(f"  Cow_{clip:10s} lowest z {min(lows):+.3f}, highest frame-min {max(lows):+.3f}")
		if min(lows) < (-0.15 if clip == "Run" else -0.1):
			errors.append(f"Cow_{clip} on the bull: mesh below ground ({min(lows):.3f})")
		if clip in ("Idle", "Walk", "Graze", "Exhausted") and max(lows) > 0.06:
			errors.append(f"Cow_{clip} on the bull: hooves leave the ground ({max(lows):.3f})")
		ad.action = None
	# The lids under every clip, the bull's own and the shared Cow clip files.
	rep = {"Cow clips on bull": lid_checks(arm, ob, errors, "Cow clips on the bull")}
	print_lids(rep)
	print()


def gait_checks(arm, ob, speeds, errors):
	co_rest = np.array([v.co[:] for v in ob.data.vertices])
	# glTF import is Y-up converted back to Z-up, so rest positions are in Blender axes.
	hoof_ids = {}
	for key, leg in LEGS.items():
		m = (co_rest[:, 2] < 0.05) & (np.abs(co_rest[:, 0] - leg["x"]) < 0.2 * SCALE) & (np.abs(co_rest[:, 1] - leg["g"]) < 0.25 * SCALE)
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
	muzzle = unwarp(co_rest)[:, 1] > 1.9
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
	if max(mz) > 0.25 * SCALE:
		errors.append(f"Graze: muzzle does not reach the grass (lowest z up to {max(mz):.2f})")
	if min(my) < front_y + 0.2:
		errors.append(f"Graze: muzzle not in front of the front hooves (y {min(my):.2f} vs {front_y:.2f})")


# ---------------------------------------------------------------------------
# Previews (Cycles, low samples; this machine has no GPU for EEVEE)
# ---------------------------------------------------------------------------

def setup_render(res, samples=20):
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
	k = SCALE * 1.08  # preview framing scale relative to the old toy-sized cow
	# Hide the source objects.
	for o in (ob, arm):
		o.hide_render = True
	setup_render((1600, 640), 24)
	cows = []
	xs = [-4.8 * k, -1.6 * k, 1.6 * k, 4.8 * k]
	lineup = [(v, -130) for v in VARIANTS]
	if BULL:
		# One variant: three-quarter front, side and three-quarter rear views.
		xs = [-4.6 * k, 0.2 * k, 5.0 * k]
		lineup = [(VARIANTS[0], a) for a in (-130, -90, -35)]
	for i, (v, ang) in enumerate(lineup):
		a2, b2 = variant_copy(ob, arm, tex_paths[v], v)
		a2.location = (xs[i], 0, 0)
		a2.rotation_euler = (0, 0, math.radians(ang))
		apply_basis(a2, {})
		cows.append((a2, b2))
	camera((0.6 * k, -20 * k, 3.2 * k), (0.6 * k, 0, 1.25 * k), lens=45)
	render(os.path.join(OUT_PREV, f"{PREFIX}_lineup.png"))
	for a2, b2 in cows:
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	# Motion contact sheet: 4 Walk frames on top, 4 Run frames below (side view).
	tiles = []
	a2, b2 = variant_copy(ob, arm, tex_paths[VARIANTS[0]], "M")
	sc.render.resolution_x, sc.render.resolution_y = 400, 320
	camera((9.5 * k, 0.35 * k, 1.25 * k), (0, 0.35 * k, 1.15 * k), lens=50)
	frames = [("Walk", f) for f in (0, 6, 12, 18)] + [("Run", f) for f in (0, 4, 7, 11)]
	for clip, f in frames:
		apply_basis(a2, anim.pose(clip, f))
		p = f"/tmp/{PREFIX}_tile_{clip}_{f}.png"
		render(p)
		tiles.append(p)
	grid_tiles(tiles, 400, 320, 4, os.path.join(OUT_PREV, f"{PREFIX}_motion.png"))
	# Graze: side and three-quarter views, two moments of the loop.
	tiles = []
	for f in (0, 48):
		apply_basis(a2, anim.pose("Graze", f))
		camera((9.5 * k, 0.35 * k, 1.25 * k), (0, 0.35 * k, 1.0 * k), lens=50)
		p = f"/tmp/{PREFIX}_graze_side_{f}.png"
		render(p)
		tiles.append(p)
		camera((6.0 * k, 7.5 * k, 2.6 * k), (0, 0.6 * k, 0.9 * k), lens=50)
		p = f"/tmp/{PREFIX}_graze_34_{f}.png"
		render(p)
		tiles.append(p)
	grid_tiles(tiles, 400, 320, 4, os.path.join(OUT_PREV, f"{PREFIX}_graze.png"))
	# Scale shot: the cow beside a 5.2-stud capsule player (not exported).
	apply_basis(a2, {})
	player = capsule_player(0.0, 6.4)
	sc.render.resolution_x, sc.render.resolution_y = 960, 540
	camera((19.0, 1.9, 2.8), (0.0, 1.9, 2.4), lens=50)
	render(os.path.join(OUT_PREV, f"{PREFIX}_scale.png"))
	bpy.data.objects.remove(player)
	if extra:
		# Debug renders (not committed): close-ups and the other clips.
		sc.render.resolution_x, sc.render.resolution_y = 640, 480
		camera((9.5 * k, 0.35 * k, 1.25 * k), (0, 0.35 * k, 1.15 * k), lens=50)
		for clip, f in (("Graze", 0), ("Idle", 0)):
			apply_basis(a2, anim.pose(clip, f))
			render(f"/tmp/{PREFIX}_side_{clip}.png")
		apply_basis(a2, {})
		camera((3.2 * k, 5.2 * k, 2.6 * k), (0, 1.5 * k, 1.6 * k), lens=50)
		render(f"/tmp/{PREFIX}_face.png")
		camera((-4.5 * k, -6.5 * k, 3.0 * k), (0, -0.2 * k, 1.0 * k), lens=45)
		render(f"/tmp/{PREFIX}_rear.png")


def squint_preview(ob, arm, anim, tex_paths, variants, out):
	"""Head close-ups, three-quarter front: rest pose | Squint's last frame, one row per variant."""
	sc = bpy.context.scene
	for o in (ob, arm):
		o.hide_render = True
	setup_render((450, 250), 16)
	fr = LIDS["frames"]
	E = fr["R"]["E"]  # the eye on the camera side
	sep = float(np.linalg.norm(fr["R"]["E"] - fr["L"]["E"]))  # frame by the eyes' spacing
	tgt = Vector((0.3 * E[0], E[1] + 0.2 * sep, E[2] - 0.08 * sep))
	d = Vector((0.6, 1.0, 0.18)).normalized()
	tiles = []
	for v in variants:
		a2, b2 = variant_copy(ob, arm, tex_paths[v], "Q" + v)
		for name, basis in (("rest", {}), ("squint", anim.pose("Squint", SQUINT_N))):
			apply_basis(a2, basis)
			camera(tgt + d * 3.0 * sep, tgt, lens=50)
			p = f"/tmp/{PREFIX}_sq_{v}_{name}.png"
			render(p)
			tiles.append(p)
		bpy.data.objects.remove(b2)
		bpy.data.objects.remove(a2)
	grid_tiles(tiles, 450, 250, 2, out)


ACTION_FRAMES = [
	("Startle", (6, 10, 13, 17, 20), "side"),
	("Flee", (0, 3, 5, 8, 10), "side"),
	("Struggle", (5, 9, 11, 14, 18), "34"),
	("Exhausted", (0, 4, 9, 27, 54), "34"),
]


def action_sheet(ob, arm, anim, tex_paths, out=None):
	"""Contact sheet of the chase clips: one row per clip, 5 frames each."""
	sc = bpy.context.scene
	for o in (ob, arm):
		o.hide_render = True
	setup_render((360, 270), 14)
	a2, b2 = variant_copy(ob, arm, tex_paths[VARIANTS[0]], "A")
	tiles = []
	for clip, frames, view in ACTION_FRAMES:
		if view == "side":
			camera((19.0, 0.4, 2.6), (0, 0.4, 2.2), lens=42)
		else:
			camera((11.5, 13.5, 4.2), (0, 0.4, 1.9), lens=40)
		for f in frames:
			apply_basis(a2, anim.pose(clip, f))
			p = f"/tmp/{PREFIX}_act_{clip}_{f}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, 360, 270, 5, out or os.path.join(OUT_PREV, f"{PREFIX}_action.png"))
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


def main():
	args = sys.argv[1:]
	parts, ob, arm, mat, anim, tex_paths = build_all()
	if "--squint" in args:
		# Fast iteration on the eyelids: no export, only the squint close-ups.
		squint_preview(ob, arm, anim, tex_paths, SQUINT_PREVIEW, os.path.join(OUT_PREV, f"{PREFIX}_squint.png"))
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
		parts, ob, arm, mat, anim, tex_paths = build_all()
		squint_preview(ob, arm, anim, tex_paths, SQUINT_PREVIEW, os.path.join(OUT_PREV, f"{PREFIX}_squint.png"))
	print(f"Ground speed: Walk {speeds['Walk']:.2f} studs/s, Run {speeds['Run']:.2f} studs/s, Flee {speeds['Flee']:.2f} studs/s")
	print("Clip lengths: " + ", ".join(f"{c} {CLIPS[c]} frames ({CLIPS[c] / FPS:.2f} s{'' if c in ONESHOT else ', loop'})" for c in CLIPS))


if __name__ == "__main__":
	main()
