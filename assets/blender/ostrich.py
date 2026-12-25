"""Farmerville ostrich generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/ostrich.py              # textures + export + checks
    /tmp/bvenv/bin/python assets/blender/ostrich.py --preview    # ...and preview renders
    /tmp/bvenv/bin/python assets/blender/ostrich.py --preview-only

Follows assets/blender/ANIMAL_SPEC.md (bird armature, plus `Neck3` for the
long neck). This file also holds the shared "ratite" engine that
assets/blender/emu.py imports (SDF modelling, meshing, painting, rig, leg IK,
the eight clips, export, checks, previews); each species supplies its own
anatomy, bones, paint function, variants and clip tuning in a config dict.

Modelling: a signed distance field of soft primitives (ellipsoids and round
cones, smooth unions) laid out in studs with real ostrich anatomy: a big
fluffy plumage body made of overlapping feather clumps with a soft skirt over
the thighs, small folded wings with drooping plumes, a plume tuft for a tail,
a very long bare neck in a gentle S, a small flat head with a broad short
beak and big eyes, bare muscular drumsticks, long scaly shanks, and
two-toed feet (a big clawed inner toe and a small outer toe). Meshed with
surface nets, smoothed, decimated (symmetric) to ~4,000 triangles, smart-UV
unwrapped. Soles are cut flat at z = 0.

Size (rest pose): about 7.8 studs to the top of the head, 4.5 at the back,
4.1 beak to tail, 2.0 wide (an R15 player is about 5.2 studs tall).

Painting: every texel is mapped back to its 3D rest position and normal:
soft light-top / darker-belly plumage with brushed strands along each
feather clump, white wing and tail plumes (by variant), a white down collar
where the feathers meet the neck, bare pinkish skin on neck, thighs and
legs with soft scutes on the shanks and toes, a horn-coloured beak, big
dark eyes with a lid line, lashes and a highlight, soft occlusion.

Variants (same mesh / rig / clips, colour only):
    Black   male: soft black body, white wing plumes and tail, pink-grey skin
    Grey    female: grey-brown body, off-white plumes, grey skin
    Tan     warm tan plumage, cream plumes
    White   pale leucistic bird, pink skin

Rig: the bird armature (Root, Hips, Spine, Chest, Neck, Neck2, Neck3, Head,
Jaw, WingL/R_Upper/Lower, LegL/R_Upper/Lower/Foot/Toe, Tail1, Tail2), 23
bones. Weights come from the primitives each bone owns. The ankle (the
backward "knee") bends backwards like a real bird; the legs are posed with
analytic 2-bone IK in the side plane, the foot pad rolls on the toe base and
then on the toe tip, toes curl in the swing.

Clips (24 fps, loops first frame == last frame, in place, no root motion):
    Idle       72 frames (3.0 s) breathing, snap head turns with holds, a
                                 wing ruffle, tail flick, beak smack
    Walk       24 frames (1.0 s) long-legged stride, duty 0.62, neck pumps
    Run        13 frames (0.54 s) bounding run, flight phase, duty 0.30,
                                 neck forward, wings held out for balance
    Graze      96 frames (4.0 s) bends down, five pecks at the grass in
                                 front of the toes, raises the head and gulps
    Startle    30 frames (1.25 s, one-shot) flinch, tall alarm stretch on the
                                 toes with the wings up and beak open, crouch,
                                 a hop with a big forward kick, heavy landing
    Flee       12 frames (0.5 s) flat-out sprint: huge strides, long flight,
                                 neck stretched forward, wings out as rudders
    Struggle   24 frames (1.0 s) alternating forward kicks with the body
                                 hopping on the standing leg, neck thrashing,
                                 wings beating, beak hissing
    Exhausted  72 frames (3.0 s) neck sagging low, beak open panting, wings
                                 held loose off the body, heavy breaths,
                                 weight rocking from foot to foot

    Squint     48 frames (2.0 s, one-shot) only the eyelids (LidL, LidR,
                                 LidLowL, LidLowR under Head): they ease
                                 shut over frames 0-30 into a slanted glare,
                                 then hold (the chase stand-off close-up)

Eyelids: upper and lower lid shells per eye in the Body mesh (bird_common's
lid helpers), on a sphere fitted to the eye; the head around the eye is
refined and pulled onto that sphere so the lids lie flush. Open at rest, keyed
only by Squint.

Ground speeds (studs per second at normal playback):
    Walk    4.20 studs/s
    Run    18.00 studs/s
    Flee   25.00 studs/s

Units: 1 m = 1 stud. Facing +Y in Blender (-Z in Roblox), ground at z = 0.
"""

from __future__ import annotations

import math
import os
import sys
import time

import bpy  # noqa: I001  (bpy must come before bmesh)
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bird_common as BC  # noqa: E402  (eyelid helpers shared with the small birds)
ASSETS = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIM = os.path.join(ASSETS, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIM, "Clips")
OUT_TEX = os.path.join(ASSETS, "textures")
OUT_PREV = os.path.join(ASSETS, "previews")

FPS = 24
TEX = 512

REQUIRED_BONES = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Neck2", "Neck3", "Head", "Jaw",
	"WingL_Upper", "WingL_Lower", "WingR_Upper", "WingR_Lower",
	"LegL_Upper", "LegL_Lower", "LegL_Foot", "LegL_Toe",
	"LegR_Upper", "LegR_Lower", "LegR_Foot", "LegR_Toe",
	"Tail1", "Tail2",
] + BC.LID_BONES
LID_BONES = BC.LID_BONES
CLIPS = ["Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted"]
SQUINT = BC.SQUINT  # 48 frames, not looped, keys only the four lid bones
ALL_CLIPS = CLIPS + [SQUINT]
ONE_SHOTS = {"Startle", SQUINT}
LID = {}  # eyelid fit / geometry of the build in progress (see add_lids)

# The bird's left is -X (it faces +Y, so +X is its right).
SIDES = {"L": -1.0, "R": 1.0}

CFG = {}  # the species config in use (set by run())


# ---------------------------------------------------------------------------
# Signed distance primitives
# ---------------------------------------------------------------------------

def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def rot_y(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


class Prim:
	"""One soft primitive: distance function, blend radius, owning bones, label.
	meta: optional (centre, down-axis, half length, side-axis) for strand painting."""

	def __init__(self, fn, k, bones, label, meta=None):
		self.fn = fn
		self.k = k
		self.bones = bones  # dict bone->weight, or callable(P)->dict of arrays
		self.label = label
		self.meta = meta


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


def smin(a, b, k):
	if k <= 0:
		return np.minimum(a, b)
	h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
	return b * (1 - h) + a * h - k * h * (1 - h)


def ramp(x, a, b):
	return np.clip((x - a) / (b - a), 0.0, 1.0)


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


def make_sdf(prims):
	def sdf(P):
		d = None
		for pr in prims:
			v = pr.fn(P)
			d = v if d is None else smin(d, v, pr.k)
		return np.maximum(d, -P[..., 2])  # soles cut flat at the ground
	return sdf


def axis_frame(down):
	"""Rotation whose columns are (side, along, down) for a clump hanging along `down`."""
	z = np.array(down, float)
	z /= np.linalg.norm(z)
	y = np.array([0.0, 1.0, 0.0]) - z * z[1]
	if np.linalg.norm(y) < 1e-6:
		y = np.array([0.0, 0.0, 1.0])
	y /= np.linalg.norm(y)
	x = np.cross(y, z)
	return np.stack([x, y, z], axis=1)


def clump(c, down, r_side, r_along, r_down, bones, label, k):
	"""An elongated feather clump hanging along `down` (r_down is its half length)."""
	R = axis_frame(down)
	return Prim(ellipsoid(c, (r_side, r_along, r_down), R), k, bones, label,
		meta=(np.array(c, float), R[:, 2].copy(), r_down, R[:, 0].copy()))


# ---------------------------------------------------------------------------
# Skin-weight helpers (callables of P -> {bone: weights})
# ---------------------------------------------------------------------------

def body_weights(P):
	y = P[..., 1]
	a0, a1, b0, b1 = CFG["body_w"]
	wh = ramp(-y, a0, a1)
	wc = ramp(y, b0, b1)
	return {"Hips": wh, "Spine": 1.0 - wh - wc, "Chest": wc}


def neck_param(P):
	pts = [np.array(p, float) for p in CFG["neck_pts"]]
	best = np.full(P.shape[:-1], 1e9)
	s = np.zeros(P.shape[:-1])
	for i, (a, b) in enumerate(zip(pts, pts[1:])):
		ba = b - a
		t = np.clip((P - a) @ ba / ba.dot(ba), -0.5 if i == 0 else 0.0, 1.5 if i == len(pts) - 2 else 1.0)
		d = np.linalg.norm(P - a - t[..., None] * ba, axis=-1)
		m = d < best
		best = np.where(m, d, best)
		s = np.where(m, i + t, s)
	return s


def neck_weights(P):
	s = neck_param(P)
	r = [ramp(s, j - 0.3, j + 0.3) for j in range(4)]
	return {"Chest": 1 - r[0], "Neck": r[0] - r[1], "Neck2": r[1] - r[2], "Neck3": r[2] - r[3], "Head": r[3]}


# ---------------------------------------------------------------------------
# Ostrich anatomy (studs)
# ---------------------------------------------------------------------------

O_HIP_X = 0.36
O_LEG = dict(hip=(-0.05, 3.45), ankle=(-0.45, 1.78), ball=(0.06, 0.17), toe_base=(0.40, 0.08), toe_tip=(0.97, 0.06))
O_NECK = [(0, 1.02, 4.02), (0, 1.28, 5.24), (0, 1.42, 6.40), (0, 1.47, 7.44)]
O_HEAD = (0, 1.50, 7.58)
O_BEAK_TIP = (0, 2.13, 7.49)


def ostrich_bones():
	L = O_LEG
	n = O_NECK
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.05, 3.62), (0, -1.15, 3.80), "Root"),
		"Spine": ((0, -0.05, 3.64), (0, 0.55, 3.78), "Hips"),
		"Chest": ((0, 0.55, 3.78), n[0], "Spine"),
		"Neck": (n[0], n[1], "Chest"),
		"Neck2": (n[1], n[2], "Neck"),
		"Neck3": (n[2], n[3], "Neck2"),
		"Head": (n[3], O_BEAK_TIP, "Neck3"),
		"Jaw": ((0, 1.62, 7.46), (0, 2.07, 7.43), "Head"),
		"Tail1": ((0, -1.20, 3.92), (0, -1.55, 3.86), "Hips"),
		"Tail2": ((0, -1.55, 3.86), (0, -1.86, 3.50), "Tail1"),
	}
	for side, s in SIDES.items():
		x = s * O_HIP_X
		B[f"Wing{side}_Upper"] = ((s * 0.56, 0.60, 4.04), (s * 0.80, -0.22, 3.90), "Chest")
		B[f"Wing{side}_Lower"] = ((s * 0.80, -0.22, 3.90), (s * 0.74, -1.02, 3.48), f"Wing{side}_Upper")
		p = f"Leg{side}_"
		B[p + "Upper"] = ((x,) + L["hip"], (x,) + L["ankle"], "Hips")
		B[p + "Lower"] = ((x,) + L["ankle"], (x,) + L["ball"], p + "Upper")
		B[p + "Foot"] = ((x,) + L["ball"], (x,) + L["toe_base"], p + "Lower")
		B[p + "Toe"] = ((x,) + L["toe_base"], (x,) + L["toe_tip"], p + "Foot")
	return B


def ostrich_prims():
	P = []
	add = lambda fn, k, bones, label: P.append(Prim(fn, k, bones, label))
	# ---- plumage body: a big round egg of feathers, deep breast, round rump
	add(ellipsoid((0, -0.12, 3.68), (0.80, 1.28, 0.70), rot_x(4)), 0.0, body_weights, "plume")
	add(ellipsoid((0, 0.66, 3.74), (0.56, 0.56, 0.62)), 0.30, body_weights, "plume")  # breast
	add(ellipsoid((0, -0.92, 3.82), (0.62, 0.58, 0.54)), 0.30, body_weights, "plume")  # rump
	add(ellipsoid((0, -0.05, 3.22), (0.62, 0.92, 0.38)), 0.30, body_weights, "plume")  # belly
	# ---- neck: very long and bare, thick at the base, gentle S up to the head
	n = O_NECK
	add(ellipsoid((0, 0.98, 4.22), (0.34, 0.32, 0.42), rot_x(-15)), 0.20, neck_weights, "collar")  # neck base fluff
	add(cone(n[0], n[1], 0.29, 0.165), 0.14, neck_weights, "neck")
	add(cone(n[1], n[2], 0.165, 0.14), 0.08, neck_weights, "neck")
	add(cone(n[2], n[3], 0.14, 0.13), 0.08, neck_weights, "neck")
	# ---- head: small flat skull, broad short beak, big eyes
	add(ellipsoid(O_HEAD, (0.205, 0.25, 0.205)), 0.10, {"Head": 1.0}, "head")
	add(ellipsoid((0, 1.62, 7.66), (0.15, 0.16, 0.10)), 0.06, {"Head": 1.0}, "head")  # brow
	add(ellipsoid((0, 1.86, 7.53), (0.12, 0.28, 0.07), rot_x(-5)), 0.06, {"Head": 1.0}, "beak")  # upper bill
	add(ellipsoid((0, 1.82, 7.445), (0.105, 0.25, 0.05), rot_x(-3)), 0.025, {"Jaw": 1.0}, "beak")  # lower bill
	add(ellipsoid((0, 1.52, 7.46), (0.16, 0.18, 0.12)), 0.05, {"Head": 0.6, "Jaw": 0.4}, "head")  # throat
	for side, s in SIDES.items():
		# ---- bare muscular drumstick, long scaly shank, two-toed foot
		x = s * O_HIP_X
		up, lo, ft, to = (f"Leg{side}_" + b for b in ("Upper", "Lower", "Foot", "Toe"))
		L = O_LEG
		add(ellipsoid((s * 0.41, -0.04, 2.92), (0.29, 0.36, 0.55), rot_x(-12)), 0.10, {up: 1.0}, "thigh")
		add(cone((s * 0.39, -0.14, 2.60), (x, L["ankle"][0] + 0.02, L["ankle"][1] + 0.05), 0.23, 0.10), 0.12, {up: 1.0}, "thigh")
		add(ellipsoid((x, L["ankle"][0], L["ankle"][1]), (0.105, 0.12, 0.12)), 0.05, {up: 0.5, lo: 0.5}, "leg")  # ankle
		add(cone((x,) + L["ankle"], (x, L["ball"][0], L["ball"][1] + 0.04), 0.09, 0.08), 0.05, {lo: 1.0}, "leg")  # shank
		add(ellipsoid((x, 0.13, 0.11), (0.13, 0.17, 0.11)), 0.06, {ft: 1.0}, "toe")  # foot pad
		add(cone((x, 0.26, 0.095), (x, 0.86, 0.068), 0.112, 0.068), 0.05, {to: 1.0}, "toe")  # big inner toe
		add(cone((x, 0.86, 0.064), (x, 1.00, 0.05), 0.058, 0.028), 0.02, {to: 1.0}, "nail")
		add(cone((x + s * 0.07, 0.20, 0.08), (x + s * 0.21, 0.52, 0.055), 0.07, 0.05), 0.04, {to: 0.6, ft: 0.4}, "toe")  # small outer toe
	# ---- tail plumes
	add(ellipsoid((0, -1.42, 3.95), (0.34, 0.32, 0.30)), 0.14, {"Tail1": 1.0}, "tail")
	P.append(clump((0, -1.68, 3.62), (0, -0.45, -1.0), 0.30, 0.28, 0.44, {"Tail2": 1.0}, "tail", 0.10))
	for s in (-1, 1):
		P.append(clump((s * 0.22, -1.58, 3.55), (s * 0.3, -0.35, -1.0), 0.19, 0.24, 0.42, {"Tail2": 1.0}, "tail", 0.08))
	return P


def ostrich_feathers(sdf):
	"""Fluffy plumage: overlapping soft clumps over the body and a skirt over the thighs."""
	out = []
	c0 = np.array([0.0, -0.12, 3.66])
	for row, (th, ys, sz) in enumerate((
			(14, (-0.75, 0.0, 0.6), 1.15),
			(52, (-1.0, -0.45, 0.1, 0.62), 1.1),
			(150, (-0.55, 0.0, 0.45), 1.0))):
		for j, y in enumerate(ys):
			yy = y + (0.14 if row % 2 else 0.0)
			a = math.radians(th)
			for s in (-1, 1):
				d = np.array([s * math.sin(a), 0.0, math.cos(a)])
				o = c0 + np.array([0, yy, 0])
				p = surface_point(sdf, o, d, far=1.5)
				down = np.array([s * 0.35 * math.sin(a), -0.45, -1.0])
				c = p - d * 0.18 + np.array([0, 0, -0.05])
				out.append(clump(c, down, 0.36 * sz, 0.42 * sz, 0.28 * sz, body_weights, "plume", 0.18))
				if th < 20:
					break
	# skirt: longer clumps hanging over the tops of the thighs
	for y in (-0.75, -0.35, 0.05, 0.42):
		for s in (-1, 1):
			p = surface_point(sdf, c0 + np.array([0, y, -0.2]), (s * 0.75, 0.0, -0.66), far=1.5)
			out.append(clump(p + np.array([0, 0, -0.06]) - np.array([s * 0.08, 0, 0]), (s * 0.25, -0.3, -1.0), 0.26, 0.32, 0.26, body_weights, "plume", 0.14))
	out += ostrich_wings()
	return out


def wing_weights(side):
	wu, wl = f"Wing{side}_Upper", f"Wing{side}_Lower"

	def f(P):
		w = ramp(-P[..., 1], -0.05, 0.45)
		return {wu: 1.0 - w, wl: w}
	return f


def ostrich_wings():
	"""Folded wings lying on the body sides, a fringe of white plumes hanging
	from their lower and rear edges."""
	out = []
	for side, s in SIDES.items():
		ww = wing_weights(side)
		out.append(Prim(ellipsoid((s * 0.74, -0.22, 3.80), (0.17, 0.86, 0.44), rot_x(-8)), 0.12, ww, "wing"))
		out.append(Prim(ellipsoid((s * 0.62, 0.48, 3.95), (0.16, 0.36, 0.30), rot_x(-8)), 0.12, ww, "wing"))
		for i, (y, z, ln) in enumerate(((0.30, 3.40, 0.30), (-0.05, 3.30, 0.36), (-0.42, 3.26, 0.40), (-0.80, 3.30, 0.42), (-1.12, 3.40, 0.40), (-1.32, 3.62, 0.34))):
			xo = s * (0.84 - 0.10 * max(0, -y - 0.6))
			out.append(clump((xo, y, z), (s * 0.15, -0.45 - 0.3 * (i / 5), -1.0), 0.13, 0.30, ln, ww, "wingplume", 0.12))
	return out


def ostrich_eyes(sdf):
	return [surface_point(sdf, (0, 1.58, 7.63), (s * 1.0, 0.28, 0.08), far=0.5) for s in (-1, 1)]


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


def build_mesh(sdf, eyes=None):
	t0 = time.time()
	vox = CFG["voxel"]
	lo = np.array(CFG["bounds"][0], float)
	hi = np.array(CFG["bounds"][1], float)
	n = np.ceil((hi - lo) / vox).astype(int) + 1
	lo[0] = -vox * (n[0] - 1) / 2  # symmetric about x = 0
	xs = [lo[i] + vox * np.arange(n[i]) for i in range(3)]
	F = np.empty(tuple(n))
	X, Y = np.meshgrid(xs[0], xs[1], indexing="ij")
	for kz, z in enumerate(xs[2]):
		Pz = np.stack([X, Y, np.full_like(X, z)], axis=-1)
		F[:, :, kz] = sdf(Pz)
	verts, quads = surface_nets(F, lo, vox)
	print(f"  surface nets: {len(verts)} verts, {len(quads)} quads ({time.time() - t0:.1f}s)")
	me = bpy.data.meshes.new("Body")
	me.from_pydata(verts.tolist(), [], [list(map(int, q)) for q in quads])
	me.update()
	bm = bmesh.new()
	bm.from_mesh(me)
	bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
	for _ in range(2):
		bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if v.co.z > vox * 0.4], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
	bm.to_mesh(me)
	bm.free()
	ob = bpy.data.objects.new("Body", me)
	bpy.context.scene.collection.objects.link(ob)
	bpy.context.view_layer.objects.active = ob
	ob.select_set(True)
	tris = sum(len(p.vertices) - 2 for p in me.polygons)
	dec = ob.modifiers.new("Decimate", "DECIMATE")
	dec.decimate_type = "COLLAPSE"
	dec.ratio = CFG["target_tris"] / tris
	dec.use_collapse_triangulate = True
	bpy.ops.object.modifier_apply(modifier=dec.name)
	bm = bmesh.new()
	bm.from_mesh(me)
	bmesh.ops.symmetrize(bm, input=bm.verts[:] + bm.edges[:] + bm.faces[:], direction="X", dist=1e-4)
	bmesh.ops.triangulate(bm, faces=bm.faces)
	for v in bm.verts:
		if v.co.z < vox * 0.3:
			v.co.z = 0.0
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
	bm.to_mesh(me)
	bm.free()
	me.validate(verbose=False)
	bm = bmesh.new()
	bm.from_mesh(me)
	nonman = sum(1 for e in bm.edges if not e.is_manifold)
	bm.free()
	me.shade_smooth()
	print(f"  decimated: {len(me.polygons)} tris, {len(me.vertices)} verts, non-manifold edges {nonman}")
	if eyes is not None:
		add_lids(ob, sdf, eyes)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	# (60 degrees: the steep wall of the eye socket stays in one island with the face round it, no seams there)
	bpy.ops.uv.smart_project(angle_limit=math.radians(60 if eyes is not None else 35), island_margin=0.012, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	if eyes is not None and LID:
		# The lids get extra texels, so their lash line is crisp and smooth in the close-up.
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			if LID["tag"][poly.index] > 0:
				for li in poly.loop_indices:
					uv[li].uv = uv[li].uv * CFG.get("lid_uv", 4.0)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
		bpy.ops.object.mode_set(mode="OBJECT")
	return ob


def add_lids(ob, sdf, eyes):
	"""Upper and lower eyelids (bird_common's lid shells) appended to Body."""
	me = ob.data
	verts = np.array([v.co[:] for v in me.vertices])
	polys = [tuple(p.vertices) for p in me.polygons]
	re = CFG["eye_r"] * CFG.get("lid_eye", 1.0)

	def normal(c, h=0.003):
		g = np.array([sdf((c + e)[None])[0] - sdf((c - e)[None])[0] for e in np.eye(3) * h])
		return g / np.linalg.norm(g)
	ev = {s: (np.asarray(e, float), normal(np.asarray(e, float)), re) for s, e in zip(("L", "R"), eyes)}
	cfg = dict(BC.LID_CFG, **CFG.get("lids", {}))
	for which, upd in CFG.get("lid_shape", {}).items():
		BC.LID_SHAPE[which].update(upd)
	BC.LID_SOCKET.update(CFG.get("lid_socket", {}))
	lids = BC.fit_lids(verts, polys, {"R": ev["R"]}, cfg, CFG.get("lid_rs", (1.6, 7.0)))
	r = lids["R"]
	m = np.array([-1.0, 1.0, 1.0])
	lids["L"] = dict(r, c=r["c"] * m, E=r["E"] * m, fr=BC.lid_frame(r["fr"][0] * m))
	if CFG.get("lid_refine"):
		BC.refine_eye_region(me, lids, CFG["lid_refine"] * re, passes=1, extra=0.4)
		verts = np.array([v.co[:] for v in me.vertices])
		print(f"  eye region refined: {sum(len(p.vertices) - 2 for p in me.polygons)} tris")
	# The eye sits in a shallow socket whose rim hides the lids at rest (bird_common's LID_SOCKET).
	BC.refine_socket(me, lids, CFG.get("socket_edge", 0.55) * re, outer=2.6)
	BC.snap_socket(me, lids)
	verts = np.array([v.co[:] for v in me.vertices])
	verts, moved = BC.conform_head(verts, lids, out_reach=1.0, in_reach=1.0, plateau=0.1, falloff=0.8)
	me.vertices.foreach_set("co", verts.ravel())
	me.update()
	BC.tidy_eye_region(me, lids)
	verts = np.array([v.co[:] for v in me.vertices])
	rig = np.zeros(len(verts))
	for info in lids.values():
		d = verts - info["E"]
		dist = np.linalg.norm(d, axis=1)
		ang = np.arccos(np.clip((d / np.maximum(dist, 1e-9)[:, None]) @ info["fr"][0], -1, 1))
		rig = np.maximum(rig, smoothstep(info["reach"] + 1.6 * info["beta"], info["reach"] + 0.6 * info["beta"], ang) * (dist < info["Rs"] + 0.6 * info["re"]))
	V, F, VB, FT, FK = BC.lid_geometry(lids)
	bm = bmesh.new()
	bm.from_mesh(me)
	n0 = len(bm.verts)
	bv = [bm.verts.new(tuple(v)) for v in V]
	new_f = [bm.faces.new([bv[i] for i in f]) for f in F]
	bmesh.ops.recalc_face_normals(bm, faces=new_f)
	kind = {f: k for f, k in zip(new_f, FK)}
	for f in new_f:
		f.smooth = True
		for e in f.edges:
			if len({kind.get(g) for g in e.link_faces}) > 1:
				e.smooth = False
	bm.to_mesh(me)
	bm.free()
	me.update()
	npoly = len(me.polygons)
	tag = np.zeros(npoly, np.int64)
	tag[npoly - len(F):] = FT
	kd = np.zeros(npoly, np.int64)
	kd[npoly - len(F):] = FK
	bones = {}
	for sd in ("L", "R"):
		E, nn = lids[sd]["E"], lids[sd]["fr"][0]
		bones["Lid" + sd] = (tuple(E), tuple(E + nn * 0.8 * lids[sd]["Rs"]), "Head")
		bones["LidLow" + sd] = (tuple(E), tuple(E + nn * 0.6 * lids[sd]["Rs"]), "Head")
	LID.clear()
	LID.update(lids=lids, cfg=cfg, tag=tag, kind=kd, vert_bone={n0 + i: b for i, b in enumerate(VB)}, rigid=rig, bones=bones)
	print(f"  lids: {2 * len(F)} tris added, sphere R {r['Rs']:.3f} (eye r {re:.3f}, {math.degrees(r['beta']):.1f} deg), "
		f"head deviation {r['dev_min']:+.4f}..{r['dev_max']:+.4f} (conformed, max move {moved:.4f})")


def squint_frames(rig):
	"""Squint: the lids ease shut over frames 0..30 into a hard glare, then hold to 48."""
	out = []
	for f in range(BC.SQUINT_N + 1):
		s = BC.ease(min(f / BC.SQUINT_CLOSE, 1.0))
		b = {}
		for bone in LID_BONES:
			W = BC.lid_rot(LID["lids"][bone[-1]], "low" if "Low" in bone else "up", s, LID["cfg"])
			R0 = rig.rest[bone].to_3x3()
			q = (R0.inverted() @ Matrix([list(r) for r in W]) @ R0).to_quaternion()
			b[bone] = (Vector(), q)
		out.append(b)
	return out


def upscale_head_uvs(ob, factor=2.0):
	"""Give the head (eyes, beak) more texels and repack."""
	me = ob.data
	bpy.ops.object.mode_set(mode="EDIT")
	bm = bmesh.from_edit_mesh(me)
	uvl = bm.loops.layers.uv.active
	sel = CFG["head_sel"]
	for f in bm.faces:
		f.select = sel(f.calc_center_median())
	for f in bm.faces:
		if f.select:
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
	FI = -np.ones((S, S), np.int64)
	tp = np.zeros(nt, np.int64)
	me.loop_triangles.foreach_get("polygon_index", tp)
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
		FI[yy, xx] = tp[t]
	N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
	rasterize.face_index = FI
	return P, N, M


def dilate(img, M, iters=16):
	img = img.copy()
	M = M.copy()
	for _ in range(iters):
		acc = np.zeros_like(img)
		cnt = np.zeros(M.shape)
		for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
			acc += np.roll(np.roll(img * M[..., None], dy, 0), dx, 1)
			cnt += np.roll(np.roll(M, dy, 0), dx, 1)
		new = (~M) & (cnt > 0)
		img[new] = acc[new] / cnt[new][:, None]
		M = M | new
	img[~M] = img[M].mean(0)
	return img


class Painter:
	"""Texel positions / normals, nearest-primitive labels, per-clump strand coordinates, occlusion."""

	def __init__(self, ob, prims, sdf, eyes):
		self.P, self.N, self.M = rasterize(ob.data, TEX)
		fi = rasterize.face_index[self.M]
		self.lid_tag = LID["tag"][np.maximum(fi, 0)] * (fi >= 0) if LID else np.zeros(len(fi), np.int64)
		self.lid_kind = LID["kind"][np.maximum(fi, 0)] if LID else np.zeros(len(fi), np.int64)
		p = self.P[self.M]
		n = self.N[self.M]
		self.p, self.n = p, n
		D = np.stack([pr.fn(p) for pr in prims])
		labels = np.array([pr.label for pr in prims])
		near = np.argmin(D, axis=0)
		self.label = labels[near]
		self.D, self.labels = D, labels
		# strand coordinates along the nearest clump: t (-1 root .. 1 tip), u across it
		self.t = np.zeros(len(p))
		self.u = np.zeros(len(p))
		self.has_strand = np.zeros(len(p), bool)
		for i, pr in enumerate(prims):
			if pr.meta is None:
				continue
			m = near == i
			if not m.any():
				continue
			c, dn, hl, sd = pr.meta
			self.t[m] = ((p[m] - c) @ dn) / hl
			self.u[m] = (p[m] - c) @ sd
			self.has_strand[m] = True
		ao1 = np.clip(sdf(p + n * 0.05) / 0.05, 0, 1)
		ao2 = np.clip(sdf(p + n * 0.16) / 0.16, 0, 1)
		self.ao = 0.55 * ao1 + 0.45 * ao2
		self.eyes = eyes

	def soft_mask(self, labs, w=0.02):
		"""1 on texels of the given labels, a brushed blend across the seam."""
		isin = np.isin(self.labels, labs)
		if not isin.any():
			return np.zeros(len(self.p))
		da = self.D[isin].min(0)
		db = self.D[~isin].min(0) if (~isin).any() else np.full(len(self.p), 9.0)
		return smoothstep(w, -w, da - db)

	def eye(self, col, v, r=0.075, lash=True, sclera=(0.86, 0.74)):
		"""sclera: (top/bottom, corners) inner edge (x the eye's radius) of a pale off-white band round
		the edge of the eye, wider at the front and back corners so they stay white in the Squint slit."""
		p, x = self.p, self.p[:, 0]
		for i, eq in enumerate(self.eyes):
			s = -1 if i == 0 else 1
			d = p - eq
			side = (x * s) > abs(eq[0]) * 0.55
			e = np.sqrt((d[:, 1] / r) ** 2 + (d[:, 2] / (r * 0.86)) ** 2 + (d[:, 0] / (r * 1.4)) ** 2)
			col = mix(col, col * 0.66, smoothstep(1.55, 1.15, e) * side)  # socket shadow
			col = mix(col, C(v["iris"]), smoothstep(1.08, 0.94, e) * side)
			if sclera is not None:
				corner = (d[:, 1] / r) ** 2 / np.maximum(e * e, 1e-9)
				rin = sclera[0] + (sclera[1] - sclera[0]) * np.clip(corner, 0, 1)
				band = smoothstep(rin - 0.05, rin + 0.03, e) * smoothstep(1.08, 0.94, e) * side
				# a touch cooler and darker towards the top (not flat)
				sc = mix(np.tile(BC.SCLERA, (len(p), 1)), C((196, 198, 206)), 0.14 * smoothstep(-0.3 * r, 0.8 * r, d[:, 2]))
				col = mix(col, sc, band)
			pu = np.sqrt((d[:, 1] / (r * 0.55)) ** 2 + (d[:, 2] / (r * 0.55)) ** 2 + (d[:, 0] / r) ** 2)
			col = mix(col, C((24, 20, 20)), smoothstep(1.0, 0.8, pu) * side)
			if lash:  # dark upper lid line and lashes
				lid = smoothstep(1.32, 1.05, e) * smoothstep(0.0, 0.5 * r, d[:, 2]) * (1 - smoothstep(1.0, 0.9, e))
				col = mix(col, C((30, 26, 26)), lid * side * 0.9)
			hi = np.sqrt(((d[:, 1] + 0.3 * r) / (0.22 * r)) ** 2 + ((d[:, 2] - 0.3 * r) / (0.2 * r)) ** 2 + (d[:, 0] / r) ** 2)
			col = mix(col, C((250, 248, 240)), smoothstep(1.0, 0.5, hi) * side * 0.9)
		return col

	def finish(self, col):
		shade = 0.72 + 0.28 * self.ao
		col = col * shade[:, None]
		lid = self.lid_tag > 0
		if lid.any():
			# Lids wear the colour of the head just behind them at rest (nearest head texel).
			lids = LID["lids"]
			near = np.zeros(len(self.p), bool)
			for info in lids.values():
				near |= np.linalg.norm(self.p - info["E"], axis=1) < info["Rs"] * 1.6
			cand = np.nonzero(near & ~lid)[0]
			cp, cc = self.p[cand], col[cand]

			def sample(Ps, Ns):
				out = np.zeros((len(Ps), 3))
				for i in range(0, len(Ps), 512):
					d = ((Ps[i:i + 512, None, :] - cp[None]) ** 2).sum(-1)
					out[i:i + 512] = cc[np.argmin(d, 1)]
				return out
			col = col.copy()
			col[lid] = BC.paint_lid_texels(self.p[lid], self.lid_tag[lid], self.lid_kind[lid], lids, sample, push_to=CFG.get("lid_push", 1.9), lash_w=CFG.get("lid_lash", 0.28), fold_hi=CFG.get("lid_fold", 0.28), base=CFG.get("lid_base"))
		img = np.zeros((TEX, TEX, 3))
		img[self.M] = np.clip(col, 0, 1)
		return dilate(img, self.M)


OSTRICH_VARIANTS = {
	"Black": dict(top=(84, 80, 88), mid=(56, 53, 60), belly=(44, 42, 48), plume=(244, 242, 236), plume_root=(200, 198, 196),
		tail=(242, 240, 234), collar=(226, 222, 216), skin=(214, 172, 164), skin_dk=(178, 136, 130), thigh=(222, 164, 154),
		leg=(206, 146, 136), scute=(176, 112, 104), beak=(224, 182, 150), nail=(120, 104, 92), iris=(96, 66, 44)),
	"Grey": dict(top=(170, 156, 136), mid=(140, 126, 108), belly=(118, 106, 92), plume=(222, 214, 200), plume_root=(176, 166, 150),
		tail=(206, 196, 180), collar=(214, 206, 192), skin=(200, 182, 172), skin_dk=(160, 142, 134), thigh=(200, 178, 166),
		leg=(184, 164, 150), scute=(150, 130, 118), beak=(214, 186, 154), nail=(112, 98, 88), iris=(100, 70, 46)),
	"Tan": dict(top=(214, 178, 124), mid=(186, 148, 98), belly=(160, 124, 84), plume=(244, 232, 204), plume_root=(204, 182, 146),
		tail=(232, 214, 178), collar=(236, 224, 198), skin=(216, 184, 164), skin_dk=(178, 146, 128), thigh=(214, 176, 156),
		leg=(198, 160, 140), scute=(164, 126, 108), beak=(226, 194, 154), nail=(118, 100, 86), iris=(104, 72, 44)),
	"White": dict(top=(246, 244, 238), mid=(226, 222, 214), belly=(204, 200, 192), plume=(252, 252, 248), plume_root=(222, 220, 214),
		tail=(250, 250, 246), collar=(248, 246, 240), skin=(240, 206, 196), skin_dk=(206, 170, 162), thigh=(238, 200, 190),
		leg=(228, 186, 176), scute=(198, 156, 148), beak=(236, 204, 176), nail=(150, 132, 120), iris=(90, 64, 46)),
}


def paint_ostrich(pt, v):
	p, n, lab = pt.p, pt.n, pt.label
	x, y, z = p[:, 0], p[:, 1], p[:, 2]
	up = n[:, 2]
	lit = smoothstep(-0.6, 0.85, up)
	# --- bare skin everywhere first (neck, head, thighs, legs)
	col = mix(C(v["skin_dk"]), C(v["skin"]), lit)
	thigh = pt.soft_mask(["thigh"], 0.03)
	col = mix(col, mix(C(v["thigh"]) * 0.86, C(v["thigh"]), lit), thigh)
	leg = np.isin(lab, ["leg", "toe", "nail"])
	lc = mix(C(v["leg"]) * 0.85, C(v["leg"]), lit)
	scutes = (0.5 + 0.5 * np.cos(z * 48.0)) * smoothstep(0.1, 0.6, n[:, 1]) * (z < 1.7)
	toe_sc = (0.5 + 0.5 * np.cos(y * 44.0)) * smoothstep(0.2, 0.8, up) * (lab == "toe")
	lc = mix(lc, C(v["scute"]), np.clip(scutes * 0.45 + toe_sc * 0.35, 0, 1))
	col = mix(col, lc, leg * (1 - thigh))
	col = mix(col, C(v["nail"]) * (0.9 + 0.15 * lit[:, None]), (lab == "nail"))
	# --- plumage: body clumps with brushed strands, soft light top / dark belly
	body = pt.soft_mask(["plume", "wing", "collar"], 0.03)
	pc = mix(C(v["mid"]), C(v["top"]), lit)
	pc = mix(pc, C(v["belly"]), smoothstep(-0.2, -0.85, up) * 0.8)
	strands = 0.5 + 0.5 * np.sin(pt.u * 46.0 + np.sin(pt.t * 3.0) * 1.5)
	tip = smoothstep(0.1, 0.95, pt.t) * pt.has_strand
	pc = pc * (0.92 + 0.12 * strands[:, None] * pt.has_strand[:, None]) * (1.0 - 0.10 * tip[:, None])
	# folded wing: soft rows of coverts
	wg = (lab == "wing")
	rows = 0.5 + 0.5 * np.cos((y * 9.0 + z * 4.0))
	pc = pc * (1.0 - 0.06 * (rows * wg)[:, None])
	wash = 0.5 + 0.5 * np.sin(y * 2.2 + z * 1.6 + 0.7) * np.sin(z * 2.0 - y * 1.1)
	pc = pc * (0.96 + 0.06 * wash[:, None])
	# white down collar where the feathers meet the neck
	colr = (lab == "collar") * smoothstep(3.95, 4.25, z)
	pc = mix(pc, C(v["collar"]) * (0.92 + 0.1 * lit[:, None]), colr * 0.85)
	col = mix(col, pc, body)
	# --- wing and tail plumes: soft white plumes, greyer at the root
	pl = pt.soft_mask(["wingplume"], 0.06)
	plc = mix(C(v["plume_root"]), C(v["plume"]), smoothstep(-0.6, 0.6, pt.t))
	plc = plc * (0.92 + 0.08 * lit[:, None]) * (0.95 + 0.07 * strands[:, None])
	col = mix(col, plc, pl)
	tl = pt.soft_mask(["tail"], 0.03)
	tc = mix(C(v["plume_root"]), C(v["tail"]), smoothstep(-0.8, 0.4, pt.t + (lab == "tail") * (y < -1.5) * 0.5))
	tc = tc * (0.92 + 0.08 * lit[:, None]) * (0.95 + 0.07 * strands[:, None])
	col = mix(col, tc, tl)
	# --- neck: sparse down near the top of the head, a faint darker stripe at the back
	neck = (lab == "neck")
	back = smoothstep(0.2, -0.6, n[:, 1]) * neck
	col = mix(col, col * 0.92, back * 0.5)
	head = np.isin(lab, ["head", "beak", "eye"])
	crown = smoothstep(7.68, 7.78, z) * head * (lab != "beak")
	col = mix(col, mix(C(v["mid"]), C(v["top"]), 0.5) * 0.95, crown * 0.6)
	# --- beak: horn colour, mouth line, nostril
	bk = pt.soft_mask(["beak"], 0.012)
	bc = C(v["beak"]) * (0.9 + 0.14 * lit[:, None])
	col = mix(col, bc, bk)
	mouth = smoothstep(0.016, 0.0, np.abs(z - (7.482 - (y - 1.6) * 0.03))) * smoothstep(1.62, 1.70, y) * bk
	col = mix(col, C(v["beak"]) * 0.45, mouth * 0.8)
	for s in (-1, 1):
		d = np.linalg.norm((p - np.array([s * 0.07, 1.86, 7.58])) * np.array([1.4, 0.7, 1.4]), axis=1)
		col = mix(col, C(v["beak"]) * 0.55, smoothstep(0.03, 0.015, d) * bk)
	col = pt.eye(col, v, r=0.072)
	return pt.finish(col)


# ---------------------------------------------------------------------------
# Material / armature / skinning
# ---------------------------------------------------------------------------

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
	mat = bpy.data.materials.new(CFG["species"])
	mat.use_nodes = True
	nt = mat.node_tree
	bsdf = nt.nodes.get("Principled BSDF")
	tex = nt.nodes.new("ShaderNodeTexImage")
	tex.image = bpy.data.images.load(path, check_existing=True)
	nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
	bsdf.inputs["Roughness"].default_value = 0.88
	if "Specular IOR Level" in bsdf.inputs:
		bsdf.inputs["Specular IOR Level"].default_value = 0.2
	mat.use_backface_culling = True
	return mat, tex


def build_armature():
	B = CFG["bones"]()
	B.update(LID.get("bones", {}))
	ad = bpy.data.armatures.new("Armature")
	arm = bpy.data.objects.new("Armature", ad)
	bpy.context.scene.collection.objects.link(arm)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.object.mode_set(mode="EDIT")
	for name, (h, t, par) in B.items():
		eb = ad.edit_bones.new(name)
		eb.head = Vector(h)
		eb.tail = Vector(t)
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


def skin(ob, arm, prims, tau=0.05):
	me = ob.data
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3)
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
	if LID:
		# Rigid head around the eyes; lid vertices 100% on their lid bone, nothing else on lids.
		if "Head" not in names:
			names.append("Head")
			A = np.vstack([A, np.zeros(A.shape[1])])
		w = LID["rigid"][:A.shape[1]] if len(LID["rigid"]) >= A.shape[1] else np.concatenate([LID["rigid"], np.zeros(A.shape[1] - len(LID["rigid"]))])
		A = A * (1 - w)
		A[names.index("Head")] += w
		for b in LID_BONES:
			if b not in names:
				names.append(b)
				A = np.vstack([A, np.zeros(A.shape[1])])
		for vi, b in LID["vert_bone"].items():
			A[:, vi] = 0
			A[names.index(b), vi] = 1.0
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
# Posing: FK mirror of Blender's pose evaluation + side-plane bird-leg IK
# ---------------------------------------------------------------------------

def qx(deg):
	return Quaternion((1, 0, 0), math.radians(deg))


def qz(deg):
	return Quaternion((0, 0, 1), math.radians(deg))


def qy(deg):
	return Quaternion((0, 1, 0), math.radians(deg))


class Leg:
	"""Bird leg: Upper (drumstick, hip -> ankle), Lower (shank, ankle -> ball),
	Foot (pad, ball -> toe base), Toe (toe base -> tip). Angles are world pitches
	(negative = heel up / toes curled down)."""

	def __init__(self, rig, side):
		p = f"Leg{side}_"
		self.u, self.l, self.f, self.t = p + "Upper", p + "Lower", p + "Foot", p + "Toe"
		R = rig.rest
		self.A0 = R[self.u].translation.copy()
		self.B0 = R[self.l].translation.copy()
		self.C0 = R[self.f].translation.copy()
		self.TB0 = R[self.t].translation.copy()
		self.TTb = (R[self.t] @ Vector((0, rig.length[self.t], 0, 1))).to_3d()  # toe bone tail
		self.TT0 = self.TTb.copy()
		self.TT0.z = 0.0  # toe tip ground contact
		self.L1 = (self.B0 - self.A0).length
		self.L2 = (self.C0 - self.B0).length
		u = self.C0 - self.A0
		v = self.B0 - self.A0
		self.bend = 1.0 if (u.y * v.z - u.z * v.y) > 0 else -1.0

	def place(self, tip, a_toe, a_foot):
		"""Ball position for a toe tip on `tip` with the toe / foot pitched."""
		if a_toe >= 0:  # toes raised: pivot on the toe base
			TB = tip + (self.TB0 - self.TT0)
		else:  # heel and toe base lifted: pivot on the toe tip
			TB = tip + qx(a_toe) @ (self.TB0 - self.TT0)
		return TB + qx(a_foot) @ (self.C0 - self.TB0)

	def lowest(self, Cb, af, at):
		"""How far the pad / toe base / toe tip dip below the ground for this pose."""
		TB = Cb + qx(af) @ (self.TB0 - self.C0)
		TT = TB + qx(at) @ (self.TT0 - self.TB0)
		ext = (TT - TB).normalized() * 0.07  # the nail runs past the bone tip
		return min(Cb.z - self.C0.z * 0.92, TB.z - self.TB0.z * 0.92, TT.z + ext.z - 0.05)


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
		self.legs = {side: Leg(self, side) for side in SIDES}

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
		legs: side -> (ball target, foot pitch, toe pitch). Returns basis, posed, errors."""
		basis, posed, err = {}, {}, {}
		for name in self.order:
			if name in posed:
				continue
			key = next((k for k, lg in self.legs.items() if lg.u == name), None)
			if key is not None:
				leg = self.legs[key]
				Ct, af, at = legs[key]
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
				self.aim(leg.f, posed, basis, qx(af) @ (leg.TB0 - leg.C0))
				self.aim(leg.t, posed, basis, qx(at) @ (leg.TTb - leg.TB0))
				err[key] = (posed[leg.f].translation - Ct).length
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

	def rest_targets(self):
		return {k: (lg.C0.copy(), 0.0, 0.0) for k, lg in self.legs.items()}

	def hip(self, body, key):
		_, posed, _ = self.solve(body, self.rest_targets())
		return self.p0(self.legs[key].u, posed).translation

	def tip(self, body, bone="Head"):
		_, posed, _ = self.solve(body, self.rest_targets())
		return (posed[bone] @ Vector((0, self.length[bone], 0, 1))).to_3d()


# ---------------------------------------------------------------------------
# Clip helpers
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


def bump(t, c, w):
	d = (t - c + 0.5) % 1.0 - 0.5
	return math.exp(-(d / w) ** 2)


def leg_rest(leg, dy=0.0, a_foot=0.0, a_toe=0.0):
	tip = Vector((leg.TT0.x, leg.TT0.y + dy, 0.0))
	return leg.place(tip, a_toe, a_foot), a_foot, a_toe, True


def gait_leg(leg, u, g):
	"""Target for one leg at local phase u (0 = touchdown of the toe)."""
	duty, travel = g["duty"], g["travel"]
	y_td = leg.TT0.y + g["reach"]
	heel, toe = g["heel"], g["toe_off"]
	if u < duty:
		s = u / duty
		at = -toe * sstep((s - 0.8) / 0.2)
		af = at - heel * sstep((s - g.get("heel_at", 0.45)) / (1 - g.get("heel_at", 0.45)))
		# the toe lands slightly raised and slaps flat
		land = 1 - sstep(s / 0.12)
		at += g.get("slap", 10.0) * land
		tip = Vector((leg.TT0.x, y_td - travel * s, 0.0))
		return leg.place(tip, at, af), af, at, True
	w = (u - duty) / (1 - duty)
	C_lo = leg.place(Vector((leg.TT0.x, y_td - travel, 0.0)), -toe, -toe - heel)
	C_td = leg.place(Vector((leg.TT0.x, y_td, 0.0)), g.get("slap", 10.0), 0.0)
	e = sm5(w)
	peak = g.get("peak", 0.42)
	bmp = math.sin(math.pi * (w ** (math.log(0.5) / math.log(peak))))
	Cb = C_lo.lerp(C_td, e) + Vector((0, 0, g["lift"] * bmp))
	flex, curl = g["flex"], g["curl"]
	af = curve([(0, -toe - heel), (0.3, -flex), (0.7, -flex * 0.25), (0.9, 4.0), (1.0, 0.0)], w)
	at = af + curve([(0, -toe + toe + heel), (0.25, -curl), (0.6, -curl * 0.6), (0.85, 14.0), (1.0, g.get("slap", 10.0))], w)
	return Cb, af, at, False


def build_clip(rig, name, n, fn, loop=True):
	"""fn(t) -> (body dict, legs dict, dz). Body height is limited by what the
	planted legs can reach, smoothed, then the legs are solved by IK. A leg entry
	is (ball target, foot pitch, toe pitch, planted) or ("rel", f): f(A) ->
	(ball target, foot pitch, toe pitch), A = the hip in the final body pose.
	dz may be ("reach", frac, dz_max). Legs in the air are lifted to clear the ground."""
	frames, limits = [], []
	count = n if loop else n + 1
	for f in range(count):
		t = f / n
		body, legs, dz = fn(t)
		frac = 0.997
		if isinstance(dz, tuple):
			frac, dz = dz[1], dz[2]
		body.setdefault("Hips", {})
		lim = 9.0
		for key, lv in legs.items():
			if lv[0] == "rel" or not lv[3]:
				continue
			Ct = lv[0]
			lg = rig.legs[key]
			b0 = dict(body)
			hl = body["Hips"].get("loc", Vector())
			b0["Hips"] = dict(body["Hips"], loc=Vector((hl.x, hl.y, 0)))
			A = rig.hip(b0, key)
			Lmax = (lg.L1 + lg.L2) * frac
			dy = A.y - Ct.y
			if abs(dy) < Lmax:
				lim = min(lim, Ct.z + math.sqrt(Lmax ** 2 - dy * dy) - A.z)
		frames.append((body, legs, dz))
		limits.append(lim)
	limits = np.array(limits)
	dzs = np.minimum(np.array([fr[2] for fr in frames]), limits)
	k = np.array([0.15, 0.7, 0.15])
	for _ in range(2):
		if loop:
			dzs = k[0] * np.roll(dzs, 1) + k[1] * dzs + k[2] * np.roll(dzs, -1)
		else:
			pad = np.concatenate([dzs[:1], dzs, dzs[-1:]])
			dzs = k[0] * pad[:-2] + k[1] * pad[1:-1] + k[2] * pad[2:]
	if not loop:
		dzs[0], dzs[-1] = frames[0][2], frames[-1][2]
	dzs = np.minimum(dzs, limits)
	out = []
	maxerr = 0.0
	for f, ((body, legs, _), dz) in enumerate(zip(frames, dzs)):
		hl = body["Hips"].get("loc", Vector())
		body["Hips"] = dict(body["Hips"], loc=Vector((hl.x, hl.y, float(dz))))
		targets = {}
		for key, lv in legs.items():
			lg = rig.legs[key]
			if lv[0] == "rel":
				Cb, af, at = lv[1](rig.hip(body, key))
				planted = False
			else:
				Cb, af, at, planted = lv
			if not planted:
				dip = lg.lowest(Cb, af, at)
				if dip < 0:
					Cb = Cb + Vector((0, 0, -dip))
			targets[key] = (Cb, af, at)
		basis, posed, err = rig.solve(body, targets)
		maxerr = max([maxerr] + [e for k2, e in err.items() if legs[k2][0] != "rel" and legs[k2][3]])
		out.append(basis)
	print(f"  {name}: {count} frames, max planted-leg IK error {maxerr * 100:.2f} cm, body dz {dzs.min():+.3f}..{dzs.max():+.3f}")
	return out


def air_leg(rest, off_fn, air):
	"""A leg that lifts off its rest spot into a hip-relative pose and back."""
	if air <= 1e-4:
		return rest
	Cr, fr, tr = rest[0], rest[1], rest[2]

	def f(A):
		Ca, fa, ta = off_fn(A)
		return Cr.lerp(Ca, air), fr + (fa - fr) * air, tr + (ta - tr) * air
	return ("rel", f)


def V(y, z):
	return Vector((0.0, y, z))


def wing(side, spread=0.0, lift=0.0):
	s = SIDES[side]
	return qy(-s * lift) @ qz(s * spread)


def wings(body, spread, lift, lower_spread=0.0, lower_lift=0.0, flapL=0.0, flapR=0.0):
	body["WingL_Upper"] = {"rot": wing("L", spread, lift + flapL)}
	body["WingR_Upper"] = {"rot": wing("R", spread, lift + flapR)}
	body["WingL_Lower"] = {"rot": wing("L", lower_spread, lower_lift + flapL * 0.5)}
	body["WingR_Lower"] = {"rot": wing("R", lower_spread, lower_lift + flapR * 0.5)}


def neck(body, a1, a2, a3, head, yaw=(0.0, 0.0, 0.0, 0.0)):
	body["Neck"] = {"rot": qz(yaw[0]) @ qx(a1)}
	body["Neck2"] = {"rot": qz(yaw[1]) @ qx(a2)}
	body["Neck3"] = {"rot": qz(yaw[2]) @ qx(a3)}
	body["Head"] = {"rot": qz(yaw[3]) @ qx(head)}


# ---------------------------------------------------------------------------
# Clips
# ---------------------------------------------------------------------------

def clip_idle(rig):
	c = CFG["clip"]

	def fn(t):
		b = math.sin(math.tau * 2 * t)
		s1 = math.sin(math.tau * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		# snap head turns with holds (bird-like)
		yaw = curve([(0, 0), (0.10, 0), (0.14, 32), (0.34, 32), (0.38, -6), (0.52, -6), (0.56, -34), (0.74, -34), (0.79, 0), (1, 0)], t)
		tilt = curve([(0, 0), (0.12, 0), (0.15, 8), (0.34, 8), (0.38, 0), (0.55, 0), (0.58, -10), (0.74, -10), (0.79, 0), (1, 0)], t)
		ruffle = bump(t, 0.46, 0.025)
		shake = math.sin(math.tau * t * 22) * ruffle
		flick = bump(t, 0.86, 0.03)
		body = {
			"Hips": {"rot": qx(0.6 * b)},
			"Spine": {"rot": qx(0.8 * b) @ qy(6 * shake)},
			"Chest": {"rot": qx(-1.0 * b) @ qy(-8 * shake)},
			"Jaw": {"rot": qx(-10 * bump(t, 0.66, 0.02) - 8 * bump(t, 0.70, 0.02))},
			"Tail1": {"rot": qx(-14 * flick - 2 * b) @ qz(10 * math.sin(math.tau * t * 9) * flick)},
			"Tail2": {"rot": qx(-6 * flick) @ qz(3 * s1)},
		}
		a = c["idle_neck"]
		neck(body, a[0] + 2.0 * b + 2.5 * s1, a[1] - 1.5 * b, a[2] + 1.0 * b, a[3] + 2.0 * math.sin(math.tau * 3 * t),
			yaw=(yaw * 0.15 + 3 * s1, yaw * 0.25, yaw * 0.25 + tilt * 0.0, yaw * 0.35))
		body["Head"]["rot"] = body["Head"]["rot"] @ qy(tilt)
		wings(body, 6 * ruffle, 22 * ruffle + 3 * shake * 4, flapL=10 * shake, flapR=-10 * shake)
		return body, legs, -0.03 + 0.012 * b
	return build_clip(rig, "Idle", 72, fn)


def gait(speed, frames, duty, **kw):
	g = dict(duty=duty, travel=speed * duty * frames / FPS)
	g.update(kw)
	return g


def clip_walk(rig):
	c = CFG["clip"]
	g = gait(c["walk_speed"], 24, 0.62, **c["walk_g"])
	phase = {"L": 0.0, "R": 0.5}

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		s1 = math.sin(math.tau * t)
		c2 = math.cos(math.tau * 2 * t)
		pump = math.sin(math.tau * 2 * t + 0.6)
		body = {
			"Hips": {"rot": qx(-2.0 + 1.2 * c2) @ qy(4.0 * s1) @ qz(3.0 * s1)},
			"Spine": {"rot": qy(-1.5 * s1)},
			"Chest": {"rot": qx(-0.8 * c2) @ qy(-2.0 * s1)},
			"Jaw": {"rot": qx(0)},
			"Tail1": {"rot": qz(6 * math.sin(math.tau * t + 1.0)) @ qx(-2 + 3 * c2)},
			"Tail2": {"rot": qz(7 * math.sin(math.tau * t + 0.2)) @ qx(4 * math.cos(math.tau * 2 * t - 0.8))},
		}
		a = c["walk_neck"]
		neck(body, a[0] + 3.5 * pump, a[1] - 3.0 * pump, a[2] + 1.5 * pump, a[3] - 2.0 * pump,
			yaw=(-3 * s1, -2 * s1, 2 * s1, 3 * s1))
		wings(body, 4, 3 + 3 * c2, flapL=2 * c2, flapR=2 * c2)
		return body, legs, -0.02 + 0.06 * math.cos(math.tau * 2 * (t - g["duty"] / 2))
	return build_clip(rig, "Walk", 24, fn)


def run_like(rig, name, frames, speed, duty, g_kw, pose):
	g = gait(speed, frames, duty, **g_kw)
	phase = {"L": 0.0, "R": 0.5}
	fl = 0.5 * duty + 0.25  # middle of the flight after each foot's stance

	def fn(t):
		legs = {k: gait_leg(rig.legs[k], (t - ph) % 1.0, g) for k, ph in phase.items()}
		s1 = math.sin(math.tau * t)
		c2 = math.cos(math.tau * 2 * (t - fl))  # 1 at mid-flight, -1 at mid-stance
		body = {
			"Hips": {"rot": qx(pose["pitch"] + 2.5 * c2) @ qy(pose["roll"] * s1) @ qz(pose["yaw"] * s1)},
			"Spine": {"rot": qx(-1.5 * c2) @ qy(-2 * s1)},
			"Chest": {"rot": qx(1.0 * c2)},
			"Jaw": {"rot": qx(pose.get("jaw", 0.0))},
			"Tail1": {"rot": qx(pose["tail"] + 6 * c2) @ qz(6 * s1)},
			"Tail2": {"rot": qx(-4 + 8 * math.cos(math.tau * 2 * (t - fl) - 0.9)) @ qz(8 * math.sin(math.tau * t - 0.8))},
		}
		a = pose["neck"]
		pump = math.cos(math.tau * 2 * (t - fl) - 0.5)
		neck(body, a[0] + 4 * pump, a[1] - 3 * pump, a[2] - 2 * pump, a[3] + 4 * pump, yaw=(-2 * s1, -2 * s1, 2 * s1, 2 * s1))
		flap = pose["flap"] * math.cos(math.tau * 2 * (t - fl) + 0.6)
		wings(body, pose["spread"], pose["lift"], pose["spread"] * 0.4, 0, flapL=flap - 6 * s1, flapR=flap + 6 * s1)
		return body, legs, pose["dz0"] + pose["bob"] * c2
	return build_clip(rig, name, frames, fn)


def clip_run(rig):
	c = CFG["clip"]
	return run_like(rig, "Run", c["run_frames"], c["run_speed"], c["run_duty"], c["run_g"], c["run_pose"])


def clip_flee(rig):
	c = CFG["clip"]
	return run_like(rig, "Flee", c["flee_frames"], c["flee_speed"], c["flee_duty"], c["flee_g"], c["flee_pose"])


def clip_graze(rig):
	"""Bend down, peck at the grass in front of the toes, raise the head and gulp.
	The neck bend for each frame is found by bisection so the beak meets the
	ground exactly on each peck."""
	c = CFG["clip"]
	pecks = (0.20, 0.31, 0.43, 0.56, 0.66)
	ground_z = c["peck_z"]

	def pose(t, b, L, dz=0.0):
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		body = {
			"Hips": {"rot": qx(-c["graze_pitch"] * L)},
			"Spine": {"rot": qx(-4 * L)},
			"Chest": {"rot": qx(-6 * L)},
			"Jaw": {"rot": qx(0)},
			"Tail1": {"rot": qx(-10 * L) @ qz(5 * math.sin(math.tau * t))},
			"Tail2": {"rot": qz(5 * math.sin(math.tau * t - 0.6))},
		}
		a = c["idle_neck"]
		w = c["graze_split"]
		neck(body, a[0] - b * w[0], a[1] - b * w[1], a[2] - b * w[2], 0.0)
		# the beak points down at the grass: aim the head at a world pitch
		bb = dict(body, Hips=dict(body["Hips"], loc=Vector((0, 0, dz))))
		p = rig.tip(bb, "Head") - rig.tip(bb, "Neck3")
		cur = math.degrees(math.atan2(p.z, p.y))
		body["Head"] = {"rot": qx(c["peck_pitch"] * L - cur * L + a[3] * (1 - L))}
		wings(body, 3 * L, 4 * L)
		return body, legs

	def fn(t):
		L = curve([(0, 0), (0.12, 1), (0.74, 1), (0.86, 0), (1, 0)], t)
		pk = sum(bump(t, pc, 0.022) for pc in pecks)
		dz = -c["graze_dz"] * L
		gulp = bump(t, 0.92, 0.03)
		hover = c["hover_z"]
		body0, legs = pose(t, 0.0, L, dz)
		b0 = dict(body0, Hips=dict(body0["Hips"], loc=Vector((0, 0, dz))))
		z_rest = rig.tip(b0).z
		target = z_rest + (hover - z_rest) * L
		target = target + (ground_z - target) * min(pk, 1.0) * L
		lo, hi = -20.0, 240.0
		for _ in range(22):
			m = (lo + hi) / 2
			bb, _ = pose(t, m, L, dz)
			bb["Hips"] = dict(bb["Hips"], loc=Vector((0, 0, dz)))
			if rig.tip(bb).z > target:
				lo = m
			else:
				hi = m
		body, legs = pose(t, (lo + hi) / 2, L, dz)
		if pk > 0.9 and "--debug" in sys.argv:
			bb = dict(body, Hips=dict(body["Hips"], loc=Vector((0, 0, dz))))
			print("    peck", round(t, 3), "bend", round((lo + hi) / 2, 1), "tip", tuple(round(v, 2) for v in rig.tip(bb)))
		body["Jaw"] = {"rot": qx(-14 * sum(bump(t, pc + 0.03, 0.02) for pc in pecks) - 10 * gulp)}
		body["Neck3"]["rot"] = body["Neck3"]["rot"] @ qx(-8 * gulp)
		body["Head"]["rot"] = body["Head"]["rot"] @ qx(14 * gulp)
		return body, legs, dz
	return build_clip(rig, "Graze", 96, fn)


def clip_startle(rig):
	"""Flinch, tall alarm stretch on the toes (wings up, beak open), crouch, a hop
	with a big forward kick, heavy landing, settle back to the stand."""
	c = CFG["clip"]
	n = c["startle_frames"]
	H = c["scale"]

	def fn(w):
		flinch = math.sin(math.pi * min(w / 0.12, 1.0)) ** 2
		tall = sstep((w - 0.08) / 0.12) * (1 - sstep((w - 0.33) / 0.08))
		air = sstep((w - 0.43) / 0.05) * (1 - sstep((w - 0.60) / 0.06))
		land = bump(w, 0.67, 0.05)
		settle = sstep((w - 0.62) / 0.3)
		dz = curve([(0, 0), (0.06, -0.16), (0.12, -0.06), (0.22, 0.42), (0.32, 0.46), (0.40, -0.18), (0.47, 0.95),
			(0.55, 0.80), (0.63, -0.05), (0.69, -0.32), (0.78, 0.06), (0.88, -0.03), (1, 0)], w) * H
		legs = {}
		toes = 38 * tall  # up on the toes in the stretch
		for k, lg in rig.legs.items():
			r = leg_rest(lg, 0.0, -toes - 8 * bump(w, 0.40, 0.03), 0.0)
			kick = (k == c["kick_leg"])

			def off(A, kick=kick, w=w):
				# tucked leg folds up; kicking leg strikes forward and down, then both reach for the landing
				kk = curve([(0, 0), (0.45, 0), (0.51, 1), (0.56, 0.7), (0.62, 0), (1, 0)], w) if kick else 0.0
				tuck = V(0.45 * H, -2.0 * H)
				strike = V(1.75 * H, -2.45 * H)
				reach = V(0.15 * H, -3.0 * H)
				lr = sstep((w - 0.55) / 0.07)
				Cb = tuck.lerp(strike, kk).lerp(reach, lr)
				return A + Cb, -70 + 60 * kk + 60 * lr, -95 + 85 * kk + 90 * lr
			legs[k] = air_leg(r, off, air)
		pitch = 7 * tall - 4 * flinch + curve([(0, 0), (0.40, 0), (0.48, 14), (0.56, 10), (0.66, -9), (0.78, 2), (1, 0)], w)
		thrash = math.sin(math.tau * (w - 0.6) / 0.22) * sstep((w - 0.62) / 0.05) * (1 - settle * 0.0) * (1 - sstep((w - 0.86) / 0.1))
		body = {
			"Hips": {"rot": qx(pitch)},
			"Spine": {"rot": qx(3 * tall)},
			"Chest": {"rot": qx(4 * tall - 3 * flinch)},
			"Jaw": {"rot": qx(-26 * bump(w, 0.27, 0.07) - 12 * land)},
			"Tail1": {"rot": qx(-30 * tall - 20 * air + 10 * land)},
			"Tail2": {"rot": qx(-10 * tall) @ qz(14 * math.sin(math.tau * w * 3) * (tall + air))},
		}
		a = c["idle_neck"]
		up = c["startle_up"]
		neck(body,
			a[0] + 12 * flinch + up[0] * tall - 10 * air + 8 * land,
			a[1] - 10 * flinch + up[1] * tall + 5 * air - 10 * land,
			a[2] + up[2] * tall + 6 * air,
			a[3] + 8 * flinch + up[3] * tall - 6 * air + 10 * land,
			yaw=(10 * thrash, -14 * thrash, 8 * thrash, -12 * thrash))
		flap = 30 * math.sin(math.tau * (w - 0.42) / 0.12) * air
		wings(body, 10 * flinch + 60 * tall + 70 * air + 10 * land, 8 * flinch + 42 * tall + 40 * air, 20 * tall + 30 * air, 10 * tall,
			flapL=flap, flapR=flap)
		return body, legs, ("reach", 0.999, dz)
	return build_clip(rig, "Startle", n, fn, loop=False)


def clip_struggle(rig):
	"""Held: alternating forward kicks while hopping on the standing leg, neck
	thrashing, wings beating, beak hissing."""
	c = CFG["clip"]
	H = c["scale"]

	def fn(w):
		legs = {}
		kicks = {}
		for k, ph in (("L", 0.0), ("R", 0.5)):
			u = (w - ph) % 1.0
			kk = curve([(0, 0), (0.06, 0), (0.20, 1), (0.28, 0.75), (0.40, 0), (1, 0)], u)
			air = sstep((u - 0.02) / 0.06) * (1 - sstep((u - 0.38) / 0.07))
			kicks[k] = (kk, air)
		for k, lg in rig.legs.items():
			other = "R" if k == "L" else "L"
			ok = kicks[other][0]
			r = leg_rest(lg, 0.0, -30 * ok, 0.0)
			kk, air = kicks[k]

			def off(A, kk=kk):
				tuck = V(0.55 * H, -2.05 * H)
				strike = V(1.7 * H, -2.5 * H)
				return A + tuck.lerp(strike, kk), -75 + 65 * kk, -100 + 90 * kk
			legs[k] = air_leg(r, off, air)
		kL, kR = kicks["L"][0], kicks["R"][0]
		side = kL - kR  # + when the left leg kicks (weight on the right)
		thr = math.sin(math.tau * (w + 0.1))
		thr2 = math.sin(math.tau * 2 * (w + 0.05))
		body = {
			"Hips": {"rot": qx(10 * (kL + kR) - 3) @ qy(7 * side) @ qz(12 * math.sin(math.tau * (w + 0.15)))},
			"Spine": {"rot": qz(-4 * thr) @ qx(-4 * (kL + kR))},
			"Chest": {"rot": qz(-5 * thr) @ qy(-4 * side)},
			"Jaw": {"rot": qx(-22 - 8 * thr2)},
			"Tail1": {"rot": qx(-20 - 10 * thr2) @ qz(20 * math.sin(math.tau * 2 * w))},
			"Tail2": {"rot": qz(18 * math.sin(math.tau * 2 * w - 0.9))},
		}
		a = c["idle_neck"]
		neck(body, a[0] - 10 + 12 * thr2, a[1] + 6 - 10 * thr2, a[2] + 4 * thr2, a[3] + 6 + 8 * thr2,
			yaw=(28 * thr, 26 * math.sin(math.tau * (w + 0.02)), 18 * math.sin(math.tau * (w - 0.06)), -22 * math.sin(math.tau * (w - 0.1))))
		flap = 38 * math.sin(math.tau * 4 * w)
		wings(body, 62, 38, 30, 8, flapL=flap, flapR=flap)
		dz = 0.10 * H + 0.12 * H * abs(math.sin(math.tau * 2 * w + 0.6))
		return body, legs, ("reach", 0.999, dz)
	return build_clip(rig, "Struggle", 24, fn)


def clip_exhausted(rig):
	"""Spent: neck sagging low, beak open panting, wings loose off the body,
	heavy breaths, weight rocking from foot to foot."""
	c = CFG["clip"]

	def fn(t):
		br = math.sin(math.tau * 4 * t)
		pant = math.sin(math.tau * 16 * t)
		sway = math.sin(math.tau * t)
		legs = {k: leg_rest(lg) for k, lg in rig.legs.items()}
		legs["L"] = leg_rest(rig.legs["L"], 0.0, -14 * max(sway, 0) ** 2)
		legs["R"] = leg_rest(rig.legs["R"], 0.0, -14 * max(-sway, 0) ** 2)
		body = {
			"Hips": {"rot": qx(-5 + 1.5 * br) @ qy(5 * sway)},
			"Spine": {"rot": qx(-3.0 * br)},
			"Chest": {"rot": qx(-4 + 3.5 * br) @ qy(-2 * sway)},
			"Jaw": {"rot": qx(-18 - 6 * pant)},
			"Tail1": {"rot": qx(10 + 2 * br) @ qz(3 * sway)},
			"Tail2": {"rot": qx(8) @ qz(3 * math.sin(math.tau * t - 0.6))},
		}
		e = c["tired_neck"]
		neck(body, e[0] + 3 * br, e[1] - 2 * br, e[2] + 2 * math.sin(math.tau * 4 * t - 0.8), e[3] + 2 * math.sin(math.tau * 4 * t - 1.2),
			yaw=(4 * sway, 3 * math.sin(math.tau * t - 0.5), 2 * math.sin(math.tau * t - 1.0), 2 * sway))
		wings(body, 16, -6 + 4 * br, 8, -6, flapL=2 * pant * 0.5, flapR=2 * pant * 0.5)
		return body, legs, -c["tired_dz"] - 0.03 * c["scale"] * br
	return build_clip(rig, "Exhausted", 72, fn)


def bake_action(arm, name, frames, loop=True):
	ad = arm.animation_data_create()
	ad.action = None
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	# Squint keys only the lid bones; every other clip leaves them unkeyed (open).
	keyed = [pb for pb in arm.pose.bones if (pb.name in LID_BONES) == (name == SQUINT)]
	n = len(frames) if loop else len(frames) - 1
	prev = {}
	for f in range(n + 1):
		basis = frames[f % len(frames)]
		for pb in keyed:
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
		export_force_sampling=False, export_def_bones=True, export_materials="EXPORT",  # keyed channels only
		export_image_format="AUTO", export_normals=True, export_texcoords=True,
		export_optimize_animation_size=False, export_anim_slide_to_zero=False,
		export_frame_range=False, export_nla_strips_merged_animation_name=name or "Animation",
	)


def clear():
	bpy.ops.wm.read_factory_settings(use_empty=True)


def eval_coords(arm, body, act, frames):
	set_action(arm, act)
	out = []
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
	sp = CFG["species"]
	rows = []
	ok_all = True
	for path in paths:
		clear()
		bpy.ops.import_scene.gltf(filepath=path)
		objs = list(bpy.context.scene.objects)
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
			want = ALL_CLIPS
		have = [a.name.split("_Armature")[0].split("|")[0] for a in acts]
		lerr = []
		BC.check_lid_keys(base, arm, lerr)
		miss_act = [c for c in want if c not in have]
		extra = clip is not None and len(acts) != 1
		kb = os.path.getsize(path) / 1024
		size = mx - mn
		(zl, zh), (yl, yh), (xl, xh) = CFG["size_ok"]
		size_ok = zl <= size.z <= zh and yl <= size.y <= yh and xl <= size.x <= xh
		ok = (not missing and not miss_act and not extra and kb < 1536 and abs(minz) <= 0.02
			and len(meshes) == 1 and size_ok and 1200 <= tris <= 4500)
		ok = ok and not lerr
		for e in lerr:
			print("  " + e)
		ok_all &= ok
		rows.append((base, tris, len(bones), " ".join(an), minz, size, kb, ok, missing, miss_act))
		if base == f"{sp}_{CFG['check_variant']}.glb":
			body = meshes[0]
			for cname in CLIPS:
				act = acts[have.index(cname)]
				f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
				cos = eval_coords(arm, body, act, range(f0, f1 + 1))
				lows = [c[:, 2].min() for c in cos]
				first_last = np.abs(cos[0] - cos[-1]).max()
				msg = f"  {cname:9} lowest vertex per frame: min {min(lows):+.3f} max {max(lows):+.3f}  first/last diff {first_last:.4f}"
				if cname in speeds:
					v = speeds[cname]
					slide = []
					for a, b in zip(cos[:-1], cos[1:]):
						g = (a[:, 2] < 0.012) & (b[:, 2] < 0.012)
						if g.any():
							vy = (b[g, 1] - a[g, 1]) * FPS
							slide.append(np.median(np.abs(vy - (-v))))
					msg += f"  planted-foot speed error (median per frame) max {max(slide) if slide else float('nan'):.3f} studs/s (target {v})"
				if cname == "Graze":
					msg += f"  head lowest {min(c[c[:, 1] > CFG['beak_y'], 2].min() for c in cos):+.3f}"
				if min(lows) < (-0.05 if cname == "Walk" else -0.08):
					ok_all = False
					msg += "  BELOW GROUND"
				if cname not in ONE_SHOTS and first_last > 1e-3:
					ok_all = False
					msg += "  NOT LOOPING"
				print(msg)
			lerr = []
			BC.lid_checks(None, arm, body, lerr, lids=LID["lids"],
				clips={a.name.split("_Armature")[0].split("|")[0]: int(a.frame_range[1]) for a in acts})
			for e in lerr:
				print("  LID ERROR: " + e)
			ok_all &= not lerr
	print()
	print(f"{'file':28} {'tris':>5} {'bones':>5} {'minZ':>6} {'size (x y z)':>18} {'KB':>6}  ok  actions")
	for r in rows:
		s = r[5]
		print(f"{r[0]:28} {r[1]:5d} {r[2]:5d} {r[4]:+6.3f} {s.x:5.2f} {s.y:5.2f} {s.z:5.2f} {r[6]:7.0f}  {'OK' if r[7] else 'BAD'}  {r[3]}")
		if r[8] or r[9]:
			print("   missing bones:", r[8], "missing actions:", r[9])
	if not ok_all:
		raise SystemExit(f"{sp.upper()} CHECKS FAILED")
	return rows


# ---------------------------------------------------------------------------
# Preview rendering (Cycles CPU, 1 thread, few samples)
# ---------------------------------------------------------------------------

def setup_render(res, samples=12):
	sc = bpy.context.scene
	sc.render.engine = "CYCLES"
	sc.cycles.device = "CPU"
	sc.cycles.samples = samples
	sc.cycles.use_denoising = True
	sc.cycles.max_bounces = 3
	sc.render.threads_mode = "FIXED"
	sc.render.threads = 1
	sc.render.resolution_x, sc.render.resolution_y = res
	sc.render.resolution_percentage = 100
	sc.view_settings.view_transform = "Standard"
	world = bpy.data.worlds.new("Sky")
	world.use_nodes = True
	nt = world.node_tree
	bg = nt.nodes["Background"]
	bg.inputs["Color"].default_value = (0.42, 0.62, 0.95, 1)
	bg.inputs["Strength"].default_value = 1.4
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


def import_model(path, loc=(0, 0, 0), yaw=0.0):
	before = set(bpy.context.scene.objects)
	bpy.ops.import_scene.gltf(filepath=path)
	new = [o for o in bpy.context.scene.objects if o not in before]
	arm = next(o for o in new if o.type == "ARMATURE")
	for o in new:
		if o.parent is None:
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


def still(path, var, clip, frame, yaw, cam, res=(900, 500), samples=12, extra=None):
	clear()
	setup_render(res, samples)
	arm, acts = import_model(os.path.join(OUT_ANIM, f"{CFG['species']}_{var}.glb"), (0, 0, 0), yaw)
	set_action(arm, acts[clip])
	bpy.context.scene.frame_set(frame)
	if extra:
		extra()
	camera(*cam)
	render(path)


def contact_sheet(path, rows, cell=(330, 330), cam=None):
	cw, ch = cell
	nc = max(len(r) for r in rows)
	sheet = np.ones((ch * len(rows), cw * nc, 4))
	for r, row in enumerate(rows):
		for c, (clip, f, var) in enumerate(row):
			p = f"/tmp/{CFG['species'].lower()}_cell_{clip}_{f}.png"
			still(p, var, clip, f, -90, cam[clip] if isinstance(cam, dict) else cam, cell, 8)
			y0 = (len(rows) - 1 - r) * ch
			sheet[y0:y0 + ch, c * cw:(c + 1) * cw] = load_png(p)
	im = bpy.data.images.new("sheet", cw * nc, ch * len(rows))
	im.pixels.foreach_set(sheet.ravel().astype(np.float32))
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()


def previews(which):
	os.makedirs(OUT_PREV, exist_ok=True)
	t0 = time.time()
	sp = CFG["species"]
	name = sp.lower()
	H = CFG["height"]
	names = list(CFG["variants"])
	pv = CFG["preview"]
	if "lineup" in which:
		clear()
		setup_render((900, 420), 12)
		gap = pv["gap"]
		for i, v in enumerate(names):
			arm, acts = import_model(os.path.join(OUT_ANIM, f"{sp}_{v}.glb"), ((i - 1.5) * gap, 0, 0), -62)
			set_action(arm, acts["Idle"])
		bpy.context.scene.frame_set(0)
		camera((0, -H * 4.6, H * 0.75), (0, 0, H * 0.48), 50)
		render(os.path.join(OUT_PREV, f"{name}_lineup.png"))
		print(f"  lineup rendered ({time.time() - t0:.0f}s)")
	side = ((0.6, -H * 2.1, H * 0.56), (0.6, 0, H * 0.52), 45)
	if "action" in which:
		fr = pv["action_frames"]
		contact_sheet(os.path.join(OUT_PREV, f"{name}_action.png"), [
			[("Startle", f, names[0]) for f in fr["Startle"]],
			[("Flee", f, names[1]) for f in fr["Flee"]],
			[("Struggle", f, names[2]) for f in fr["Struggle"]],
			[("Exhausted", f, names[3]) for f in fr["Exhausted"]]], cam=side)
		print(f"  action sheet rendered ({time.time() - t0:.0f}s)")
	if "motion" in which:
		contact_sheet(os.path.join(OUT_PREV, f"{name}_motion.png"), [
			[("Walk", f, names[0]) for f in (0, 6, 12, 18)],
			[("Run", f, names[1]) for f in (0, 3, 6, 9)],
			[("Graze", f, names[2]) for f in (0, 14, 21, 60)]], cam=side)
		print(f"  motion sheet rendered ({time.time() - t0:.0f}s)")
	if "scale" in which:
		still(os.path.join(OUT_PREV, f"{name}_scale.png"), names[0], "Idle", 0, -90,
			((1.8, -H * 2.7, H * 0.5), (1.8, 0, H * 0.48), 40), extra=lambda: capsule_player((H * 0.75 + 1.0, 0.0)))
	if "head" in which:
		hz = CFG["head_z"]
		still(os.path.join(OUT_PREV, f"{name}_head.png"), names[0], "Idle", 0, -90,
			((CFG["beak_y"], -H * 0.55, hz + 0.2), (CFG["beak_y"] - 0.2, 0, hz), 50), (600, 450))
	if "squint" in which:
		squint_preview()
		print(f"  squint close-up rendered ({time.time() - t0:.0f}s)")
	print(f"  previews done ({time.time() - t0:.0f}s)")


def squint_preview():
	"""Head close-up, 3/4 front: rest next to Squint's held last frame, light and dark variant."""
	sp = CFG["species"]
	w, h = 450, 250
	tiles = []
	re = CFG["eye_r"] * CFG.get("lid_eye", 1.0)
	d = np.array((0.7, 0.7, 0.14))
	d /= np.linalg.norm(d)
	for v in CFG["squint_variants"]:
		for f in (None, BC.SQUINT_N):
			clear()
			setup_render((w, h), 14)
			arm, acts = import_model(os.path.join(OUT_ANIM, f"{sp}_{v}.glb"), (0, 0, 0), 0.0)
			arm.animation_data_create()
			arm.animation_data.action = None
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			if f is not None:
				set_action(arm, acts[SQUINT])
				bpy.context.scene.frame_set(f)
			bpy.context.view_layer.update()
			bl, br = arm.data.bones["LidL"], arm.data.bones["LidR"]
			hc = np.array((arm.matrix_world @ ((bl.tail_local + br.tail_local) / 2))[:]) + np.array([0, 0.25, 0.1]) * re
			camera(tuple(hc + d * re * 30.0), tuple(hc), 60)
			p = f"/tmp/{sp}_squint_{v}_{f}.png"
			render(p)
			tiles.append(load_png(p))
	sheet = np.ones((h * 2, w * 2, 4))
	for i, t in enumerate(tiles):
		r, c = divmod(i, 2)
		sheet[(1 - r) * h:(2 - r) * h, c * w:(c + 1) * w] = t
	sheet[:, w - 1:w + 1] = 1
	sheet[h - 1:h + 1, :] = 1
	im = bpy.data.images.new("sheet", w * 2, h * 2)
	im.pixels.foreach_set(sheet.ravel().astype(np.float32))
	im.filepath_raw = os.path.join(OUT_PREV, f"{sp.lower()}_squint.png")
	im.file_format = "PNG"
	im.save()


# ---------------------------------------------------------------------------

def build_scene():
	clear()
	prims = CFG["prims"]()
	sdf0 = make_sdf(prims)
	prims += CFG["feathers"](sdf0)
	sdf1 = make_sdf(prims)
	eyes = CFG["eyes"](sdf1)
	for s, e in zip((-1, 1), eyes):
		prims.append(Prim(ellipsoid(e - np.array([s * 0.018 * CFG["scale"], 0, 0]), np.array((0.05, 0.068, 0.058)) * CFG["eye_r"] / 0.072), 0.02, {"Head": 1.0}, "eye"))
	sdf = make_sdf(prims)
	eyes = [e for e in CFG["eyes"](sdf)]
	body = build_mesh(sdf, eyes)
	upscale_head_uvs(body)
	print("  painting textures")
	painter = Painter(body, prims, sdf, eyes)
	os.makedirs(OUT_TEX, exist_ok=True)
	tex_paths = {}
	for v, spec in CFG["variants"].items():
		img = CFG["paint"](painter, spec)
		pth = os.path.join(OUT_TEX, f"{CFG['species']}_{v}.png")
		save_png(img, pth, f"{CFG['species']}_{v}")
		tex_paths[v] = pth
	me = body.data
	co = np.zeros(len(me.vertices) * 3)
	me.vertices.foreach_get("co", co)
	co = co.reshape(-1, 3)
	sel = (np.abs(co[:, 1] - CFG["back_y"]) < 0.25) & (np.abs(co[:, 0]) < 0.1)
	print(f"  size: head top {co[:, 2].max():.2f}  back {co[sel, 2].max():.2f}  "
		f"beak-tail {(co[:, 1].max() - co[:, 1].min()):.2f}  width {(co[:, 0].max() - co[:, 0].min()):.2f} studs")
	mat, texnode = make_material(tex_paths[CFG["check_variant"]])
	body.data.materials.append(mat)
	arm = build_armature()
	skin(body, arm, prims)
	rig = Rig(arm)
	clips = {"Idle": clip_idle(rig), "Walk": clip_walk(rig), "Run": clip_run(rig), "Graze": clip_graze(rig),
		"Startle": clip_startle(rig), "Flee": clip_flee(rig), "Struggle": clip_struggle(rig), "Exhausted": clip_exhausted(rig)}
	clips[SQUINT] = squint_frames(rig)
	acts = {k: bake_action(arm, k, fr, loop=k not in ONE_SHOTS) for k, fr in clips.items()}
	return body, arm, texnode, tex_paths, acts


def run(cfg):
	CFG.clear()
	CFG.update(cfg)
	args = sys.argv[1:]
	t0 = time.time()
	sp = CFG["species"]
	c = CFG["clip"]
	speeds = {"Walk": c["walk_speed"], "Run": c["run_speed"], "Flee": c["flee_speed"]}
	if "--preview-only" not in args:
		body, arm, texnode, tex_paths, acts = build_scene()
		bpy.context.scene.render.fps = FPS
		paths = []
		for v, pth in tex_paths.items():
			texnode.image = bpy.data.images.load(pth, check_existing=True)
			texnode.image.name = f"{sp}_{v}"
			set_action(arm, acts["Idle"])
			p = os.path.join(OUT_ANIM, f"{sp}_{v}.glb")
			export(p, "ACTIONS")
			paths.append(p)
		texnode.image = bpy.data.images.load(tex_paths[CFG["check_variant"]], check_existing=True)
		for cl in ALL_CLIPS:
			set_action(arm, acts[cl])
			bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, int(acts[cl].frame_range[1])
			p = os.path.join(OUT_CLIPS, f"{sp}_{cl}.glb")
			export(p, "ACTIVE_ACTIONS", cl)
			paths.append(p)
		print(f"  exported {len(paths)} files ({time.time() - t0:.0f}s)")
		verify(paths, speeds)
	if "--preview" in args or "--preview-only" in args:
		which = [a.split("=", 1)[1] for a in args if a.startswith("--only=")]
		which = which[0].split(",") if which else ["lineup", "action", "motion", "scale", "head"]
		previews(which)
	print()
	print(f"Ground speed  Walk: {speeds['Walk']:.2f} studs/s   Run: {speeds['Run']:.2f} studs/s   Flee: {speeds['Flee']:.2f} studs/s")
	print(f"done in {time.time() - t0:.0f}s")


OSTRICH = dict(
	species="Ostrich",
	voxel=0.034,
	target_tris=3150,
	lid_refine=0,  # (refine_socket splits the head round the eyes)
	lids=dict(cover=0.16, tilt=12.0, low=0.3, low_tilt=-4.0,  # upper lid straight down from the top over ~58% of the eye, front corner a little lower
		layers=dict(gap=0.06, th_low=0.06, th_up=0.08)),  # thinner lids: a shallower socket round the big eye
	lid_socket=dict(depth=0.3),
	lid_shape=dict(up=dict(), low=dict()),  # bird_common's shape: long enough to stay under the socket rim
	lid_rs=(1.25, 2.2),  # the lid sphere hugs the big eyeball  # split head edges longer than this x eye radius where the lids sweep
	bounds=((-1.55, -2.35, -0.05), (1.55, 2.30, 8.1)),
	body_w=(0.35, 0.85, 0.35, 0.85),
	neck_pts=O_NECK,
	bones=ostrich_bones,
	prims=ostrich_prims,
	feathers=ostrich_feathers,
	eyes=ostrich_eyes,
	eye_r=0.072,
	scale=1.0,
	paint=paint_ostrich,
	variants=OSTRICH_VARIANTS,
	check_variant="Black",
	squint_variants=("White", "Black"),
	head_sel=lambda c: c.z > 7.2,
	back_y=-0.1,
	beak_y=1.6,
	head_z=7.56,
	height=7.8,
	size_ok=((7.4, 8.2), (3.6, 4.9), (1.8, 2.7)),
	clip=dict(
		scale=1.0,
		walk_speed=4.2,
		walk_g=dict(reach=1.2, heel=28, toe_off=22, lift=0.34, flex=70, curl=55, peak=0.42),
		walk_neck=(-4.0, 3.0, 0.0, 0.0),
		idle_neck=(0.0, 0.0, 0.0, 0.0),
		run_speed=18.0, run_frames=13, run_duty=0.30,
		run_g=dict(reach=1.35, heel=40, toe_off=34, lift=0.85, flex=105, curl=70, peak=0.38),
		run_pose=dict(pitch=-9, roll=3, yaw=3, tail=-12, neck=(-22, -6, 10, 14), spread=28, lift=12, flap=8, dz0=0.12, bob=0.16),
		flee_speed=25.0, flee_frames=12, flee_duty=0.27,
		flee_g=dict(reach=1.65, heel=46, toe_off=40, lift=1.0, flex=115, curl=80, peak=0.36),
		flee_pose=dict(pitch=-14, roll=3, yaw=4, tail=-26, neck=(-40, -14, 18, 26), spread=55, lift=22, flap=14, dz0=0.10, bob=0.20, jaw=-8),
		peck_z=0.04, hover_z=0.9, graze_pitch=28, graze_dz=0.45, graze_split=(0.30, 0.37, 0.25), peck_pitch=-72,
		startle_frames=30, kick_leg="R", startle_up=(10, 4, -6, 14),
		tired_neck=(-30, -56, -52, 72), tired_dz=0.30,
	),
	preview=dict(gap=5.2, action_frames=dict(Startle=(3, 7, 12, 15, 21), Flee=(0, 3, 6, 9), Struggle=(0, 5, 10, 17), Exhausted=(0, 9, 18, 40))),
)


if __name__ == "__main__":
	run(OSTRICH)
