"""Farmerville goat generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/goat.py              # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/goat.py --preview    # ...and the lineup / motion / graze / scale / action previews
    /tmp/bvenv/bin/python assets/blender/goat.py --action     # chase-clip contact sheet only (no export)

Follows assets/blender/ANIMAL_SPEC.md (adapted from cow.py / sheep.py). Size
next to a Roblox R15 player (5.2 studs): a stocky, short-legged farm goat
(Boer / Nigerian Dwarf build), about 2.4 studs at the back (withers / hip
points), 3.9 long (nose to tail tip), 3.45 to the horn tips, 1.1 wide; the
legs below the belly are about 1.1 studs, a little shorter than the barrel is
deep. Authored in studs; the legs are shortened by a smooth vertical warp of
the leg span (see LEG_DROP).

Mesh: a signed distance field (lean barrel with withers and hip points, deep
brisket, slim upright neck, long wedge face, small horns curving back from the
poll, a goatee beard on the jaw, ears held out sideways, a short upright tail,
short sturdy legs), polygonised with surface nets, smoothed and decimated to
2,600 triangles. Hoof soles are cut flat at z = 0.

Texture: smart-UV unwrap (face enlarged); every texel painted from its rest
position: soft coat with faint hair strokes and a light-top wash, amber eyes
with the goat's horizontal pupil, ridged grey horns with darker tips, beard,
pink inner ears, dark hooves. Variants (colour only):
    White    white coat, pinkish muzzle
    Brown    chamois brown: dark dorsal stripe, face stripes, black lower legs
    Black    black coat with warm highlights and a brown muzzle
    Pied     white with big black patches and a black head with a white blaze

Rig: the shared 24-bone quadruped armature (+ Jaw under Head; the beard
follows the jaw).
Eyelids (sheep_goat_pig_lids.py): an upper and a lower lid per eye in the same
Body mesh (thin skin-coloured shells with a dark lash rim, own UV islands),
weighted 100 % to four extra deform bones under Head: LidL, LidR (upper),
LidLowL, LidLowR (lower), with their heads at the lid pivot behind each eye.
At rest the lids are tucked just under the skin, so the open eye looks as
before; only the Squint clip keys them, and Squint keys nothing else.

Clips (24 fps, first frame == last frame, in place):
    Idle   frames 0..72   breathing, look around, ear flicks, bursts of tail wagging
    Walk   frames 0..24   four-beat lateral walk (LH, LF, RH, RF)
    Run    frames 0..14   springy canter with a short suspension
    Graze  frames 0..96   head down at the grass in front of the hooves, nibbling, chewing
  Chase clips:
    Startle   frames 0..34 (1.42 s, NOT looped; starts and ends at the stand)
              flinch, crouch, then two stiff-legged pronks (legs locked
              straight, back arched, head tucked, tail flagged up; ~1.05 and
              ~0.7 studs, the second with a twist), springy landing, head toss
    Flee      frames 0..12 (0.5 s)  flat-out bounding gallop, long suspension,
              ears pinned back, tail flagged up
    Struggle  frames 0..24 (1 s)    rear up pawing with the forelegs, a hard
              downward horn butt, then a buck with both hinds kicking out
    Exhausted frames 0..72 (3 s)    head low, 4 heavy breaths, weight shifting
  Standoff clip:
    Squint    frames 0..48 (2 s, NOT looped)  lid bones only: the lids come out
              from under the skin and ease slowly into a hard squint (upper lids
              over ~49 % of the eye height, stopping on the bar pupil so a slit of it shows; lower lids rise ~20 %; tilted inner corner down = angry
              brow; lower lids rise a little) by frame 30, then hold perfectly
              still to frame 48 (the game freezes on the last frame).
Legs are solved with 2-bone IK every frame so planted hooves do not slide.

Ground speeds (studs per second at normal playback):
    Walk   1.46 studs/s   (24-frame loop, 0.95 stud hoof excursion, duty 0.65)
    Run    5.83 studs/s   (14-frame loop, 1.36 stud hoof excursion, duty 0.40)
    Flee   9.09 studs/s   (12-frame loop, 1.50 stud hoof excursion, duty 0.33)

Orientation: the goat looks along +Y in Blender (= -Z, Roblox forward, after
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

SPECIES = "Goat"
VARIANTS = ["White", "Brown", "Black", "Pied"]
FPS = 24
TEX = 512
VOXEL = 0.02
TARGET_TRIS = 2600

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]
CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 34, "Flee": 12, "Struggle": 24, "Exhausted": 72,
	"Squint": lidkit.SQUINT_FRAMES}
ONESHOT = {"Startle", "Squint"}  # not looped (Startle: frame 0 and the last frame are both the neutral stand)
BODY_CLIPS = {c: n for c, n in CLIPS.items() if c != "Squint"}
# Eyelids (see sheep_goat_pig_lids.py): painted-eye radii (the dark ring around the iris) and tuning.
EYE_RADII = (0.045, 0.06, 0.058)
LID_CFG = dict(depth=0.12, cover=0.49, low_rise=0.2)  # the goat's bar pupil sits mid-eye: the upper lid stops on it, a slit of it shows
LIDS = None  # LidSet of the current build
PREVIEW_VARIANTS = ("White", "Black")  # light / dark variant for the squint preview
PREVIEW_CAM = (0.6, 1.25, 0.2)  # camera offset from the eyes' midpoint (3/4 front)
PREVIEW_AIM = (0, 0.05, -0.02)
LID_RASTER = None

# Gait parameters (excursion = how far a planted hoof travels under the body).
# exc / lift are in studs (final size).
WALK = dict(duty=0.65, exc=0.95, lift=0.24, flex=50, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75})
GRAZE = dict(spine=-1.5, chest=-3.0, chest_z=0.0, neck=-82, neck_fwd=0.2, head=18, stretch=0.36)
RUN = dict(duty=0.40, exc=1.36, lift=0.42, flex=75, phase={"BL": 0.0, "BR": 0.20, "FL": 0.26, "FR": 0.46})
# Flee: springy bounding gallop with a long gathered suspension after the front pair.
FLEE = dict(duty=0.33, exc=1.5, lift=0.56, flex=100, phase={"BL": 0.0, "BR": 0.10, "FL": 0.38, "FR": 0.48})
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

LEG_X = 0.3
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)

# ---------------------------------------------------------------------------
# Design space -> final (stud) space.
#
# The goat is authored directly in studs: `warp` is a plain uniform scale
# (SCALE = 1), kept so the shared code (paint, weights, checks) reads like the
# cow's and the horse's.
# ---------------------------------------------------------------------------

SCALE = 1.0
BODY_SY = 1.0


def _ss(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


# Short legs: everything above the belly drops by LEG_DROP, the leg span between
# the fetlocks and the belly line is compressed smoothly (the body, head and
# hooves keep their shape). The model is designed in the original long-legged
# space; paint, weights and the SDF are evaluated there (unwarp), the mesh,
# bones and clips live in final space (warp).
LEG_DROP = 0.55
WZ0, WZ1 = 0.18, 1.66  # compression band (design z)


def _drop(z):
	return z - LEG_DROP * _ss(WZ0, WZ1, z)


def warp(P):
	Q = np.array(P, float) * SCALE
	Q[..., 2] = _drop(Q[..., 2])
	return Q


def unwarp(Q):
	P = np.array(Q, float) / SCALE
	zf = P[..., 2].copy()
	z = zf + LEG_DROP * _ss(WZ0, WZ1, zf)  # fixed-point (contraction, slope < 0.6)
	for _ in range(40):
		z = zf + LEG_DROP * _ss(WZ0, WZ1, z)
	P[..., 2] = z
	return P


def final_bone_table():
	"""bone_table() mapped to final space."""
	return {n: (tuple(warp(h)), tuple(warp(t)), p) for n, (h, t, p) in bone_table().items()}

FRONT = dict(shoulder=(0.76, 2.3), knee=(0.84, 1.2), fet=(0.78, 0.17), hoof=0.8)
BACK = dict(shoulder=(-1.0, 2.42), knee=(-1.22, 1.08), fet=(-1.08, 0.17), hoof=-1.06)
HEAD_P = (0, 1.48, 3.22)  # Head bone head


def bone_table():
	"""name -> (head, tail, parent)."""
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.95, 2.4), (0, -0.15, 2.42), "Root"),
		"Spine": ((0, -0.15, 2.42), (0, 0.45, 2.44), "Hips"),
		"Chest": ((0, 0.45, 2.44), (0, 0.88, 2.5), "Spine"),
		"Neck": ((0, 0.88, 2.5), HEAD_P, "Chest"),
		"Head": (HEAD_P, (0, 2.3, 2.95), "Neck"),
		"Jaw": ((0, 1.9, 2.98), (0, 2.3, 2.9), "Head"),
		# Short tail that stands up.
		"Tail1": ((0, -1.36, 2.78), (0, -1.47, 2.96), "Hips"),
		"Tail2": ((0, -1.47, 2.96), (0, -1.52, 3.1), "Tail1"),
		"Tail3": ((0, -1.52, 3.1), (0, -1.53, 3.22), "Tail2"),
	}
	for s, sx in SIDES.items():
		B["Ear" + s] = ((sx * 0.15, 1.56, 3.4), (sx * 0.5, 1.5, 3.32), "Head")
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
	wh = np.clip((0.0 - y) / 0.8, 0, 1)
	wc = np.clip((y - 0.2) / 0.45, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(3.0, 2.92, P[:, 2]) * smoothstep(1.88, 2.02, P[:, 1])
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


def horn_pts(sx):
	"""Horn centre line: up from the poll, sweeping back in a gentle curve."""
	return [(sx * 0.09, 1.6, 3.42), (sx * 0.115, 1.52, 3.68), (sx * 0.145, 1.38, 3.87), (sx * 0.175, 1.2, 3.96), (sx * 0.2, 1.05, 3.94)]


HORN_R = [0.088, 0.074, 0.058, 0.042, 0.026]


def build_parts():
	B = bone_table()
	parts = []
	add = parts.append
	# Torso: lean barrel, a deep chest, a sharp-ish spine line with withers and hip points.
	add(Part("barrel", lambda P: sd_roundbox(P, (0, -0.15, 2.3), (0.47, 1.25, 0.5), 0.38), 0, torso_w, "torso"))
	add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.1, 2.04), (0.5, 0.95, 0.42)), 0.22, torso_w, "torso"))
	add(Part("brisket", lambda P: sd_ellipsoid(P, (0, 0.78, 2.12), (0.38, 0.34, 0.44)), 0.15, torso_w, "torso"))
	add(Part("withers", lambda P: sd_ellipsoid(P, (0, 0.62, 2.7), (0.28, 0.42, 0.2)), 0.14, torso_w, "torso"))
	add(Part("hipbump", lambda P: sd_ellipsoid(P, (0, -0.95, 2.72), (0.36, 0.4, 0.2)), 0.14, torso_w, "torso"))
	# Neck: slim, held up.
	na, nb = (0, 0.8, 2.45), (0, 1.44, 3.18)

	def neck_w(P):
		t = seg_t(P, na, nb)
		wc = np.clip(1 - t / 0.4, 0, 1)
		wh = np.clip((t - 0.82) / 0.18, 0, 1) * 0.5
		return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
	add(Part("neck", lambda P: sd_roundcone(P, na, nb, 0.35, 0.21), 0.12, neck_w, "torso"))
	# Head: a long wedge, broad forehead, slim muzzle.
	add(Part("skull", lambda P: sd_ellipsoid(P, (0, 1.6, 3.3), (0.2, 0.27, 0.21)), 0.08, head_w, "head"))
	add(Part("face", lambda P: sd_roundcone(P, (0, 1.72, 3.24), (0, 2.2, 2.99), 0.16, 0.1), 0.08, head_w, "head"))
	add(Part("nose", lambda P: sd_ellipsoid(P, (0, 2.24, 2.97), (0.11, 0.1, 0.095)), 0.06, head_w, "head"))
	add(Part("cheek", lambda P: sd_ellipsoid(P, (0, 1.82, 3.12), (0.17, 0.24, 0.13)), 0.07, head_w, "head"))
	# Beard: a soft goatee hanging under the chin (moves with the jaw).
	add(Part("beard", lambda P: sd_roundcone(P, (0, 2.03, 2.9), (0, 1.97, 2.6), 0.07, 0.03), 0.06,
		lambda P: {"Jaw": 0.7 * np.ones(len(P)), "Head": 0.3 * np.ones(len(P))}, "beard"))
	for s, sx in SIDES.items():
		hp = horn_pts(sx)

		def horn_sdf(P, hp=hp):
			d = None
			for i in range(len(hp) - 1):
				v = sd_roundcone(P, hp[i], hp[i + 1], HORN_R[i], HORN_R[i + 1])
				d = v if d is None else np.minimum(d, v)
			return d
		add(Part("horn" + s, horn_sdf, 0.03, const_w(Head=1), "horn"))
		# Ears: long, held out sideways and a little down.
		ea = Vector(B["Ear" + s][0])
		eb = Vector(B["Ear" + s][1])
		erot = rot_z(-sx * 8) @ rot_y(sx * 22)
		ec = (sx * 0.33, 1.54, 3.36)
		add(Part("ear" + s, (lambda ec, erot: lambda P: sd_ellipsoid(P, ec, (0.18, 0.06, 0.07), erot))(ec, erot), 0.03,
			(lambda a, b, bn: lambda P: (lambda t: {bn: smoothstep(0.0, 0.35, t), "Head": 1 - smoothstep(0.0, 0.35, t)})(seg_t(P, a, b)))(ea, eb, "Ear" + s),
			"ear"))
	# Tail: short, upright, a flat little flag.
	t0, t1, t2, t3 = B["Tail1"][0], B["Tail1"][1], B["Tail2"][1], B["Tail3"][1]
	add(Part("tail1", lambda P: sd_roundcone(P, t0, t1, 0.09, 0.08), 0.06, chain_w(t0, t1, "Tail1", parent="Hips", child="Tail2"), "tail"))
	add(Part("tail2", lambda P: sd_roundcone(P, t1, t2, 0.08, 0.065), 0.03, chain_w(t1, t2, "Tail2", parent="Tail1", child="Tail3"), "tail"))
	add(Part("tail3", lambda P: sd_roundcone(P, t2, t3, 0.065, 0.04), 0.03, chain_w(t2, t3, "Tail3", parent="Tail2"), "tail"))
	# Legs: long and fine-boned.
	for s, sx in SIDES.items():
		x = sx * LEG_X
		for fb, L, par, r_top in (("F", FRONT, "Chest", 0.19), ("B", BACK, "Hips", 0.22)):
			n = f"Leg{fb}{s}_"
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
			if fb == "B":
				add(Part("thigh" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.25, 0.38, 0.46)))((x * 1.05, -1.02, 2.04)), 0.12,
					const_w(**{par: 0.55, up: 0.45}), "torso"))
			else:
				add(Part("forearm" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.18, 0.21, 0.34)))((x * 1.02, 0.8, 1.7)), 0.1,
					const_w(**{par: 0.3, up: 0.7}), "torso"))

			def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
				t = seg_t(P, sh, kn)
				wp = np.clip(1 - t / 0.4, 0, 1)
				wl = 0.5 * np.clip((t - 0.82) / 0.18, 0, 1)
				return {par: wp, up: 1 - wp - wl, lo: wl}
			add(Part("upper" + fb + s, (lambda sh, kn, r: lambda P: sd_roundcone(P, sh, kn, r, 0.096))(sh, kn, r_top), 0.1, upper_w, "leg"))
			add(Part("lower" + fb + s, (lambda kn, fe: lambda P: sd_roundcone(P, kn, fe, 0.088, 0.072))(kn, fe), 0.04,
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
	lo = (-0.85, -1.75, -0.05)
	hi = (0.85, 2.5, 4.25)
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
		if c.y > 1.4 and c.z > 2.85:
			s = 1.9 if c.y > 1.7 else 1.5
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


def rgb(*c):
	return np.array(c, float) / 255.0


def mix(a, b, t):
	t = np.asarray(t)[..., None] if np.ndim(t) else t
	return a * (1 - t) + b * t


def feature_points(parts):
	"""Eye centres on the head surface (found by marching out from the skull)."""
	pts = {}
	for s, sx in SIDES.items():
		o = np.array([sx * 0.04, 1.74, 3.3])
		d = np.array([sx * 0.82, 0.4, 0.14])
		d /= np.linalg.norm(d)
		ts = np.linspace(0, 0.5, 501)
		P = o + ts[:, None] * d
		f = full_sdf(parts, P)
		i = int(np.argmax(f > 0))
		pts["eye" + s] = P[i]
		pts["eyedir" + s] = d
	return pts


VARIANT_COLS = {
	# coat, nose, hoof
	"White": (rgb(242, 238, 228), rgb(214, 170, 164), rgb(110, 98, 92)),
	"Brown": (rgb(168, 108, 64), rgb(92, 66, 56), rgb(56, 46, 44)),
	"Black": (rgb(62, 56, 60), rgb(48, 42, 46), rgb(46, 40, 42)),
	"Pied": (rgb(242, 238, 228), rgb(70, 62, 64), rgb(56, 48, 48)),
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
	coat, nose_c, hoof_c = VARIANT_COLS[variant]

	def soft_ell(c, r, edge=0.25):
		q = _len((P - np.asarray(c)) / np.asarray(r))
		return smoothstep(1 + edge, 1 - edge, q)

	is_leg = np.isin(region, ["leg", "hoof"])
	is_head = np.isin(region, ["head", "ear", "beard", "horn"])
	col = np.tile(coat, (n, 1))
	dark = rgb(54, 48, 52)
	if variant == "White":
		col = mix(col, rgb(226, 218, 204), 0.4 * smoothstep(0.9, 0.3, z) * is_leg)
	elif variant == "Brown":
		# Chamois-style: dark dorsal stripe, black lower legs and belly, dark face stripes.
		stripe = smoothstep(0.16, 0.05, ax) * smoothstep(2.6, 2.75, z) * (region == "torso") * smoothstep(1.0, 0.6, y)
		col = mix(col, rgb(70, 50, 42), 0.85 * stripe)
		col = mix(col, rgb(196, 140, 92), 0.35 * smoothstep(0.2, 0.9, nz) * (region == "torso"))
		col = mix(col, dark, smoothstep(1.15, 0.9, z) * is_leg)
		col = mix(col, rgb(80, 56, 44), 0.7 * smoothstep(-0.4, -0.85, nz) * (region == "torso"))
		for sx in (-1, 1):
			fs = soft_ell((sx * 0.1, 1.95, 3.18), (0.07, 0.42, 0.1), 0.3) * (region == "head")
			col = mix(col, rgb(70, 50, 42), 0.8 * fs)
		col = mix(col, rgb(70, 50, 42), (region == "ear") * smoothstep(0.2, -0.3, N[:, 1]))
	elif variant == "Black":
		col = mix(col, rgb(96, 84, 82), 0.35 * smoothstep(0.3, 0.95, nz))
		col = mix(col, rgb(120, 96, 80), 0.5 * soft_ell((0, 2.2, 3.0), (0.2, 0.2, 0.16), 0.3) * (region == "head"))
	else:  # Pied: white with big soft black patches and a black head
		rng = random.Random(5)
		field = np.zeros(n)
		blobs = [((0.4, 0.3, 2.5), 0.4), ((-0.4, -0.4, 2.45), 0.45), ((0.35, -0.95, 2.6), 0.35),
			((-0.3, 0.75, 2.3), 0.3), ((0.0, -0.1, 2.8), 0.3), ((0.32, 1.1, 2.9), 0.25), ((-0.3, -1.1, 2.0), 0.3)]
		for c, r in blobs:
			c = np.array(c) + np.array([rng.uniform(-0.03, 0.03) for _ in range(3)])
			field = np.maximum(field, 1 - _len((P - c) / np.array([r, r * 1.3, r])))
		patch = smoothstep(0.03, 0.09, field) * smoothstep(1.2, 1.5, z)
		patch = np.maximum(patch, is_head * (1 - soft_ell((0, 2.05, 3.15), (0.09, 0.5, 0.14), 0.3)))
		col = mix(col, dark, patch)
	# Short-hair strokes: very soft, long, along the body (no noise).
	f = (y * 7.5 + 0.35 * np.sin(11 * z + 5 * ax) + 0.2 * np.sin(17 * z - 9 * y)) % 1.0
	strand = smoothstep(0.0, 0.25, f) * (1 - f)
	col = col * (0.98 + 0.035 * strand * (region == "torso"))[:, None]
	# Painterly light wash: lighter on top, a little deeper underneath.
	shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
	col = col * shade[:, None]

	# Muzzle: soft nose pad, nostrils, mouth line.
	hd = (region == "head")
	pad = soft_ell((0, 2.33, 2.99), (0.09, 0.07, 0.07), 0.3) * hd
	col = mix(col, nose_c, 0.8 * pad)
	for sx in (-1, 1):
		nost = soft_ell((sx * 0.045, 2.335, 3.0), (0.022, 0.025, 0.018), 0.4) * hd
		col = mix(col, nose_c * 0.5, nost)
	mouth = soft_ell((0, 2.28, 2.905), (0.09, 0.07, 0.007), 0.6) * hd
	col = mix(col, nose_c * 0.55, 0.7 * mouth)

	# Eyes: amber iris with the goat's horizontal pupil, a white highlight, a soft lid,
	# and an off-white sclera at the front and back corners (the iris sits a little
	# toward the nose, glaring ahead), so white stays visible in the squint slit.
	for s in SIDES:
		c = fp["eye" + s]
		e = soft_ell(c, (0.04, 0.052, 0.05), 0.14)
		q = _len((P - c) / np.array([0.04, 0.052, 0.05]))
		scl = rgb(242, 238, 228) * (1 - 0.1 * smoothstep(0.6, 1.0, q) - 0.06 * smoothstep(c[2], c[2] + 0.04, z))[:, None]
		col = mix(col, scl, e)
		ic = c + np.array([0, 0.052 * 0.1, 0])
		iris = soft_ell(ic, (0.04, 0.052 * 0.62, 0.05 * 1.02), 0.1)
		col = mix(col, rgb(196, 146, 52), iris)
		col = mix(col, rgb(150, 98, 30), iris * soft_ell(ic, (0.04, 0.052 * 0.62, 0.05), 0.5) * 0.4)
		pup = soft_ell(ic, (0.04, 0.026, 0.013), 0.25)
		col = mix(col, rgb(30, 24, 26), pup)
		ring = soft_ell(c, (0.045, 0.06, 0.058), 0.08) * (1 - e)
		col = mix(col, rgb(40, 32, 32), 0.75 * ring)
		hl = soft_ell(c + np.array([0, 0.016, 0.02]), (0.025, 0.014, 0.014), 0.3)
		col = mix(col, rgb(252, 250, 246), hl * iris)

	# Inner ears: pink on the forward/underside.
	ear = (region == "ear")
	inner = ear * smoothstep(0.1, 0.6, N[:, 1] - 0.4 * nz) * smoothstep(0.5, 0.25, _len(np.stack([(ax - 0.35) * 0.9, (y - 1.54) * 2.4, (z - 3.35) * 2.4], 1)))
	ear_in = rgb(236, 170, 168) if variant == "White" else rgb(150, 104, 100)
	col = mix(col, ear_in, 0.75 * inner)

	# Beard: a little deeper than the coat, with soft strands.
	beard = (region == "beard")
	bc = coat * 0.82 if variant != "Pied" else dark * 1.1
	col = np.where(beard[:, None], mix(bc, bc * 0.85, smoothstep(2.85, 2.6, z)), col)

	# Horns: grey-horn with soft growth ridges, darker tips.
	horn = (region == "horn")
	ht = smoothstep(3.55, 3.98, z)
	ridge = 0.5 + 0.5 * np.sin(z * 55 - y * 20)
	hcol = mix(rgb(184, 170, 148), rgb(110, 98, 88), ht) * (0.92 + 0.08 * ridge)[:, None]
	col = np.where(horn[:, None], hcol, col)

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
SHIFT_MAX = 0.14  # how far a shoulder / hip may slide toward a far hoof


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
			# Goat tail: still, then quick bursts of wagging.
			burst = self.pulse(t, 0.5, 0.1) + 0.7 * self.pulse(t, 0.12, 0.06)
			wag = math.sin(tau * t * 24)
			b["Tail1"] = (Ry(4 * sw + 26 * burst * wag) @ Rx(-8 * burst), None)
			b["Tail2"] = (Ry(14 * burst * math.sin(tau * t * 24 - 0.8)), None)
			b["Tail3"] = (Ry(10 * burst * math.sin(tau * t * 24 - 1.6)), None)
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
			b["Tail1"] = (Rx(-10 + 8 * math.cos(tau * (t - 0.2))) @ Ry(5 * math.sin(tau * t)), None)
			b["Tail2"] = (Rx(-4 + 6 * math.cos(tau * (t - 0.35))), None)
			b["Tail3"] = (Rx(-2 + 8 * math.cos(tau * (t - 0.5))), None)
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
		# Flinch, a quick crouch, then two stiff-legged pronks (all four legs
		# locked straight, back arched, head tucked, tail flagged up), the second
		# lower with a twist in the air, a springy landing and a defiant head toss.
		rise = k([(0, 0), (2, -0.05), (5, -0.17), (6.5, -0.12), (8.5, 0.55), (11, 1.05), (13, 0.62), (14.8, 0.0),
			(16, -0.12), (17.5, 0.3), (19.5, 0.72), (21.5, 0.32), (23, 0.0), (24.5, -0.16), (27, 0.03), (30, -0.02), (34, 0)])
		pitch = k([(0, 0), (2, 3), (5, -2), (8, 4), (11, 0), (14, -3), (16, 1), (19, 2), (22, -3), (25, -1), (28, 1), (34, 0)])
		yaw = k([(0, 0), (16, 0), (19.5, 9), (23, 6), (27, 1), (34, 0)])
		b["Hips"] = (Rz(yaw) @ Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (4, 2), (9, 6), (12, 7), (15, 1), (18, 6), (21, 5), (24, 0), (28, 1), (34, 0)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Rz(-0.4 * yaw) @ Rx(-1.3 * arch), None)
		neck = k([(0, 0), (2, 12), (5, 8), (9, -6), (12, -10), (15, 4), (18, -6), (21, -8), (24, 6), (27, 14), (30, 2), (34, 0)])
		toss = k([(0, 0), (25, 0), (27, 10), (29, -8), (31, 3), (34, 0)])
		b["Neck"] = (Rz(-0.5 * yaw) @ Rx(neck), None)
		head = k([(0, 0), (2, 10), (6, 2), (10, -10), (14, 0), (18, -8), (22, -4), (25, -16), (27, 16), (30, -4), (34, 0)])
		b["Head"] = (Rz(toss) @ Rx(head), None)
		b["Jaw"] = (Rx(k([(0, 0), (2, -6), (4, -12), (7, -3), (10, 0), (26, 0), (27.5, -10), (30, -2), (34, 0)])), None)
		ear = k([(0, 0), (2, 1), (8, 0.6), (11, 1.2), (14, 0.2), (19, 1.0), (23, -0.6), (26, 0.5), (30, -0.1), (34, 0)])
		b["EarL"] = (Rz(-20 * max(ear, 0)) @ Ry(30 * ear), None)
		b["EarR"] = (Rz(20 * max(ear, 0)) @ Ry(-30 * ear), None)
		# Tail flagged straight up and quivering, then a fast wag.
		flag = k([(0, 0), (2, -22), (6, -26), (11, -30), (16, -24), (20, -30), (25, -12), (30, -3), (34, 0)])
		wag = k([(0, 0), (24, 0), (25.5, 25), (27, -25), (28.5, 22), (30, -16), (31.5, 8), (34, 0)])
		b["Tail1"] = (Ry(wag) @ Rx(flag), None)
		b["Tail2"] = (Ry(0.6 * wag) @ Rx(0.4 * flag), None)
		b["Tail3"] = (Ry(0.5 * wag), None)

	@staticmethod
	def body_flee(b, t):
		tau = 2 * math.pi
		# Body pitch: nose up while the hinds push, nose down while the fronts push.
		b["Hips"] = (Rx(9 * math.cos(tau * (t - 0.28))), st(0, 0, -0.13 + 0.13 * math.cos(tau * (t - 0.88))))
		# Spine flexes in the gathered phase, extends in the stretched phase.
		b["Spine"] = (Rx(-5 * math.cos(tau * (t - 0.12))), None)
		b["Chest"] = (Rx(-4.5 * math.cos(tau * (t - 0.18))), None)
		b["Neck"] = (Rx(-38 - 7 * math.cos(tau * (t - 0.22))), None)
		b["Head"] = (Rx(22 + 5 * math.cos(tau * (t - 0.35))), None)
		b["Jaw"] = (Rx(-5 - 3 * math.cos(tau * (t - 0.4))), None)
		# Ears pinned back.
		flap = 4 * math.sin(tau * t * 2)
		b["EarL"] = (Rz(55 + flap) @ Ry(-14), None)
		b["EarR"] = (Rz(-55 - flap) @ Ry(14), None)
		# Tail flagged straight up.
		b["Tail1"] = (Rx(-18 + 8 * math.cos(tau * (t - 0.2))) @ Ry(5 * math.sin(tau * t)), None)
		b["Tail2"] = (Rx(-6 + 8 * math.cos(tau * (t - 0.38))), None)
		b["Tail3"] = (Rx(-4 + 10 * math.cos(tau * (t - 0.55))), None)

	@staticmethod
	def body_struggle(b, f):
		n = CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		# Rear up on the hind legs, twist and butt down hard with the horns, then
		# buck the rump up with both hinds kicking out, land, and again.
		pitch = k([(0, 0), (3, 9), (6, 19), (8, 17), (10, 3), (12, -5), (14.5, -14), (16.5, -12), (19, -3), (21.5, 2)])
		rise = k([(0, 0), (3, 0.03), (6, 0.06), (9, 0.0), (11, -0.08), (14, 0.3), (16, 0.33), (18, 0.04), (20, -0.06), (22, 0)])
		roll = k([(0, 0), (5, -6), (9, 4), (13, 6), (18, -5), (22, -2)])
		yaw = k([(0, 0), (4, -6), (8, 10), (13, 4), (18, -8), (22, -2)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (5, 3), (10, -4), (14, -5), (18, 3), (22, 1)])
		b["Spine"] = (Rz(-0.5 * yaw) @ Rx(arch), None)
		b["Chest"] = (Rz(-0.5 * yaw) @ Rx(arch), None)
		side = k([(0, -8), (5, -22), (9, 14), (14, 26), (19, -18), (22, -10)])
		# Butt: neck up on the rear, then a hard downward strike with the horns.
		nod = k([(0, 0), (4, 9), (6.5, 12), (8.5, -26), (10, -32), (12.5, -8), (16, 10), (19, -16), (22, -4)])
		hnod = k([(0, 0), (4, 10), (6.5, 14), (8.5, -24), (10, -28), (13, -4), (17, 12), (20, -10), (22, -2)])
		b["Neck"] = (Rz(side) @ Rx(nod), None)
		b["Head"] = (Rz(0.8 * side) @ Ry(-0.4 * side) @ Rx(hnod), None)
		b["Jaw"] = (Rx(k([(0, -2), (5, -14), (8, -4), (14, -2), (17, -16), (21, -2)])), None)
		flap = k([(0, 0), (6, 12), (11, -14), (17, 14), (21, -6)])
		b["EarL"] = (Rz(45 + flap) @ Ry(-10 + flap), None)
		b["EarR"] = (Rz(-45 + flap) @ Ry(10 + flap), None)
		wag = k([(0, 18), (3, -20), (6, 22), (9, -22), (12, 20), (15, -22), (18, 20), (21, -18)])
		b["Tail1"] = (Ry(wag) @ Rx(k([(0, -10), (6, -22), (12, -14), (16, -26), (22, -10)])), None)
		b["Tail2"] = (Ry(0.6 * wag), None)
		b["Tail3"] = (Ry(0.5 * wag), None)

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
		b["Neck"] = (Rz(5 * math.sin(tau * t - 0.4)) @ Rx(-44 + 3.5 * lag), None)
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
			# Pronk: the legs stay locked straight under the body (stiff), hooves
			# pointing down, a hair splayed.
			air = k([(0, 0), (6.5, 0), (8.5, 1), (13, 1), (14.8, 0), (16.5, 0), (18, 1), (21.5, 1), (23, 0), (34, 0)])
			dy = (0.06 if fb == "F" else -0.05) * air
			dz = 0.0
			th_air = math.radians(-8 if fb == "F" else 6) * air
		else:  # Struggle
			n = CLIPS[clip]
			if fb == "B":
				lag = 0.6 if key == "BR" else 0.0  # the two hinds fire a hair apart
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				# Tuck forward (wind-up), fire back and up, snap back under.
				dy = kk([(0, 0), (11, 0), (12.5, 0.2), (14, -0.4), (15.2, -1.0), (16.5, -0.85), (18.5, -0.1), (20, 0), (23, 0)])
				dz = kk([(0, 0), (11, 0), (12.5, 0.18), (14, 0.28), (15.2, 0.45), (16.5, 0.36), (18.5, 0.04), (20, 0), (23, 0)])
				th_air = math.radians(kk([(0, 0), (11, 0), (12.5, -70), (14, -30), (15.2, 25), (16.5, 15), (18.5, -10), (20, 0), (23, 0)]))
			else:
				lag = 0.8 if key == "FR" else 0.0
				g = f - lag
				kk = lambda pts: spline(g, pts, n)
				# Forelegs paw the air while reared, then strike down with the butt.
				dy = kk([(0, 0), (2, 0), (4, 0.22), (6, 0.12), (7.5, 0.28), (9.5, 0.05), (11, 0), (23, 0)])
				dz = kk([(0, 0), (2, 0), (4, 0.22), (6, 0.1), (7.5, 0.25), (9.5, 0.02), (11, 0), (23, 0)])
				th_air = math.radians(kk([(0, 0), (2, 0), (4, -70), (6, -45), (7.5, -75), (9.5, -15), (11, 0), (23, 0)]))
		Fp, thp, _ = self.stance(P, leg, key, leg["g"])
		par = leg["parent"]
		M = P[par] @ self.rig.rest[par].inverted()
		Fb = M @ Vector((leg["x"], leg["fet"][0], leg["fet"][1]))
		Fc = Vector((Fb.y + dy, Fb.z + dz))
		h = Fc.y - Fp.y
		if h <= 0:
			return Fp, thp
		w = ease(min(1.0, h / 0.22))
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
	global LIDS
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
		# Size limits (studs): R15 player is ~5.2 tall; stocky goat ~2.4 at the back, ~4.0 long, horns ~3.45.
		if not (3.7 <= size[1] <= 4.4 and 3.2 <= size[2] <= 3.75 and 0.9 <= size[0] <= 1.6):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside the expected range")
		back = co[(co[:, 1] > -1.2) & (co[:, 1] < 0.75), 2].max()
		if not 2.25 <= back <= 2.55:
			errors.append(f"{name}: back height {back:.2f} (want 2.3..2.5)")
		ngroups = len(ob.vertex_groups)
		rows.append((name, tris, len(bones), ngroups, " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb, back))
		# Hoof checks on the variant files (Walk and Run), plus graze muzzle height.
		if name == f"{SPECIES}_{VARIANTS[0]}":
			gait_checks(arm, ob, speeds, errors)
			lidkit.check_geometry(name, arm, ob, lid_info, find_action, assign, BODY_CLIPS, errors)
	print()
	print(f"{'file':18} {'tris':>5} {'bones':>5} {'vgrp':>4} {'minZ':>6} {'size (x,y,z) Blender':>22} {'back':>5} {'KB':>6}  actions")
	for r in rows:
		print(f"{r[0]:18} {r[1]:5d} {r[2]:5d} {r[3]:4d} {r[5]:6.3f} {r[6][0]:6.2f} {r[6][1]:6.2f} {r[6][2]:6.2f} {r[8]:5.2f}  {r[7]:6.0f}  {r[4]}")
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
	("Startle", (5, 11, 16, 20, 27), "side"),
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
			camera((13.0, 0.3, 1.8), (0, 0.3, 1.35), lens=42)
		else:
			camera((8.0, 9.5, 2.9), (0, 0.3, 1.15), lens=40)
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
		[os.path.join(OUT_ANIMALS, f"{SPECIES}_{v}.glb") for v in PREVIEW_VARIANTS],
		os.path.join(OUT_PREV, f"{SPECIES.lower()}_squint.png"), setup, camera, render, grid_tiles,
		lambda acts, n: next(a for a in acts if a.name.split("|")[0].startswith(n)),
		head + Vector(PREVIEW_AIM), PREVIEW_CAM, lens=55)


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
