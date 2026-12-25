"""Farmerville pig generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/pig.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/pig.py --preview    # ...and the lineup / motion / scale / action previews
    /tmp/bvenv/bin/python assets/blender/pig.py --preview-only   # previews from the exported files
    /tmp/bvenv/bin/python assets/blender/pig.py --lineup         # lineup preview only
    /tmp/bvenv/bin/python assets/blender/pig.py --diag           # per-frame lowest vertex of the chase clips

Follows assets/blender/ANIMAL_SPEC.md and is built the same way as cow.py
(SDF parts -> surface nets -> Taubin smoothing -> decimation, procedural
painterly texture painted from each texel's rest position, SDF-part skinning,
IK-driven clips with spline keys).

Two bodies come out of the same script (`set_body`):
  pig  about 2.7 studs at the back, 4.6 nose to rump (5.0 with the curly
       tail), 1.6 wide. Round barrel, big hams, short legs, a flat snout
       disc, forward-tipped ears, a corkscrew tail.
       Colour variants: Pink, Spotted, Black, Saddleback.
  hog  (Pig_Hog, a wild boar) the same skeleton scaled by 1.12 (only the
       tail bones differ: they follow its straight, tufted tail), with its
       own mesh: a deep shoulder hump, a bristly mane along the spine,
       narrower hams, a long snout, curved tusks and small erect ears.
       About 3.2 studs at the shoulder. Dark, grizzled brown.
The hog has the same bone names and (apart from the tail) the same rest
pose, so the Pig_<Clip> clip files play on it; Pig_Hog.glb also carries its
own copy of every clip, authored on its own (bigger) rig.

Rig: the shared 23-bone quadruped armature plus `Jaw` (24 bones).
Eyelids (sheep_goat_pig_lids.py): an upper and a lower lid per eye in the same
Body mesh (thin skin-coloured shells with a dark lash rim, own UV islands; the
hog gets its own, fitted to its eyes), weighted 100 % to four extra deform
bones under Head: LidL, LidR (upper), LidLowL, LidLowR (lower), with their
heads at the lid pivot behind each eye.
At rest the lids are tucked just under the skin, so the open eye looks as
before; only the Squint clip keys them, and Squint keys nothing else.

Clips (24 fps, first frame == last frame, in place):
    Idle   frames 0..72   breathing, snuffling snout, ear flicks, tail wiggle
    Walk   frames 0..24   four-beat walk (LH, LF, RH, RF), head bob
    Run    frames 0..12   bouncy canter with a short suspension, ears flapping
    Graze  frames 0..96   rooting: snout down in the dirt, shoving and chewing
  Chase clips:
    Startle   frames 0..33 (1.38 s, NOT looped; starts and ends at the stand)
              flinch, crouch, squealing hop with a mid-air twist (spin start,
              the whole pig yaws ~35 degrees in the air and back), mouth
              wide open, tail snapped straight, landing squash and a second
              little bounce
    Flee      frames 0..11 (0.46 s) flat-out gallop, ears flopping back, tail
              straightened, big pitch
    Struggle  frames 0..24 (1 s) wild wriggling: S-curve body twist, rolling,
              all four trotters scrabbling, head thrashing, squealing
    Exhausted frames 0..72 (3 s) head hanging, snout near the ground, heavy
              panting, tail uncurled and limp, weight shifting
  Standoff clip:
    Squint    frames 0..48 (2 s, NOT looped)  lid bones only: the lids come out
              from under the skin and ease slowly into a hard squint (upper lids
              over ~60 % of the eye height, tilted inner corner down = angry
              brow; lower lids rise a little) by frame 30, then hold perfectly
              still to frame 48 (the game freezes on the last frame).

Ground speeds (studs per second at normal playback): see GAITS; printed at
the end of the run (pig / hog):
    Walk   1.31 / 1.47 studs/s
    Run    6.25 / 7.00 studs/s
    Flee   9.31 / 10.43 studs/s

Orientation: the pig looks along +Y in Blender (= -Z, Roblox forward, after
the Y-up glTF export). The animal's left side (bones *L) is at -X in Blender.
1 m = 1 stud; origin on the ground between the trotters.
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

SPECIES = "Pig"
VARIANTS = ["Pink", "Spotted", "Black", "Saddleback"]
HOG = "Hog"
FPS = 24
TEX = 512
VOXEL = 0.024  # design units (studs for the pig)

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Head", "EarL", "EarR",
	"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
	"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	"Tail1", "Tail2", "Tail3",
]
CLIPS = {"Idle": 72, "Walk": 24, "Run": 12, "Graze": 96, "Startle": 33, "Flee": 11, "Struggle": 24, "Exhausted": 72,
	"Squint": lidkit.SQUINT_FRAMES}
ONESHOT = {"Startle", "Squint"}
BODY_CLIPS = {c: n for c, n in CLIPS.items() if c != "Squint"}
# Eyelids (see sheep_goat_pig_lids.py): painted-eye radii (design units) and tuning.
EYE_RADII = (0.05, 0.055, 0.062)
LID_CFG = dict(depth=0.14, hide=0.01)  # deeper hiding: the skin round the hog's eyes shifts a little in Struggle
LIDS = None  # LidSet of the current build
LID_RASTER = None
LID_INFO = {}  # body -> data for the re-import checks

# Gaits in design units (multiplied by SCALE for each body in set_body).
WALK0 = dict(duty=0.65, exc=0.85, lift=0.24, flex=45, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75})
RUN0 = dict(duty=0.40, exc=1.25, lift=0.40, flex=70, phase={"BL": 0.0, "BR": 0.20, "FL": 0.26, "FR": 0.46})
FLEE0 = dict(duty=0.34, exc=1.45, lift=0.52, flex=90, phase={"BL": 0.0, "BR": 0.10, "FL": 0.38, "FR": 0.48})
GRAZE = dict(spine=-3.0, chest=-9.0, chest_z=-0.2, neck=-30, neck_fwd=0.2, head=-22, stretch=0.10)
# The hog's longer snout reaches the ground with the head held higher (its own Graze in Pig_Hog.glb).
GRAZE_HOG = dict(GRAZE, chest_z=-0.14, neck=-18, head=-6)

# Body parameters (set_body switches them).
BODY = "pig"
SCALE = 1.0
TARGET_TRIS = 3000
GAITS = {}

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



def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def sd_disc(P, c, r, h, rr):
	"""Rounded cylinder along Y (the snout disc)."""
	q = P - np.asarray(c)
	dxz = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - (r - rr)
	dy = np.abs(q[:, 1]) - (h - rr)
	return np.minimum(np.maximum(dxz, dy), 0) + np.sqrt(np.maximum(dxz, 0) ** 2 + np.maximum(dy, 0) ** 2) - rr


def sd_trotter(P, c, r=0.15, h=0.075):
	"""Small rounded trotter, a little wider at the sole."""
	q = P - np.asarray(c)
	widen = 1.0 + 0.12 * np.clip((0.0 - q[:, 2]) / h, -1, 1)
	rxy = np.sqrt((q[:, 0] / 0.92) ** 2 + (q[:, 1] / 1.1) ** 2) / widen
	rr = 0.04
	dx = rxy - (r - rr)
	dz = np.abs(q[:, 2]) - (h - rr)
	return np.minimum(np.maximum(dx, dz), 0) + np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dz, 0) ** 2) - rr


def sd_polyline(P, pts, rad, margin=0.3):
	"""Tube through pts (N, 3) with radii rad (N,); returns (d, segment index, t). Culled to its bbox."""
	pts = np.asarray(pts, float)
	lo = pts.min(0) - rad.max() - margin
	hi = pts.max(0) + rad.max() + margin
	inb = np.all((P >= lo) & (P <= hi), axis=1)
	d = np.full(len(P), 1.0)
	seg = np.zeros(len(P), int)
	tt = np.zeros(len(P))
	Q = P[inb]
	if len(Q):
		best = np.full(len(Q), 1e9)
		bs = np.zeros(len(Q), int)
		bt = np.zeros(len(Q))
		for i in range(len(pts) - 1):
			di = sd_roundcone(Q, pts[i], pts[i + 1], rad[i], rad[i + 1])
			ti = seg_t(Q, pts[i], pts[i + 1])
			m = di < best
			best[m] = di[m]
			bs[m] = i
			bt[m] = ti[m]
		d[inb] = best
		seg[inb] = bs
		tt[inb] = bt
	return d, seg, tt


LEG_X = 0.40
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)


def warp(P):
	"""Design -> final (studs): a uniform scale (1 for the pig, 1.12 for the hog)."""
	return np.asarray(P, float) * SCALE


def unwarp(Q):
	return np.asarray(Q, float) / SCALE


def final_bone_table():
	return {n: (tuple(warp(h)), tuple(warp(t)), p) for n, (h, t, p) in bone_table().items()}


FRONT = dict(shoulder=(1.0, 1.75), knee=(1.07, 0.82), fet=(1.02, 0.2), hoof=1.03)
BACK = dict(shoulder=(-1.2, 1.85), knee=(-1.36, 0.86), fet=(-1.25, 0.2), hoof=-1.24)


def tail_path():
	"""Polyline (pts, radii, s in 0..1) of the tail in design space."""
	if BODY == "pig":
		# A stub out of the rump, then a 1.25-turn corkscrew drifting to the side.
		pts = [(0, -1.96, 2.24), (0, -2.1, 2.22), (0, -2.22, 2.2)]
		c = np.array([0.0, -2.38, 2.2])
		n = 22
		for i in range(1, n + 1):
			u = i / n
			a = u * 1.25 * 2 * math.pi
			r = 0.18 * (1 - 0.35 * u)
			pts.append((0.2 * u, c[1] + r * math.cos(a), c[2] + r * math.sin(a)))
		pts = np.array(pts)
		rad = np.linspace(0.085, 0.06, len(pts))
	else:
		# Hog: straight, thin tail hanging from the top of the rump.
		pts = []
		for i in range(12):
			u = i / 11
			a = math.radians(10 + 75 * u)
			pts.append((0, -1.98 - 0.42 * math.sin(a) * (0.4 + 0.6 * u), 2.3 - 0.85 * u))
		pts = np.array(pts)
		rad = np.linspace(0.07, 0.045, len(pts))
	L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
	return pts, rad, L / L[-1]


TAIL_S = (0.25, 0.6)  # Tail1 | Tail2 | Tail3 split along the tail


def _tail_pt(s):
	pts, _, S = tail_path()
	return tuple(np.array([np.interp(s, S, pts[:, i]) for i in range(3)]))


def bone_table():
	"""name -> (head, tail, parent), design space."""
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -1.15, 1.95), (0, -0.2, 2.0), "Root"),
		"Spine": ((0, -0.2, 2.0), (0, 0.6, 2.02), "Hips"),
		"Chest": ((0, 0.6, 2.02), (0, 1.0, 1.95), "Spine"),
		"Neck": ((0, 1.0, 1.95), (0, 1.42, 1.92), "Chest"),
		"Head": ((0, 1.42, 1.92), (0, 2.3, 1.5), "Neck"),
		"Jaw": ((0, 1.75, 1.42), (0, 2.15, 1.32), "Head"),
		"Tail1": (_tail_pt(0.0), _tail_pt(TAIL_S[0]), "Hips"),
		"Tail2": (_tail_pt(TAIL_S[0]), _tail_pt(TAIL_S[1]), "Tail1"),
		"Tail3": (_tail_pt(TAIL_S[1]), _tail_pt(1.0), "Tail2"),
	}
	for s, sx in SIDES.items():
		B["Ear" + s] = ((sx * 0.25, 1.62, 2.28), (sx * 0.42, 1.9, 2.62), "Head")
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



def torso_w(P):
	y = P[:, 1]
	wh = np.clip((-0.35 - y) / 0.7, 0, 1)
	wc = np.clip((y - 0.35) / 0.5, 0, 1)
	return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}


def head_w(P):
	j = smoothstep(1.42, 1.34, P[:, 2]) * smoothstep(1.72, 1.86, P[:, 1])
	return {"Head": 1 - j, "Jaw": j}


def tail_w(P):
	pts, rad, S = tail_path()
	_, seg, t = sd_polyline(P, pts, rad)
	s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
	w1 = 1 - smoothstep(TAIL_S[0] - 0.05, TAIL_S[0] + 0.05, s)
	w3 = smoothstep(TAIL_S[1] - 0.05, TAIL_S[1] + 0.05, s)
	wh = 0.6 * np.clip(1 - s / 0.08, 0, 1)
	return {"Hips": wh, "Tail1": w1 - wh, "Tail2": 1 - w1 - w3, "Tail3": w3}


def mane_w(P):
	y = P[:, 1]
	t = torso_w(P)
	wn = smoothstep(0.8, 1.1, y)
	whd = smoothstep(1.35, 1.6, y)
	out = {k: v * (1 - wn) for k, v in t.items()}
	out["Neck"] = wn * (1 - whd)
	out["Head"] = wn * whd
	return out


def body_top(parts, y):
	"""Highest surface point of the (so far) body on the mid-line at each y."""
	zs = np.arange(3.6, 1.2, -0.005)
	out = []
	for yy in y:
		P = np.stack([np.zeros_like(zs), np.full_like(zs, yy), zs], 1)
		f = full_sdf(parts, P)
		i = int(np.argmax(f < 0))
		out.append(zs[i])
	return np.array(out)


def build_parts():
	hog = BODY == "hog"
	B = bone_table()
	parts = []
	add = parts.append
	# Torso: a round barrel with a soft back line, low belly, shoulders and hams.
	if not hog:
		add(Part("barrel", lambda P: sd_roundbox(P, (0, -0.42, 1.8), (0.74, 1.72, 0.74), 0.62), 0, torso_w, "torso"))
		add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.35, 1.25), (0.8, 1.42, 0.6)), 0.32, torso_w, "torso"))
		add(Part("back", lambda P: sd_ellipsoid(P, (0, -0.5, 2.25), (0.62, 1.45, 0.42)), 0.2, torso_w, "torso"))
	else:
		add(Part("barrel", lambda P: sd_roundbox(P, (0, -0.38, 1.85), (0.64, 1.7, 0.72), 0.58), 0, torso_w, "torso"))
		add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.15, 1.45), (0.66, 1.3, 0.45)), 0.25, torso_w, "torso"))
		add(Part("hump", lambda P: sd_ellipsoid(P, (0, 0.55, 2.3), (0.6, 1.0, 0.5)), 0.25, torso_w, "torso"))
		add(Part("back", lambda P: sd_ellipsoid(P, (0, -0.9, 2.25), (0.55, 1.15, 0.32)), 0.2, torso_w, "torso"))
	for s, sx in SIDES.items():
		if not hog:
			add(Part("shoulder" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.38, 0.5, 0.55)))((sx * 0.4, 0.8, 1.68)), 0.2, torso_w, "torso"))
			add(Part("ham" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.42, 0.58, 0.62)))((sx * 0.36, -1.55, 1.7)), 0.2,
				const_w(Hips=0.75, **{f"LegB{s}_Upper": 0.25}), "torso"))
		else:
			add(Part("shoulder" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.4, 0.6, 0.62)))((sx * 0.42, 0.75, 1.75)), 0.2, torso_w, "torso"))
			add(Part("ham" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.36, 0.5, 0.55)))((sx * 0.3, -1.5, 1.75)), 0.2,
				const_w(Hips=0.75, **{f"LegB{s}_Upper": 0.25}), "torso"))
	# Neck: short and thick, it mostly disappears into the jowls.
	na, nb = ((0, 0.8, 1.85), (0, 1.45, 1.9)) if not hog else ((0, 0.7, 1.95), (0, 1.45, 1.92))
	nr = (0.72, 0.55) if not hog else (0.78, 0.56)

	def neck_w(P):
		t = seg_t(P, na, nb)
		wc = np.clip(1 - t / 0.5, 0, 1)
		wh = np.clip((t - 0.75) / 0.25, 0, 1) * 0.6
		return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
	add(Part("neck", lambda P: sd_roundcone(P, na, nb, *nr), 0.15, neck_w, "torso"))
	# Head: round skull, jowls, a tapering snout ending in a flat disc, a small jaw.
	if not hog:
		add(Part("skull", lambda P: sd_ellipsoid(P, (0, 1.62, 1.95), (0.5, 0.52, 0.5)), 0.15, head_w, "head"))
		for s, sx in SIDES.items():
			add(Part("jowl" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.28, 0.36, 0.3)))((sx * 0.24, 1.55, 1.62)), 0.15, head_w, "head"))
		add(Part("snout", lambda P: sd_roundcone(P, (0, 1.85, 1.8), (0, 2.12, 1.56), 0.3, 0.22), 0.12, head_w, "snout"))
		add(Part("disc", lambda P: sd_disc(P, (0, 2.31, 1.55), 0.255, 0.075, 0.04), 0.03, const_w(Head=1), "disc"))
		add(Part("jaw", lambda P: sd_ellipsoid(P, (0, 1.95, 1.36), (0.2, 0.3, 0.12)), 0.08, head_w, "jaw"))
	else:
		add(Part("skull", lambda P: sd_ellipsoid(P, (0, 1.6, 1.95), (0.42, 0.55, 0.5)), 0.15, head_w, "head"))
		for s, sx in SIDES.items():
			add(Part("jowl" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.26, 0.38, 0.3)))((sx * 0.22, 1.5, 1.62)), 0.15, head_w, "head"))
		add(Part("snout", lambda P: sd_roundcone(P, (0, 1.82, 1.8), (0, 2.5, 1.49), 0.31, 0.17), 0.12, head_w, "snout"))
		add(Part("disc", lambda P: sd_disc(P, (0, 2.65, 1.47), 0.2, 0.06, 0.03), 0.03, const_w(Head=1), "disc"))
		add(Part("jaw", lambda P: sd_ellipsoid(P, (0, 2.05, 1.36), (0.17, 0.42, 0.1)), 0.08, head_w, "jaw"))
		for s, sx in SIDES.items():
			t0, t1, t2 = (sx * 0.13, 2.28, 1.44), (sx * 0.25, 2.36, 1.58), (sx * 0.26, 2.27, 1.76)
			add(Part("tusk" + s, (lambda t0, t1, t2: lambda P: np.minimum(sd_roundcone(P, t0, t1, 0.06, 0.045), sd_roundcone(P, t1, t2, 0.045, 0.02)))(t0, t1, t2),
				0.02, const_w(Head=1), "tusk"))
	# Ears: pig ears tip forward over the eyes; the boar's are small and pricked.
	for s, sx in SIDES.items():
		ea, eb = Vector(B["Ear" + s][0]), Vector(B["Ear" + s][1])
		if not hog:
			ec, er, erot = (sx * 0.33, 1.78, 2.45), (0.19, 0.05, 0.27), rot_y(sx * 28) @ rot_x(-28)
		else:
			ec, er, erot = (sx * 0.29, 1.6, 2.45), (0.13, 0.045, 0.22), rot_y(sx * 20) @ rot_x(-5)
		add(Part("ear" + s, (lambda ec, er, erot: lambda P: sd_ellipsoid(P, ec, er, erot))(ec, er, erot), 0.05,
			(lambda a, b, bn: lambda P: (lambda t: {bn: smoothstep(0.0, 0.35, t), "Head": 1 - smoothstep(0.0, 0.35, t)})(seg_t(P, a, b)))(ea, eb, "Ear" + s),
			"ear"))
	# Tail.
	add(Part("tail", lambda P: sd_polyline(P, *tail_path()[:2])[0], 0.05, tail_w, "tail"))
	if hog:
		tp = tail_path()[0][-1]
		add(Part("tuft", lambda P: sd_ellipsoid(P, (0, tp[1], tp[2] - 0.04), (0.07, 0.07, 0.15)), 0.04, const_w(Tail3=1), "tuft"))
	# Legs.
	for s, sx in SIDES.items():
		x = sx * LEG_X
		for fb, L, par, r_top in (("F", FRONT, "Chest", 0.34), ("B", BACK, "Hips", 0.4)):
			n = f"Leg{fb}{s}_"
			sh = (x, *L["shoulder"])
			kn = (x, *L["knee"])
			fe = (x, *L["fet"])
			up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"

			def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
				t = seg_t(P, sh, kn)
				wp = np.clip(1 - t / 0.45, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {par: wp, up: 1 - wp - wl, lo: wl}
			r_kn = 0.19 if not hog else 0.16
			add(Part("upper" + fb + s, (lambda sh, kn, r, rk: lambda P: sd_roundcone(P, sh, kn, r, rk))(sh, kn, r_top, r_kn), 0.15, upper_w, "leg"))
			r_lo = (0.17, 0.14) if not hog else (0.14, 0.115)
			add(Part("lower" + fb + s, (lambda kn, fe, r: lambda P: sd_roundcone(P, kn, fe, *r))(kn, fe, r_lo), 0.05,
				chain_w(kn, fe, lo, parent=up, child=ho, top=0.25, bottom=0.25), "leg"))
			hc = (x, L["hoof"], 0.075)
			add(Part("hoof" + fb + s, (lambda hc: lambda P: sd_trotter(P, hc))(hc), 0.035,
				(lambda lo, ho: lambda P: {ho: smoothstep(0.2, 0.13, P[:, 2]), lo: 1 - smoothstep(0.2, 0.13, P[:, 2])})(lo, ho), "hoof"))
	if hog:
		# Bristly mane: a ridge of stiff tufts along the spine, tallest over the shoulders.
		ys = np.linspace(1.5, -1.1, 22)
		top = body_top(parts, ys)
		for i, (yy, zt) in enumerate(zip(ys, top)):
			h = 0.1 + 0.16 * math.exp(-((yy - 0.45) / 0.75) ** 2)
			bx = 0.035 * (1 if i % 2 else -1)
			base = (bx, yy, zt - 0.06)
			tip = (bx * 1.6, yy - 0.1, zt + h)
			add(Part("bristle", (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.075, 0.022))(base, tip), 0.05, mane_w, "mane"))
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
	lo = np.array((-1.05, -2.75, -0.05)) * SCALE
	hi = np.array((1.05, 2.95, 3.25)) * SCALE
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
	# Give the face (eyes, snout) more texels, then repack.
	me = ob.data
	uv = me.uv_layers.active.data
	for poly in me.polygons:
		c = Vector(unwarp(np.array(poly.center[:])))
		if c.y > 1.45 and c.z > 1.25:
			s = 1.9 if (c.y > 1.75 and c.z > 1.8) or c.y > 2.2 else 1.45
		elif c.z < 0.2:
			s = 1.3  # trotters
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
		if BODY == "pig":
			o, d = np.array([sx * 0.05, 1.86, 2.06]), np.array([sx * 0.85, 0.48, 0.22])
		else:
			o, d = np.array([sx * 0.05, 1.8, 2.04]), np.array([sx * 0.85, 0.5, 0.2])
		d /= np.linalg.norm(d)
		ts = np.linspace(0, 0.8, 801)
		P = o + ts[:, None] * d
		f = full_sdf(parts, P)
		i = int(np.argmax(f > 0))
		pts["eye" + s] = P[i]
	return pts


def paint(parts, P, N, variant):
	"""Paint every texel from its rest position and normal (design space)."""
	n = len(P)
	x, y, z = P[:, 0], P[:, 1], P[:, 2]
	ax = np.abs(x)
	nz = N[:, 2]
	D = np.stack([p.sdf(P) for p in parts], 1)
	region = np.array([p.region for p in parts])[np.argmin(D, 1)]
	fp = feature_points(parts)
	hog = variant == HOG

	def soft_ell(c, r, edge=0.25):
		q = _len((P - np.asarray(c)) / np.asarray(r))
		return smoothstep(1 + edge, 1 - edge, q)

	is_leg = np.isin(region, ["leg", "hoof"])
	is_head = np.isin(region, ["head", "snout", "disc", "jaw", "ear", "tusk"]) | ((y > 1.45) & (z > 1.3))
	front_leg = is_leg & (y > 0.3)
	pink = rgb(240, 176, 168)
	black = rgb(62, 56, 64)
	if variant in ("Pink", "Spotted"):
		col = np.tile(pink, (n, 1))
		col = mix(col, rgb(248, 198, 188), 0.5 * smoothstep(0.2, 0.9, nz))
		col = mix(col, rgb(246, 202, 192), 0.45 * smoothstep(-0.1, -0.7, nz) * (~is_leg))
		col = mix(col, rgb(228, 156, 150), 0.35 * is_leg * smoothstep(0.7, 0.25, z))
		for sx in (-1, 1):
			col = mix(col, rgb(236, 150, 148), 0.35 * soft_ell((sx * 0.3, 1.7, 1.66), (0.2, 0.25, 0.2), 0.4))
		snout_c = rgb(232, 140, 146)
		trotter = rgb(150, 118, 110)
		ear_c, inner_c = rgb(238, 166, 160), rgb(226, 132, 136)
		if variant == "Spotted":
			field = np.zeros(n)
			blobs = [((0.62, -0.9, 1.9), 0.34), ((-0.6, 0.15, 1.85), 0.36), ((0.32, 0.45, 2.42), 0.26),
				((-0.3, -1.35, 2.35), 0.3), ((0.72, 0.15, 1.38), 0.22), ((-0.72, -0.75, 1.42), 0.26),
				((0.05, -0.3, 2.62), 0.22), ((-0.5, -1.85, 1.62), 0.25), ((0.52, -1.85, 2.0), 0.22),
				((0.42, 1.05, 1.95), 0.2), ((-0.25, 0.95, 2.3), 0.18)]
			rng = random.Random(11)
			for c, r in blobs:
				c = np.array(c) + np.array([rng.uniform(-0.03, 0.03) for _ in range(3)])
				field = np.maximum(field, 1 - _len((P - c) / np.array([r, r * 1.3, r])))
			spot = smoothstep(0.03, 0.09, field) * smoothstep(0.55, 0.75, z) * (~is_head)
			eye_patch = soft_ell(fp["eyeL"] + np.array([0.0, -0.03, 0.02]), (0.17, 0.2, 0.17), 0.15)
			earR = (region == "ear") & (x > 0)
			spot = np.maximum(spot, np.where(is_head, np.maximum(eye_patch * (region != "disc"), earR), 0))
			col = mix(col, black, spot)
	elif variant in ("Black", "Saddleback"):
		col = np.tile(black, (n, 1))
		col = mix(col, rgb(86, 80, 92), 0.5 * smoothstep(0.2, 0.95, nz))
		snout_c = rgb(132, 104, 112)
		trotter = rgb(74, 64, 66)
		ear_c, inner_c = black, rgb(110, 84, 92)
		if variant == "Saddleback":
			yb = 0.68 + 0.06 * np.sin(z * 5 + ax * 3)
			band = smoothstep(0.42, 0.34, np.abs(y - yb)) * np.isin(region, ["torso"]) * smoothstep(0.85, 1.05, z)
			band = np.maximum(band, front_leg.astype(float))
			col = mix(col, rgb(246, 238, 228), band)
			col = mix(col, rgb(226, 214, 206), 0.4 * band * smoothstep(0.6, 0.2, z))
	else:  # Hog: dark grizzled brown, coarse hair strokes, darker legs and mane
		col = np.tile(rgb(96, 70, 52), (n, 1))
		f = (z * 5.0 + 0.4 * np.sin(7 * ax + 5 * y) + 0.2 * np.sin(13 * y - 9 * ax + 3 * z)) % 1.0
		lock = smoothstep(0.0, 0.2, f) * (1 - f)
		col = col * (0.95 + 0.1 * lock)[:, None]
		col = mix(col, rgb(138, 106, 76), 0.35 * smoothstep(0.1, 0.9, nz) * (0.5 + 0.5 * np.sin(17 * y + 13 * ax)))
		col = mix(col, rgb(58, 44, 36), 0.6 * smoothstep(1.3, 0.8, z))
		col = mix(col, rgb(116, 96, 80), 0.45 * soft_ell((0, 1.85, 1.85), (0.45, 0.45, 0.35), 0.4) * is_head)
		snout_c = rgb(104, 82, 80)
		trotter = rgb(42, 36, 34)
		ear_c, inner_c = rgb(62, 48, 40), rgb(96, 72, 64)

	shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
	col = col * shade[:, None]

	# Ears: a little deeper, with a soft inner colour on the front face.
	ear = region == "ear"
	col = np.where(ear[:, None], mix(col, ear_c, 0.5), col)
	inner = ear * smoothstep(0.1, 0.5, N[:, 1])
	col = mix(col, inner_c, 0.7 * inner)

	# Snout disc: front face in the snout colour, nostrils, mouth line.
	disc = region == "disc"
	dfront, dz0 = (2.385, 1.55) if not hog else (2.71, 1.47)
	front = disc * smoothstep(0.2, 0.6, N[:, 1])
	col = mix(col, snout_c, np.maximum(front, 0.6 * disc))
	for sx in (-1, 1):
		nost = soft_ell((sx * (0.09 if not hog else 0.07), dfront, dz0 + 0.01), (0.04, 0.05, 0.065), 0.3) * disc
		col = mix(col, snout_c * 0.45, nost)
	ymax = 2.25 if not hog else 2.58
	zl = 1.43 - (0.15 if not hog else 0.1) * (y - 1.75)
	mouth = smoothstep(0.024, 0.008, np.abs(z - zl)) * smoothstep(1.7, 1.82, y) * smoothstep(ymax + 0.04, ymax - 0.04, y) * is_head * (~disc)
	col = mix(col, col * 0.6, 0.8 * mouth)

	# Eyes: small, a dark iris with a highlight, a soft lid, a thin dark lid margin
	# and an off-white sclera at the front and back corners (the iris sits a little
	# toward the nose, glaring ahead), so white stays visible in the squint slit.
	for s in SIDES:
		c = fp["eye" + s]
		e = soft_ell(c, (0.05, 0.055, 0.062), 0.12)
		margin = soft_ell(c, (0.054, 0.06, 0.067), 0.08) * (1 - e)
		col = mix(col, rgb(52, 40, 40), 0.7 * margin)
		q = _len((P - c) / np.array([0.05, 0.055, 0.062]))
		scl = rgb(242, 236, 228) * (1 - 0.1 * smoothstep(0.6, 1.0, q) - 0.06 * smoothstep(c[2], c[2] + 0.05, z))[:, None]
		col = mix(col, scl, e)
		iris = soft_ell(c + np.array([0, 0.055 * 0.12, 0]), (0.05, 0.055 * 0.5, 0.062 * 1.02), 0.1)
		col = mix(col, rgb(36, 26, 28), iris)
		hl = soft_ell(c + np.array([0, 0.02, 0.025]), (0.03, 0.02, 0.02), 0.3)
		col = mix(col, rgb(252, 250, 246), hl * iris)
		lid = soft_ell(c + np.array([0, -0.005, 0.02]), (0.07, 0.075, 0.075), 0.1) * (1 - e)
		col = mix(col, col * 0.78, 0.5 * lid * smoothstep(c[2] + 0.03, c[2] + 0.07, z))

	# Tusks: ivory, darker at the root.
	tusk = np.min(D[:, [i for i, p in enumerate(parts) if p.region == "tusk"] or [0]], 1) < (0.012 if hog else -1)
	col = np.where(tusk[:, None], mix(rgb(204, 188, 160), rgb(246, 240, 224), smoothstep(1.45, 1.7, z)), col)

	# Mane: almost black bristles with paler tips.
	mane = region == "mane"
	top = smoothstep(0.0, 1.0, (z - 2.55) / 0.3)
	col = np.where(mane[:, None], mix(rgb(40, 32, 28), rgb(98, 80, 64), 0.6 * top), col)
	tuft = region == "tuft"
	col = np.where(tuft[:, None], rgb(40, 32, 28), col)

	# Trotters, with a cleft down the front.
	hoof = smoothstep(0.17, 0.14, z)
	tc = np.tile(trotter, (n, 1))
	if variant == "Saddleback":
		tc = np.where((y > 0.3)[:, None], rgb(176, 156, 146), tc)
	col = mix(col, tc * (0.9 + 0.15 * smoothstep(0, 0.15, z))[:, None], hoof)
	cleft = smoothstep(0.016, 0.006, np.abs(ax - LEG_X)) * hoof * smoothstep(0.0, 0.4, N[:, 1])
	col = mix(col, col * 0.5, cleft)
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
TOE = HEEL = SHIFT_MAX = 0.0


def set_body(body):
	"""Switch every body-dependent global (pig or hog)."""
	global BODY, SCALE, TARGET_TRIS, GAITS, TOE, HEEL, SHIFT_MAX
	BODY = body
	SCALE = 1.0 if body == "pig" else 1.12
	TARGET_TRIS = 3000 if body == "pig" else 3700
	GAITS = {}
	for name, g in (("Walk", WALK0), ("Run", RUN0), ("Flee", FLEE0)):
		GAITS[name] = dict(g, exc=g["exc"] * SCALE, lift=g["lift"] * SCALE)
	LEGS.clear()
	for s, sx in SIDES.items():
		for fb, L, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
			fet = warp((sx * LEG_X, *L["fet"]))
			gnd = warp((sx * LEG_X, L["hoof"], 0.0))
			LEGS[fb + s] = dict(
				x=float(fet[0]), fb=fb, parent=par,
				up=f"Leg{fb}{s}_Upper", lo=f"Leg{fb}{s}_Lower", ho=f"Leg{fb}{s}_Hoof",
				g=float(gnd[1]), fet=Vector((float(fet[1]), float(fet[2]))),
			)
	TOE = 0.1 * SCALE  # edge of the flat trotter sole
	HEEL = -TOE
	SHIFT_MAX = 0.12 * SCALE


set_body("pig")

SCRABBLE = {"FL": 0.0, "BR": 0.25, "FR": 0.5, "BL": 0.75}


def yaw_window(f, a=9.5, b=15.5):
	"""0 outside [a, b] (all four trotters must be off the ground inside it), smooth bump inside."""
	if f <= a or f >= b:
		return 0.0
	u = ((f - a) / (b - a)) ** 0.85
	return math.sin(math.pi * u) ** 2


class Animator:
	def __init__(self, rig):
		self.rig = rig
		self.reach = {}
		for k, leg in LEGS.items():
			self.reach[k] = rig.length[leg["up"]] + rig.length[leg["lo"]]

	def body(self, clip, t):
		"""t in [0,1) of the loop. Returns {bone: (R, translation in design units)}."""
		tau = 2 * math.pi
		b = {}
		if clip == "Idle":
			br = math.sin(tau * t * 3)
			b["Spine"] = (Rx(0.8 * br), None)
			b["Chest"] = (Rx(0.6 * br), Vector((0, 0, 0.008 * br)))
			look = math.sin(tau * t)
			sniff = sum(self.pulse(t, c, 0.03) for c in (0.14, 0.2, 0.26, 0.7, 0.76))
			b["Neck"] = (Rz(6 * look) @ Rx(2 * math.sin(tau * t * 2)), None)
			b["Head"] = (Rz(5 * look) @ Ry(-4 * math.sin(tau * t + 0.6)) @ Rx(3 * math.sin(tau * t * 2 + 1.0) + 5 * sniff), None)
			b["Jaw"] = (Rx(-3 * sniff), None)
			flickL = self.pulse(t, 0.33, 0.05)
			flickR = self.pulse(t, 0.86, 0.05)
			b["EarL"] = (Rx(-18 * flickL + 3 * math.sin(tau * t)) @ Ry(-10 * flickL), None)
			b["EarR"] = (Rx(-18 * flickR - 3 * math.sin(tau * t)) @ Ry(10 * flickR), None)
			wig = self.pulse(t, 0.5, 0.15)
			b["Tail1"] = (Rz(14 * math.sin(tau * t * 4) * (0.3 + wig)), None)
			b["Tail2"] = (Rx(6 * math.sin(tau * t * 2)), None)
			b["Tail3"] = (Rx(8 * math.sin(tau * t * 2 - 0.8)), None)
		elif clip == "Walk":
			two = math.sin(tau * (2 * t + 0.1))
			b["Hips"] = (Rx(1.2 * math.sin(tau * 2 * t)) @ Ry(2.5 * math.sin(tau * t)), Vector((0, 0, -0.02 - 0.015 * math.cos(tau * 2 * t))))
			b["Spine"] = (Ry(-1.5 * math.sin(tau * t)) @ Rz(1.5 * math.sin(tau * t)), None)
			b["Chest"] = (Ry(-1.2 * math.sin(tau * t)) @ Rz(1.5 * math.sin(tau * t)), None)
			b["Neck"] = (Rx(-2 + 3 * two) @ Rz(-2.5 * math.sin(tau * t)), None)
			b["Head"] = (Rx(-2.5 * two), None)
			b["EarL"] = (Rx(6 * math.sin(tau * (2 * t + 0.25))), None)
			b["EarR"] = (Rx(6 * math.sin(tau * (2 * t + 0.35))), None)
			b["Tail1"] = (Rz(12 * math.sin(tau * t)), None)
			b["Tail2"] = (Rx(5 * math.sin(tau * 2 * t)), None)
			b["Tail3"] = (Rz(10 * math.sin(tau * t - 1.0)), None)
		elif clip == "Run":
			c = math.cos(tau * (t - 0.02))
			b["Hips"] = (Rx(6 * c), Vector((0, 0, -0.04 + 0.045 * math.cos(tau * (t - 0.93)))))
			b["Spine"] = (Rx(-2.5 * math.cos(tau * (t - 0.1))), None)
			b["Chest"] = (Rx(-2.0 * math.cos(tau * (t - 0.15))), None)
			b["Neck"] = (Rx(-5 - 5 * math.cos(tau * (t - 0.1))), None)
			b["Head"] = (Rx(3 + 3 * math.cos(tau * (t - 0.25))), None)
			flap = 18 * math.cos(tau * (t - 0.35))
			b["EarL"] = (Rx(25 + flap) @ Ry(-6), None)
			b["EarR"] = (Rx(25 + flap) @ Ry(6), None)
			b["Tail1"] = (Rx(-10 - 6 * c) @ Rz(10 * math.sin(tau * t)), None)
			b["Tail2"] = (Rx(-22 - 6 * math.cos(tau * (t - 0.3))), None)
			b["Tail3"] = (Rx(-22 - 8 * math.cos(tau * (t - 0.45))), None)
		elif clip == "Graze":
			G = GRAZE if BODY == "pig" else GRAZE_HOG
			root = math.sin(tau * t * 6)  # rooting shoves
			chew = math.sin(tau * t * 12)
			side = math.sin(tau * t)
			b["Spine"] = (Rx(G["spine"]), None)
			b["Chest"] = (Rx(G["chest"] + 0.5 * math.sin(tau * t * 3)), Vector((0, 0, G["chest_z"])))
			b["Neck"] = (Rz(7 * side) @ Rx(G["neck"] + 2.5 * root), Vector((0, G["neck_fwd"] * (1 + 0.35 * root), -0.06)))
			b["Head"] = (Rz(5 * math.sin(tau * t + 0.8)) @ Ry(3 * math.sin(tau * t * 6 + 0.5)) @ Rx(G["head"] + 4.5 * math.sin(tau * t * 6 + 0.7)),
				Vector((0, G["stretch"], 0)))
			b["Jaw"] = (Rx(-3 - 3 * chew), None)
			b["EarL"] = (Rx(-14 - 12 * self.pulse(t, 0.4, 0.05)), None)
			b["EarR"] = (Rx(-14 - 12 * self.pulse(t, 0.82, 0.05)), None)
			b["Tail1"] = (Rz(10 * math.sin(tau * t * 2)) @ Rz(25 * self.pulse(t, 0.3, 0.08)), None)
			b["Tail2"] = (Rx(5 * math.sin(tau * t * 2)), None)
			b["Tail3"] = (Rx(6 * math.sin(tau * t * 2 - 0.8)), None)
		elif clip == "Startle":
			self.body_startle(b, t * CLIPS[clip])
		elif clip == "Flee":
			self.body_flee(b, t)
		elif clip == "Struggle":
			self.body_struggle(b, t * CLIPS[clip])
		elif clip == "Exhausted":
			self.body_exhausted(b, t)
		return b

	# -- chase clips (keys in frames; translations in studs via `st`) --
	@staticmethod
	def body_startle(b, f):
		k = lambda pts: spline(f, pts)
		# Flinch, crouch, squealing hop (with a mid-air twist, see pose()), landing squash, a second little bounce.
		rise = k([(0, 0), (2, 0.03), (5, -0.15), (7, -0.12), (9, 0.27), (12, 0.64), (14, 0.58), (16, 0.26), (17.5, 0.0),
			(19.5, -0.14), (22, 0.16), (24, 0.0), (26, -0.05), (29, 0.01), (33, 0)])
		pitch = k([(0, 0), (2, 3), (5, -3), (9, 6), (12, 4), (15, -2), (17.5, -5), (19.5, -2), (22, 2), (25, -1), (28, 0.5), (33, 0)])
		b["Hips"] = (Rx(pitch), st(0, 0, rise))
		arch = k([(0, 0), (5, -3), (10, 4), (14, 2), (18, -3), (22, 1), (33, 0)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Rx(arch * 0.8), None)
		shake = k([(0, 0), (19, 0), (21, 10), (23, -8), (25, 4), (27, -1.5), (29, 0), (33, 0)])
		neck = k([(0, 0), (2, 14), (5, 6), (9, 18), (12, 22), (15, 14), (18, -8), (21, 6), (24, -2), (27, 1), (33, 0)])
		b["Neck"] = (Rz(0.5 * shake) @ Rx(neck), None)
		head = k([(0, 0), (2, 10), (6, -4), (10, 14), (13, 18), (17, 4), (20, -10), (23, 5), (26, -2), (33, 0)])
		b["Head"] = (Rz(shake) @ Ry(-0.6 * shake) @ Rx(head), None)
		b["Jaw"] = (Rx(k([(0, 0), (2, -10), (4, -20), (8, -22), (14, -24), (17, -14), (20, -6), (23, -12), (26, -3), (29, 0), (33, 0)])), None)
		ear = k([(0, 0), (2, 25), (9, 10), (12, 40), (15, -20), (18, 30), (21, -10), (24, 10), (28, 0), (33, 0)])
		b["EarL"] = (Rx(ear) @ Ry(-0.3 * ear), None)
		b["EarR"] = (Rx(ear) @ Ry(0.3 * ear), None)
		unc = k([(0, 0), (3, 30), (8, 55), (16, 55), (20, 20), (26, 0), (33, 0)])
		wag = k([(0, 0), (17, 0), (19, 25), (21, -25), (23, 20), (25, -12), (28, 4), (33, 0)])
		b["Tail1"] = (Rz(wag) @ Rx(-0.3 * unc), None)
		b["Tail2"] = (Rx(-unc), None)
		b["Tail3"] = (Rx(-unc), None)

	@staticmethod
	def body_flee(b, t):
		tau = 2 * math.pi
		b["Hips"] = (Rx(8 * math.cos(tau * (t - 0.28))), st(0, 0, -0.12 + 0.1 * math.cos(tau * (t - 0.88))))
		b["Spine"] = (Rx(-4.5 * math.cos(tau * (t - 0.12))), None)
		b["Chest"] = (Rx(-4 * math.cos(tau * (t - 0.18))), None)
		b["Neck"] = (Rx(-12 - 6 * math.cos(tau * (t - 0.22))), None)
		b["Head"] = (Rx(8 + 4 * math.cos(tau * (t - 0.35))), None)
		b["Jaw"] = (Rx(-9 - 4 * math.cos(tau * (t - 0.4))), None)
		flap = 8 * math.sin(tau * t * 2)
		b["EarL"] = (Rx(58 + flap) @ Ry(-8), None)
		b["EarR"] = (Rx(58 + flap) @ Ry(8), None)
		b["Tail1"] = (Rx(-20 - 6 * math.cos(tau * (t - 0.2))) @ Rz(8 * math.sin(tau * t)), None)
		b["Tail2"] = (Rx(-55 - 8 * math.cos(tau * (t - 0.38))), None)
		b["Tail3"] = (Rx(-55 - 10 * math.cos(tau * (t - 0.55))), None)

	@staticmethod
	def body_struggle(b, f):
		w = 2 * math.pi * f / CLIPS["Struggle"]
		# S-curve wriggle (rump swings, the middle bends the other way, shoulders stay roughly put).
		A = 10 * math.sin(2 * w)
		roll = 8 * math.sin(2 * w + 1.2)
		b["Hips"] = (Rz(A) @ Ry(roll) @ Rx(4 * math.sin(4 * w)), st(0, 0, 0.02 + 0.06 * math.sin(4 * w)))
		b["Spine"] = (Rz(-2 * A) @ Ry(-0.6 * roll), None)
		b["Chest"] = (Rz(0.6 * A) @ Ry(-0.3 * roll) @ Rx(3 * math.sin(4 * w + 1)), None)
		b["Neck"] = (Rz(22 * math.sin(2 * w + 1.8)) @ Rx(6 + 10 * math.sin(4 * w + 0.5)), None)
		hs = math.sin(2 * w + 2.4)
		b["Head"] = (Rz(18 * hs) @ Ry(-10 * hs) @ Rx(5 + 12 * math.sin(4 * w + 1.2)), None)
		b["Jaw"] = (Rx(-16 - 8 * math.sin(6 * w)), None)
		b["EarL"] = (Rx(30 * math.sin(6 * w)) @ Ry(-15 * math.sin(6 * w + 1)), None)
		b["EarR"] = (Rx(30 * math.sin(6 * w + 1.5)) @ Ry(15 * math.sin(6 * w + 2.5)), None)
		b["Tail1"] = (Rz(35 * math.sin(6 * w)), None)
		b["Tail2"] = (Rz(25 * math.sin(6 * w - 0.8)) @ Rx(-30), None)
		b["Tail3"] = (Rz(25 * math.sin(6 * w - 1.6)) @ Rx(-20), None)

	def body_exhausted(self, b, t):
		tau = 2 * math.pi
		th = tau * t * 4
		br = math.sin(th) + 0.25 * math.sin(2 * th)
		shift = math.sin(tau * t)
		b["Hips"] = (Rz(1.5 * math.sin(tau * t + 0.5)) @ Ry(2.0 * shift) @ Rx(-1.5 + 0.6 * br), st(0, 0.05 * shift, -0.07 + 0.02 * br))
		b["Spine"] = (Rx(-1.0 + 1.8 * br), st(0, 0, 0.04 * br))
		b["Chest"] = (Rx(1.5 * br), st(0, 0, 0.03 * br))
		lag = math.sin(th - 0.7)
		b["Neck"] = (Rz(5 * math.sin(tau * t - 0.4)) @ Rx(-30 + 3 * lag), None)
		b["Head"] = (Rz(4 * math.sin(tau * t - 1.0)) @ Ry(3 * shift) @ Rx(-16 + 3 * math.sin(th - 1.2)), None)
		b["Jaw"] = (Rx(-9 - 6 * (0.5 + 0.5 * math.sin(tau * t * 16))), None)
		flick = self.pulse(t, 0.62, 0.05)
		b["EarL"] = (Rx(-28 + 3 * br) @ Ry(-12), None)
		b["EarR"] = (Rx(-28 - 3 * br - 20 * flick) @ Ry(12), None)
		b["Tail1"] = (Rx(55 + 4 * shift), None)
		b["Tail2"] = (Rx(-45 + 3 * math.sin(tau * t - 0.6)), None)
		b["Tail3"] = (Rx(-45 + 4 * math.sin(tau * t - 1.2)), None)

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
			elif clip == "Startle":
				F, th = self.air_target(clip, t * n, key, leg, P)
			elif clip == "Struggle":
				F, th = self.scrabble_target(t * n, key, leg, P)
			else:
				F, th, _ = self.stance(P, leg, key, leg["g"])
			self.solve_leg(basis, P, leg, key, F, th)
		if clip == "Startle":
			# Mid-air twist: the whole pig yaws (and rolls a little) about the origin while all four
			# trotters are off the ground, and is straight again before it lands.
			w = yaw_window(t * n)
			if w > 0:
				basis["Root"] = self.rig.basis_from_axes("Root", Rz(36 * w) @ Ry(-8 * w))
		return basis

	def air_target(self, clip, f, key, leg, P):
		"""A trotter that stays planted until the body carries it off the ground (see cow.py)."""
		fb = leg["fb"]
		k = lambda pts: spline(f, pts)
		air = k([(0, 0), (8, 0), (11, 1), (15, 1), (17, 0), (33, 0)])
		bounce = k([(0, 0), (20, 0), (22, 1), (23.5, 0), (33, 0)])
		dy = ((0.1 if fb == "F" else -0.08) * air + (0.04 if fb == "F" else -0.03) * bounce) * SCALE
		dz = 0.06 * air * SCALE
		th_air = math.radians(-35 if fb == "F" else 25) * air + math.radians(-15 if fb == "F" else 10) * bounce
		Fp, thp, _ = self.stance(P, leg, key, leg["g"])
		par = leg["parent"]
		M = P[par] @ self.rig.rest[par].inverted()
		Fb = M @ Vector((leg["x"], leg["fet"][0], leg["fet"][1]))
		Fc = Vector((Fb.y + dy, Fb.z + dz))
		h = Fc.y - Fp.y
		if h <= 0:
			return Fp, thp
		w = ease(min(1.0, h / (0.2 * SCALE)))
		F = Vector((Fp.x + (Fc.x - Fp.x) * w, Fc.y))
		return F, thp + (th_air - thp) * w

	def scrabble_target(self, f, key, leg, P):
		"""Struggle: frantic paddling, each trotter snatched up twice a loop (FL, BR, FR, BL)."""
		n = CLIPS["Struggle"]
		u = (2 * f / n - SCRABBLE[key]) % 1.0
		Fp, thp, _ = self.stance(P, leg, key, leg["g"])
		if u >= 0.42:
			return Fp, thp
		s = u / 0.42
		lift = math.sin(math.pi * s)
		sgn = 1.0 if leg["fb"] == "F" else -1.0
		dy = sgn * 0.16 * math.sin(2 * math.pi * s) * SCALE
		dz = 0.24 * lift * SCALE
		th = thp + math.radians(-45 if leg["fb"] == "F" else 30) * lift
		return Vector((Fp.x + dy, Fp.y + dz)), th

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
	"""Eyelids for the current body (the hog gets its own, fitted to its own eyes)."""
	global LIDS
	fp = feature_points(parts)
	eyes = {s: (warp(fp["eye" + s]), np.asarray(EYE_RADII) * SCALE) for s in SIDES}
	LIDS = lidkit.LidSet(ob, eyes, dict(LID_CFG, depth=LID_CFG["depth"] * SCALE))
	LIDS.build(ob)
	return LIDS


def build_all(body):
	global LID_RASTER
	set_body(body)
	clear_scene()
	parts = build_parts()
	ob = build_mesh(parts)
	build_lids(parts, ob)
	unwrap(ob)
	raster = rasterize(ob, TEX)
	LID_RASTER = LIDS.raster(ob, TEX)
	variants = VARIANTS if body == "pig" else [HOG]
	tex_paths = {v: make_texture(parts, ob, v, raster) for v in variants}
	mat = make_material(tex_paths[variants[0]])
	ob.data.materials.append(mat)
	arm = build_armature()
	LIDS.add_bones(arm)
	skin(parts, ob, arm)
	LIDS.skin(ob)
	LID_INFO[body] = LIDS.info()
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



def export_pig(ob, arm, mat, anim, tex_paths):
	"""Pig: one file per clip (Pink texture) and one file per colour variant with every clip."""
	paths = []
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


def export_hog(ob, arm, mat, anim, tex_paths):
	"""Hog: its own body and texture, every clip authored on its own rig (no clip files)."""
	remove_actions()
	for clip in CLIPS:
		anim.make_action(clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	return [export(os.path.join(OUT_ANIMALS, f"{SPECIES}_{HOG}.glb"), arm, ob)]


SIZE_RANGES = {
	# (x, y, z) min/max in studs
	"pig": ((1.4, 2.1), (4.3, 5.3), (2.55, 3.05)),
	"hog": ((1.4, 2.4), (5.0, 6.4), (3.1, 3.75)),
}


def verify(paths):
	rows = []
	errors = []
	for path in paths:
		clear_scene()
		bpy.ops.import_scene.gltf(filepath=path)
		name = os.path.splitext(os.path.basename(path))[0]
		body = "hog" if name == f"{SPECIES}_{HOG}" else "pig"
		set_body(body)
		arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
		meshes = [o for o in bpy.context.scene.collection.objects if o.type == "MESH"] or [o for o in bpy.data.objects if o.type == "MESH"]
		if len(arms) != 1 or len(meshes) != 1:
			errors.append(f"{name}: expected 1 armature + 1 mesh, got {len(arms)} / {len(meshes)}")
			continue
		arm, ob = arms[0], meshes[0]
		bones = [b.name for b in arm.data.bones]
		for b in REQUIRED_BONES + ["Jaw"]:
			if b not in bones:
				errors.append(f"{name}: missing bone {b}")
		ob.data.calc_loop_triangles()
		tris = len(ob.data.loop_triangles)
		acts = {a.name: (int(a.frame_range[0]), int(a.frame_range[1])) for a in bpy.data.actions}
		is_clip = os.path.basename(os.path.dirname(path)) == "Clips"
		want = [name.split("_", 1)[1]] if is_clip else list(CLIPS)
		for w in want:
			a = find_action(w)
			if not a:
				errors.append(f"{name}: missing action {w}")
			elif int(round(a.frame_range[1] - a.frame_range[0])) != CLIPS[w]:
				errors.append(f"{name}: action {w} spans {a.frame_range[:]} (want {CLIPS[w]} frames)")
		if is_clip and len(acts) != 1:
			errors.append(f"{name}: expected exactly one action, got {list(acts)}")
		lidkit.check_file(name, arm, list(bpy.data.actions), not is_clip, iter_fcurves, errors)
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
		rng = SIZE_RANGES[body]
		if not all(lo <= size[i] <= hi for i, (lo, hi) in enumerate(rng)):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside {rng}")
		if len(ob.data.materials) != 1:
			errors.append(f"{name}: {len(ob.data.materials)} materials")
		back = co[np.abs(co[:, 1] - (-0.4 * SCALE)) < 0.15 * SCALE][:, 2].max()
		rows.append((name, tris, len(bones), len(ob.vertex_groups), " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb, back))
		if name in (f"{SPECIES}_{VARIANTS[0]}", f"{SPECIES}_{HOG}"):
			gait_checks(arm, ob, errors, name)
			if body in LID_INFO:
				lidkit.check_geometry(name, arm, ob, LID_INFO[body], find_action, assign, BODY_CLIPS, errors)
			else:
				errors.append(f"{name}: no lid data for the {body} body")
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


def gait_checks(arm, ob, errors, label):
	co_rest = np.array([v.co[:] for v in ob.data.vertices])
	hoof_ids = {}
	for key, leg in LEGS.items():
		m = (co_rest[:, 2] < 0.05) & (np.abs(co_rest[:, 0] - leg["x"]) < 0.2 * SCALE) & (np.abs(co_rest[:, 1] - leg["g"]) < 0.25 * SCALE)
		hoof_ids[key] = np.nonzero(m)[0]
	allids = np.concatenate(list(hoof_ids.values()))
	for clip in ("Walk", "Run", "Flee"):
		act = find_action(clip)
		assign(arm, act)
		n = CLIPS[clip]
		v = ground_speed(GAITS[clip], n)
		lows, slide, prev = [], [], None
		for f in range(n + 1):
			bpy.context.scene.frame_set(f)
			c = eval_verts(ob)[allids]
			lows.append(c[:, 2].min())
			if prev is not None:
				both = (c[:, 2] < 0.004) & (prev[:, 2] < 0.004)
				if both.any():
					slide.append(np.abs((c[both, 1] - prev[both, 1]) + v / FPS).max())
			prev = c
		slide = max(slide) if slide else 0.0
		lo = min(lows)
		print(f"{label} {clip}: lowest trotter z {lo:.3f} (highest frame-min {max(lows):.3f}), max planted sole slip {slide:.4f} studs/frame, ground speed {v:.2f} studs/s")
		if clip == "Walk" and lo < -0.05:
			errors.append(f"{label} Walk: trotter below ground ({lo:.3f})")
		if clip == "Walk" and max(lows) > 0.03:
			errors.append(f"{label} Walk: no trotter on the ground at some frame ({max(lows):.3f})")
		if clip in ("Run", "Flee") and lo < -0.1:
			errors.append(f"{label} {clip}: trotter below ground ({lo:.3f})")
	assign(arm, find_action("Idle"))
	bpy.context.scene.frame_set(0)
	stand = eval_verts(ob)
	for clip in ("Idle", "Graze", "Startle", "Struggle", "Exhausted"):
		assign(arm, find_action(clip))
		lows = []
		for f in range(CLIPS[clip] + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			lows.append(co[:, 2].min())
			if clip == "Startle" and f in (0, CLIPS[clip]):
				dev = np.abs(co[allids] - stand[allids]).max()
				if dev > 0.03:
					errors.append(f"{label} Startle frame {f}: trotters not at the standing pose ({dev:.3f})")
		air = max(lows)
		print(f"{label} {clip}: lowest vertex z over the clip {min(lows):.3f}, highest frame-min {air:.3f}")
		if min(lows) < -0.1:
			errors.append(f"{label} {clip}: mesh below ground ({min(lows):.3f})")
		if clip == "Startle" and air < 0.25:
			errors.append(f"{label} Startle: the hop never leaves the ground ({air:.3f})")
	# Graze: the snout must reach the ground in front of the front trotters.
	assign(arm, find_action("Graze"))
	muzzle = unwarp(co_rest)[:, 1] > (2.2 if BODY == "pig" else 2.5)
	front_y = max(LEGS["FL"]["g"], LEGS["FR"]["g"])
	mz, my = [], []
	for f in range(0, CLIPS["Graze"] + 1, 4):
		bpy.context.scene.frame_set(f)
		head = eval_verts(ob)[muzzle]
		mz.append(head[:, 2].min())
		my.append(head[:, 1].mean())
	print(f"{label} Graze: snout lowest z {min(mz):.3f}..{max(mz):.3f}, snout centre y {min(my):.2f}..{max(my):.2f} (front trotters at y {front_y:.2f})")
	if max(mz) > 0.25 * SCALE:
		errors.append(f"{label} Graze: snout does not reach the ground (lowest z up to {max(mz):.2f})")
	if min(mz) < -0.06:
		errors.append(f"{label} Graze: snout digs into the ground ({min(mz):.2f})")
	if min(my) < front_y + 0.15:
		errors.append(f"{label} Graze: snout not in front of the front trotters (y {min(my):.2f} vs {front_y:.2f})")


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



def import_animal(path, loc=(0, 0, 0), yaw=0.0):
	"""Import an exported file; returns (armature, mesh, {clip: action})."""
	before = set(bpy.data.objects)
	acts_before = set(bpy.data.actions)
	bpy.ops.import_scene.gltf(filepath=path)
	new = [o for o in bpy.data.objects if o not in before]
	arm = next(o for o in new if o.type == "ARMATURE")
	ob = next(o for o in new if o.type == "MESH")
	top = arm
	while top.parent is not None:
		top = top.parent
	top.location = loc
	top.rotation_mode = "XYZ"
	top.rotation_euler = (0, 0, math.radians(yaw))
	acts = {}
	for a in bpy.data.actions:
		if a in acts_before:
			continue
		base = a.name.split("|")[0].split(".")[0]
		for c in CLIPS:
			if base == c or base.startswith(c + "_"):
				acts[c] = a
	ad = arm.animation_data
	if ad:
		ad.action = None
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	return arm, ob, acts


def pose_at(arm, act, f):
	assign(arm, act)
	bpy.context.scene.frame_set(f)


def render_setup(res, samples=12):
	clear_scene()
	setup_render(res, samples)


def previews(lineup_only=False):
	os.makedirs(OUT_PREV, exist_ok=True)
	files = [os.path.join(OUT_ANIMALS, f"{SPECIES}_{v}.glb") for v in VARIANTS + [HOG]]
	# Lineup: all variants (four pigs and the hog).
	render_setup((900, 380), 14)
	xs = [-9.0, -4.6, -0.2, 4.2, 9.0]
	for x, p in zip(xs, files):
		import_animal(p, (x, 0, 0), -140)
	camera((0.0, -27, 4.2), (0.0, 0, 1.45), lens=40)
	render(os.path.join(OUT_PREV, "pig_lineup.png"))
	if lineup_only:
		return
	# Scale: pig and hog next to a 5.2-stud capsule player.
	render_setup((900, 500), 12)
	import_animal(files[0], (0, -3.2, 0), 0)
	import_animal(files[-1], (0, 3.6, 0), 0)
	capsule_player(0.0, 0.2)
	camera((17.5, 0.2, 2.8), (0.0, 0.2, 2.2), lens=45)
	render(os.path.join(OUT_PREV, "pig_scale.png"))
	# Motion: 4 Walk frames, 4 Run frames (side view).
	motion_sheet(files[0], "pig_motion.png")
	action_sheet(files[0], os.path.join(OUT_PREV, "pig_action.png"))
	action_sheet(files[-1], os.path.join(OUT_PREV, "pig_hog_action.png"))


def motion_sheet(path, out):
	render_setup((300, 220), 10)
	arm, ob, acts = import_animal(path, (0, 0, 0), 0)
	camera((11.0, 0.2, 1.6), (0, 0.2, 1.3), lens=50)
	tiles = []
	for clip, f in [("Walk", f) for f in (0, 6, 12, 18)] + [("Run", f) for f in (0, 3, 6, 9)] + [("Graze", f) for f in (0, 12, 24, 48)] + [("Idle", f) for f in (0, 18, 36, 54)]:
		pose_at(arm, acts[clip], f)
		p = f"/tmp/pig_mo_{clip}_{f}.png"
		render(p)
		tiles.append(p)
	grid_tiles(tiles, 300, 220, 4, os.path.join(OUT_PREV, out))


ACTION_FRAMES = [
	("Startle", (5, 10, 12, 14, 19), "side"),
	("Flee", (0, 3, 5, 7, 9), "side"),
	("Struggle", (3, 6, 9, 12, 18), "34"),
	("Exhausted", (0, 4, 9, 27, 54), "34"),
]


def action_sheet(path, out):
	"""Contact sheet of the chase clips: one row per clip, 5 frames each."""
	render_setup((300, 225), 10)
	arm, ob, acts = import_animal(path, (0, 0, 0), 0)
	k = 1.12 if path.endswith(f"_{HOG}.glb") else 1.0
	tiles = []
	for clip, frames, view in ACTION_FRAMES:
		if view == "side":
			camera((13.0 * k, 0.3, 2.0 * k), (0, 0.3, 1.6 * k), lens=42)
		else:
			camera((8.0 * k, 9.5 * k, 3.4 * k), (0, 0.3, 1.4 * k), lens=40)
		for f in frames:
			pose_at(arm, acts[clip], f)
			p = f"/tmp/pig_act_{clip}_{f}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, 300, 225, 5, out)


def chase_diag(ob, arm, anim):
	for clip in ("Startle", "Flee", "Struggle", "Exhausted", "Graze"):
		lows = []
		for f in range(CLIPS[clip] + 1):
			apply_basis(arm, anim.pose(clip, f))
			bpy.context.view_layer.update()
			lows.append(eval_verts(ob)[:, 2].min())
		print(f"{clip:10s} min z per frame: " + " ".join(f"{v:+.2f}" for v in lows))
	apply_basis(arm, {})


def squint_preview():
	"""Head close-ups from the exported files: rest pose | Squint's last frame, a light and a
	dark pig, then the hog."""
	def setup(res):
		render_setup(res, 12)
	find = lambda acts, n: next(a for a in acts if a.name.split("|")[0].startswith(n))
	for body, files, out in (("pig", ("Pink", "Black"), "pig_squint.png"), ("hog", (HOG,), "pig_hog_squint.png")):
		if body not in LID_INFO:
			build_all(body)
		set_body(body)
		head = Vector(LID_INFO[body]["centre"])
		lidkit.squint_preview(
			[os.path.join(OUT_ANIMALS, f"{SPECIES}_{v}.glb") for v in files],
			os.path.join(OUT_PREV, out), setup, camera, render, grid_tiles, find,
			head + Vector((0, 0.2, -0.12)) * SCALE, tuple(c * SCALE for c in (1.25, 2.5, 0.45)), lens=55)


def main():
	args = sys.argv[1:]
	if "--squint" in args:
		squint_preview()
		return
	if "--preview-only" in args or "--lineup" in args:
		previews(lineup_only="--lineup" in args)
		return
	speeds = {}
	paths = []
	for body in ("pig", "hog"):
		parts, ob, arm, mat, anim, tex_paths = build_all(body)
		me = ob.data
		me.calc_loop_triangles()
		print(f"{body} Body: {len(me.vertices)} verts, {len(me.loop_triangles)} tris")
		speeds[body] = {c: ground_speed(g, CLIPS[c]) for c, g in GAITS.items()}
		if "--diag" in args:
			chase_diag(ob, arm, anim)
			continue
		paths += export_pig(ob, arm, mat, anim, tex_paths) if body == "pig" else export_hog(ob, arm, mat, anim, tex_paths)
	if "--diag" in args:
		return
	verify(paths)
	if "--preview" in args:
		previews()
		squint_preview()
	for body in ("pig", "hog"):
		s = speeds[body]
		print(f"{body} ground speed: Walk {s['Walk']:.2f} studs/s, Run {s['Run']:.2f} studs/s, Flee {s['Flee']:.2f} studs/s")
	print("Clip lengths: " + ", ".join(f"{c} {CLIPS[c]} frames ({CLIPS[c] / FPS:.2f} s{'' if c in ONESHOT else ', loop'})" for c in CLIPS))


if __name__ == "__main__":
	main()
