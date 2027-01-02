"""Shared machinery for the Farmerville bird generators (chicken.py, duck.py, turkey.py).

Not run on its own. Each species script defines a `Bird` subclass (anatomy as
signed-distance parts, bones, paint, clip parameters) and calls `run(cls)`.

Follows assets/blender/ANIMAL_SPEC.md (bird armature):

    Root
    └─ Hips
       ├─ Spine ─ Chest
       │          ├─ Neck ─ Neck2 ─ Head ─ Jaw (lower beak)
       │          ├─ WingL_Upper ─ WingL_Lower
       │          └─ WingR_Upper ─ WingR_Lower
       ├─ LegL_Upper ─ LegL_Lower ─ LegL_Foot ─ LegL_Toe
       ├─ LegR_Upper ─ LegR_Lower ─ LegR_Foot ─ LegR_Toe
       └─ Tail1 ─ Tail2

Leg bones: Upper = femur (hidden in the body, hip -> knee), Lower =
drumstick / tibiotarsus (knee -> ankle; the ankle is the joint that bends
backwards), Foot = shank / tarsometatarsus (ankle -> ball of the foot),
Toe = the three front toes (the hind toe stays on Foot).

Pipeline (the same as cow.py / horse.py): SDF parts blended with smooth-min,
surface nets, Taubin smoothing, symmetric decimation, smart-UV unwrap with
enlarged head islands, per-texel procedural paint from the rest position and
normal, skinning from the SDF parts, clips authored as FK body curves plus

  * neck IK: each clip says where the beak tip should be (world space) and
    how the head is pitched; Neck / Neck2 / Head are solved as a planar
    2-link chain in the chest frame. This gives the head-bob (the head holds
    still in the world while the body walks under it, then thrusts forward)
    and exact pecks at the ground;
  * leg IK: Lower + Foot are a 2-bone chain from the knee to the ball of the
    foot, the ankle bulging backwards; planted feet stay put (the foot rolls
    over its toe tips when the leg runs out of reach); the Toe bone keeps a
    world orientation (flat when planted, curled in the swing).

Eyelids: each eye has an upper and a lower lid (thin closed shells in the
Body mesh, bones LidL / LidR / LidLowL / LidLowR under Head, 100% weighted)
on a sphere fitted to the head around the painted eye; the head there is
pulled onto that sphere, with a shallow socket round the eye whose rim stands
a little proud (LID_SOCKET). At rest the lids are folded away under that rim,
fully hidden (the eye looks as before), so they can wear a colour that stands
out from the face (lid_tone, or a species' lid_base) with a lighter rim band
and a dark lash line on the free edge; in Squint they slide out from under the
rim over the eye. Only the `Squint` clip
(48 frames, not looped: lids ease shut over 0..30, then hold) keys them, for
the chase stand-off close-up: upper lids down over ~60-65% of the eye and
tilted so the beak-side corner is lower (angry brow), lower lids up a bit.
No other clip keys the lid bones (exported without forced sampling, so each
action carries only the channels it keys).

Wings: each folded wing is a curved plate that follows the body with a small
gap, fused to the body only along its top (hinge) edge, so spreading a wing
reveals the body side under it instead of stretching skin.
"""

from __future__ import annotations

import math
import os
import random
import sys

import bpy
import bmesh  # noqa: E402 (needs bpy first)
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT_ANIMALS = os.path.join(ROOT, "Animals")
OUT_CLIPS = os.path.join(OUT_ANIMALS, "Clips")
OUT_TEX = os.path.join(ROOT, "textures")
OUT_PREV = os.path.join(ROOT, "previews")

FPS = 24
TEX = 512
SIDES = {"L": -1.0, "R": 1.0}  # the animal's left is -X (it faces +Y)

BONE_ORDER = [
	"Root", "Hips", "Spine", "Chest", "Neck", "Neck2", "Head", "Jaw",
	"WingL_Upper", "WingL_Lower", "WingR_Upper", "WingR_Lower",
	"LegL_Upper", "LegL_Lower", "LegL_Foot", "LegL_Toe",
	"LegR_Upper", "LegR_Lower", "LegR_Foot", "LegR_Toe",
	"Tail1", "Tail2",
	"LidL", "LidR", "LidLowL", "LidLowR",
]
REQUIRED_BONES = list(BONE_ORDER)
ONESHOT = {"Startle", "Squint"}


# ---------------------------------------------------------------------------
# Curves
# ---------------------------------------------------------------------------

def spline(x, pts, period=None):
	"""Smooth curve through (frame, value) keys (Catmull-Rom, flat at the ends).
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


def ease(s):
	return s * s * (3 - 2 * s)


def pulse(t, c, w):
	"""Smooth periodic bump centred at c with half-width w (loops at 1)."""
	d = (t - c + 0.5) % 1.0 - 0.5
	if abs(d) >= w:
		return 0.0
	return 0.5 * (1 + math.cos(math.pi * d / w))


# ---------------------------------------------------------------------------
# Signed distance primitives (numpy, P is (N, 3))
# ---------------------------------------------------------------------------

def _len(a):
	return np.sqrt(np.sum(a * a, axis=-1))


def sd_ellipsoid(P, c, r, rot=None):
	q = P - np.asarray(c, float)
	if rot is not None:
		q = q @ np.asarray(rot)  # rot is local->world (columns); rows map world->local
	r = np.asarray(r, float)
	k0 = _len(q / r)
	k1 = _len(q / (r * r))
	return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_sphere(P, c, r):
	return _len(P - np.asarray(c, float)) - r


def sd_roundbox(P, c, half, rad, rot=None):
	q = P - np.asarray(c, float)
	if rot is not None:
		q = q @ np.asarray(rot)
	q = np.abs(q) - (np.asarray(half, float) - rad)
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


def sd_capsule_path(P, pts, r):
	"""Union of round cones through pts with radii r (lists)."""
	d = None
	for i in range(len(pts) - 1):
		v = sd_roundcone(P, pts[i], pts[i + 1], r[i], r[i + 1])
		d = v if d is None else np.minimum(d, v)
	return d


def seg_t(P, a, b):
	a = np.asarray(a, float)
	ba = np.asarray(b, float) - a
	return np.clip(((P - a) @ ba) / float(ba @ ba), 0.0, 1.0)


def smin(a, b, k):
	if k <= 0:
		return np.minimum(a, b)
	h = np.maximum(k - np.abs(a - b), 0.0) / k
	return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
	return -smin(-a, -b, k)


def smoothstep(e0, e1, x):
	t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
	return t * t * (3 - 2 * t)


def rot_x(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(deg):
	a = math.radians(deg)
	c, s = math.cos(a), math.sin(a)
	return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def wing_patch(P, c, r, tilt, n=4):
	"""Outline of a folded wing: an oval plus `n` round-tipped primary feathers
	stepping down along its rear edge (they fan out when the wing spreads)."""
	c = np.asarray(c, float)
	rx, ry, rz = r
	d = sd_ellipsoid(P, c, r, rot_x(tilt))
	for i in range(n):
		f = i / max(n - 1, 1)
		fc = c + np.array([0.0, -ry * (0.72 + 0.2 * f), -rz * (0.0 + 0.5 * f)])
		R = rot_x(tilt - 4 - 16 * f)
		d = smin(d, sd_ellipsoid(P, fc, (rx, ry * (0.55 - 0.06 * f), rz * (0.26 - 0.03 * f)), R), rz * 0.1)
	return d


class Part:
	def __init__(self, name, sdf, k, bones, region, tau=0.02):
		self.name = name
		self.sdf = sdf  # P -> d
		self.k = k  # smooth-min radius with what came before (negative: hard union)
		self.bones = bones  # P -> {bone: weight array}
		self.region = region
		self.tau = tau


def const_w(**kw):
	def f(P):
		return {b: np.full(len(P), float(v)) for b, v in kw.items()}
	return f


def chain_w(pts, bones, blend=0.25, start=None, end=None):
	"""Weights along a polyline of joints pts[0..n] for bones[0..n-1].

	Each joint blends the two bones meeting there over `blend` of the shorter
	segment. `start` / `end` are optional bones that take over half the weight
	at the very first / last joint (e.g. the parent at the root)."""
	pts = [np.asarray(p, float) for p in pts]

	def f(P):
		n = len(bones)
		best = np.full(len(P), np.inf)
		seg = np.zeros(len(P), int)
		tt = np.zeros(len(P))
		for i in range(n):
			t = seg_t(P, pts[i], pts[i + 1])
			q = pts[i] + t[:, None] * (pts[i + 1] - pts[i])
			d = _len(P - q)
			m = d < best
			best[m] = d[m]
			seg[m] = i
			tt[m] = t[m]
		W = {b: np.zeros(len(P)) for b in bones}
		if start:
			W[start] = np.zeros(len(P))
		if end:
			W[end] = np.zeros(len(P))
		for i in range(n):
			m = seg == i
			t = tt[m]
			w_self = np.ones(m.sum())
			# blend into the previous bone near the start of this segment
			lo = 0.5 * np.clip(1 - t / blend, 0, 1)
			hi = 0.5 * np.clip((t - (1 - blend)) / blend, 0, 1)
			prev = bones[i - 1] if i > 0 else start
			nxt = bones[i + 1] if i < n - 1 else end
			if prev:
				W[prev][m] += lo
				w_self -= lo
			if nxt:
				W[nxt][m] += hi
				w_self -= hi
			W[bones[i]][m] += w_self
		return W
	return f


def mix_w(fa, fb, t_fn):
	"""Blend two weight functions: (1 - t) * fa + t * fb."""
	def f(P):
		t = t_fn(P)
		A = fa(P)
		B = fb(P)
		W = {}
		for k, v in A.items():
			W[k] = W.get(k, 0) + v * (1 - t)
		for k, v in B.items():
			W[k] = W.get(k, 0) + v * t
		return W
	return f


# ---------------------------------------------------------------------------
# Surface nets
# ---------------------------------------------------------------------------

def full_sdf(parts, P):
	d = None
	for p in parts:
		v = p.sdf(P)
		if d is None:
			d = v
		elif p.k < 0:
			d = np.minimum(d, v)
		else:
			d = smin(d, v, p.k)
	return np.maximum(d, -P[:, 2])  # flat soles on the ground


def surface_nets(parts, lo, hi, h):
	n0 = [int(round((hi[i] - lo[i]) / h)) + 1 for i in range(3)]
	xs = lo[0] + h * np.arange(n0[0])
	ys = lo[1] + h * np.arange(n0[1])
	zs = lo[2] + h * np.arange(n0[2])
	nx, ny, nz = len(xs), len(ys), len(zs)
	G = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), axis=-1).reshape(-1, 3)
	F = np.empty(len(G))
	step = 300000
	for i in range(0, len(G), step):
		F[i:i + step] = full_sdf(parts, G[i:i + step])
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
		v = verts[q]
		nrm = np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 1])
		want = np.where(flip, 1.0, -1.0)
		bad = np.sign(nrm[:, ax]) != want
		q[bad] = q[bad][:, ::-1]
		quads.append(q)
	return verts, np.concatenate(quads)


def laplacian_smooth(verts, faces, iters=4, lam=0.5, mu=-0.53):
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
# Painting helpers
# ---------------------------------------------------------------------------

def rgb(*c):
	return np.array(c, float) / 255.0


def mix(a, b, t):
	t = np.asarray(t, float)
	if t.ndim:
		t = t[..., None]
	return a * (1 - t) + b * t


def soft_ell(P, c, r, edge=0.25):
	q = _len((P - np.asarray(c, float)) / np.asarray(r, float))
	return smoothstep(1 + edge, 1 - edge, q)


def scallops(u, v, su, sv, soft=0.25):
	"""Soft overlapping feather scallops on a (u, v) surface parametrisation.
	Returns (edge, body): edge is ~1 along each feather's rounded rim."""
	row = np.floor(v / sv)
	off = 0.5 * (row % 2)
	fu = (u / su + off) % 1.0 - 0.5
	fv = (v / sv) % 1.0
	# Rounded tips pointing down (v decreasing): distance from the tip arc.
	r = np.sqrt((fu * 1.0) ** 2 + ((1 - fv) * 0.9) ** 2)
	edge = smoothstep(0.42 - soft * 0.3, 0.5, r) * smoothstep(0.62, 0.52, r)
	body = smoothstep(0.55, 0.1, r)
	return edge, body


# ---------------------------------------------------------------------------
# Bird base class
# ---------------------------------------------------------------------------

class Bird:
	SPECIES = "Bird"
	VARIANTS = []
	VOXEL = 0.015
	SYMMETRIC = True  # off for a body with thin pieces lying across x = 0: collapsing in pairs tears them
	TARGET_TRIS = 2200
	LO = (-0.6, -1.0, -0.03)
	HI = (0.6, 1.0, 2.0)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.42, lift=0.12, curl=55)
	RUN = dict(duty=0.40, exc=0.62, lift=0.2, curl=70)
	FLEE = dict(duty=0.34, exc=0.72, lift=0.24, curl=80)
	SIZE = ((0.5, 1.2), (1.0, 1.6), (1.6, 2.0))  # x, y, z ranges of the rest bounding box
	TRIS = (1200, 3200)
	FACE_UV = 1.8
	EYE_R = 0.04  # radius of the painted eye (with its coloured ring): the lids cover this
	LIDS = None  # species may override the squint shape (dict like LID_CFG)
	# Animation character (subclasses override).
	A = dict(
		bob=0.7,  # head-bob stabilisation in Walk (0 = none, 1 = head perfectly still while held)
		bob_hold=0.6,  # fraction of each step the head holds still
		waddle=3.0,  # body roll in Walk (degrees)
		waddle_yaw=2.0,
		sway=0.0,  # sideways hip shift in Walk (studs)
		pendulum=0.75,  # shank follows the hip->foot swing by this fraction
		hop=0.6,  # Startle jump height (studs)
		scratch=True,  # Graze scratches the ground with a foot
		peck_y=0.45,  # Graze peck spot (y, studs)
		peck_pitch=-62.0,  # head pitch at the ground
		peck_z=0.005,  # beak-tip height at the bottom of a peck
		graze_pitch=-34.0,  # body pitch while pecking
		graze_drop=0.10,  # body drop while pecking
		dabble=False,
		neck_walk=(0.04, 0.0),  # head target offset in Walk (dy, dz)
		run_head=(0.10, -0.10, -12.0),  # Run head offset (dy, dz, pitch)
		flee_head=(0.22, -0.28, -18.0),
		flee_pitch=-16.0,
		run_pitch=-9.0,
		tail_up=1.0,
	)

	# -- to be provided by the species --
	def bone_table(self):
		raise NotImplementedError

	def build_parts(self):
		raise NotImplementedError

	def paint(self, parts, P, N, variant, fp):
		raise NotImplementedError

	def eye_probes(self):
		"""{side: (origin, direction)} rays from inside the head outwards."""
		raise NotImplementedError

	BEAK_TIP = (0, 0.6, 1.5)

	def lid_base(self, variant):
		"""A fixed lid colour (rgb 0..1) for this variant, or None to derive it from the face (lid_tone)."""
		return None

	def is_face(self, c):
		return False

	# -- derived geometry --
	def setup(self):
		self.CLIPS = dict(self.CLIPS)
		self.CLIPS[SQUINT] = SQUINT_N
		self.LIDS = dict(LID_CFG, **(self.LIDS or {}))
		self.B = self.bone_table()
		B = self.B
		self.LEGS = {}
		for s, sx in SIDES.items():
			ball = Vector(B[f"Leg{s}_Foot"][1])
			tip = Vector(B[f"Leg{s}_Toe"][1])
			self.LEGS[s] = dict(
				sx=sx, up=f"Leg{s}_Upper", lo=f"Leg{s}_Lower", ft=f"Leg{s}_Foot", toe=f"Leg{s}_Toe",
				ball=ball, tip=Vector((tip.x, tip.y, ball.z * 0.6)), g=ball.y,
			)
		self.TIP0 = Vector(self.BEAK_TIP)


# ---------------------------------------------------------------------------
# Eyelids (shared with ostrich.py / emu.py)
# ---------------------------------------------------------------------------
#
# Each eye gets an upper and a lower lid: thin closed shells on a sphere that
# is fitted to the head surface around the painted eye (centre E inside the
# head, radius Rs through the eye centre). Parametrised in the eye frame
# (n = outward normal at the eye, u = up along the head, t = n x u):
#
#     dir(psi, th) = sin(psi) t + cos(psi) (cos(th) n + sin(th) u)
#
# so rotating a lid bone (head at E) about t moves a lid along the sphere:
# th -> th - alpha. In the rest pose the upper lid is folded up above the eye
# and the lower lid tucked below it, both under the socket's rim (hidden); Squint swings
# them over the eye and tilts the upper lid about n so the front (beak-side)
# corner is lower: an angry brow.

LID_BONES = ["LidL", "LidR", "LidLowL", "LidLowR"]
SQUINT = "Squint"
SQUINT_N = 48  # frames (2 s), not looped
SQUINT_CLOSE = 30  # lids close over frames 0..30, then hold


def _unit(v):
	v = np.asarray(v, float)
	return v / np.linalg.norm(v)


def lid_frame(n):
	n = _unit(n)
	u = np.array([0.0, 0.0, 1.0]) - n[2] * n
	u = _unit(u)
	t = np.cross(n, u)
	return n, u, t


def lid_dirs(fr, psi, th):
	n, u, t = fr
	psi = np.asarray(psi, float)[..., None]
	th = np.asarray(th, float)[..., None]
	return np.sin(psi) * t + np.cos(psi) * (np.cos(th) * n + np.sin(th) * u)


def lid_edge(which, beta, psi):
	"""Free-edge elevation of a lid at rest (upper: just above the eye, lower: just below)."""
	sh = LID_SHAPE[which]
	q = psi / (sh["w"] * beta)
	if which == "up":
		# A nearly level free edge (a squint, not a sleepy arch): it comes straight down over the eye.
		return beta * (sh["e0"] - sh["arch"] * q * q)
	return -beta * (sh["e0"] - sh["arch"] * q * q)


LID_SHAPE = {
	# psi half-width (x beta), span from the free edge (x beta), grid (psi, th) segments
	# arch: how far the free edge's corners drop (x beta); wide enough that the side rims stay off the eye
	# e0: the free edge's rest elevation (x beta), up under the socket's rim (LID_SOCKET) so the lid is hidden at rest
	"up": dict(w=1.5, span=1.6, grid=(8, 2), sgn=1.0, round=0.6, round_p=2.5, arch=0.3, e0=1.62),
	"low": dict(w=1.3, span=0.9, grid=(4, 1), sgn=-1.0, round=0.6, arch=0.5, e0=1.55),
}

# The eye sits in a shallow socket: the head around it is raised by depth (x eye radius) between
# a0 and a1 (x beta) from the eye centre. The lids live under that rim at rest (fully hidden) and
# slide out from under it over the eye in Squint, so they can wear a colour that stands out.
LID_SOCKET = dict(a0=0.95, a1=1.32, depth=0.4)
LID_UV = 2.0  # texel density of the lids relative to the face


def rodrigues(axis, ang):
	axis = _unit(axis)
	K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
	return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)


def lid_rot(info, which, s, cfg):
	"""World rotation (3x3, about E) of a lid at squint amount s in 0..1."""
	n, u, t = info["fr"]
	beta = info["beta"]
	if which == "up":
		alpha = (LID_SHAPE["up"]["e0"] + cfg["cover"]) * beta  # free edge from under the rim down to -cover*beta
		front = 1.0 if t[1] > 0 else -1.0
		return rodrigues(n, math.radians(cfg["tilt"]) * s * front) @ rodrigues(t, -alpha * s)
	alpha = (LID_SHAPE["low"]["e0"] - 1.03 + cfg["low"]) * beta  # free edge from under the rim up to -(1.03 - low)*beta
	front = 1.0 if t[1] > 0 else -1.0
	return rodrigues(n, math.radians(cfg.get("low_tilt", 0.0)) * s * front) @ rodrigues(t, alpha * s)


LID_CFG = dict(cover=0.16, tilt=14.0, low=0.3, low_tilt=-4.0)


def lid_grid(which, beta, res=None):
	sh = LID_SHAPE[which]
	ni, nj = res or sh["grid"]
	psi = np.linspace(-sh["w"] * beta, sh["w"] * beta, ni + 1)
	jj = np.linspace(0, 1, nj + 1)
	PS, JJ = np.meshgrid(psi, jj, indexing="ij")
	Q = PS / (sh["w"] * beta)
	TH = lid_edge(which, beta, PS) + sh["sgn"] * sh["span"] * beta * JJ * (1 - sh["round"] * np.abs(Q) ** sh.get("round_p", 4))
	return PS, TH, JJ


def _ray_radius(bvh, E, dirs, far):
	r = np.full(len(dirs), np.nan)
	for i, d in enumerate(dirs):
		o = Vector((E + d * far).tolist())
		hit = bvh.ray_cast(o, Vector((-d).tolist()), far * 1.5)
		if hit[0] is not None:
			r[i] = far - hit[3]
	return r


def fit_lids(verts, polys, eyes, cfg=LID_CFG, rs_range=(1.6, 7.0)):
	"""eyes: {side: (c, n, re)} -> {side: info}. Fits the lid sphere to the
	head mesh around the eye (over every place the lids pass in Squint)."""
	from mathutils.bvhtree import BVHTree
	bvh = BVHTree.FromPolygons([tuple(v) for v in verts], [tuple(p) for p in polys])
	out = {}
	for s, (c, n, re) in eyes.items():
		c = np.asarray(c, float)
		fr = lid_frame(n)
		best = None
		for Rs in np.linspace(rs_range[0] * re, rs_range[1] * re, 28):
			beta = 2 * math.asin(min(0.99, re / (2 * Rs)))
			info = dict(fr=fr, beta=beta)
			E = c - fr[0] * Rs
			D = []
			for which in ("up", "low"):
				PS, TH, _ = lid_grid(which, beta, (8, 4))
				base = lid_dirs(fr, PS, TH).reshape(-1, 3)
				for sq in (0.0, 0.35, 0.7, 1.0):
					D.append(base @ lid_rot(info, which, sq, cfg).T)
			D = np.concatenate(D)
			r = _ray_radius(bvh, E, D, 4 * Rs)
			if np.isnan(r).any():
				continue
			dev = r - Rs
			cost = dev.max() - dev.min()
			if best is None or cost < best[0]:
				best = (cost, Rs, beta, E, dev, D)
		cost, Rs, beta, E, dev, D = best
		ang = np.arccos(np.clip(D @ fr[0], -1, 1))
		out[s] = dict(c=c, fr=fr, re=re, Rs=Rs, beta=beta, E=E, dev_max=float(dev.max()), dev_min=float(dev.min()),
			reach=float(ang.max()), **lid_layers(re, **cfg.get("layers", {})))
	return out


def lid_layers(re, gap=0.08, th_low=0.08, th_up=0.1):
	"""Radial layout above the (conformed) head sphere: the lower lid sits
	under the upper lid where they meet at the eye corners."""
	r_low = gap * re
	r_up = r_low + (th_low + 0.025) * re
	return dict(r={"low": r_low, "up": r_up}, th={"low": th_low * re, "up": th_up * re})


def refine_eye_region(me, lids, max_edge, passes=2, extra=0.5):
	"""Split long edges of the head around the eyes (where the lids sweep) so
	the head can be conformed to the lid sphere on a coarse mesh."""
	for _ in range(passes):
		bm = bmesh.new()
		bm.from_mesh(me)
		co = np.array([v.co[:] for v in bm.verts])
		inside = np.zeros(len(co), bool)
		for info in lids.values():
			d = co - info["E"]
			r = _len(d)
			ang = np.arccos(np.clip((d / np.maximum(r, 1e-9)[:, None]) @ info["fr"][0], -1, 1))
			inside |= (ang < info["reach"] + extra * info["beta"]) & (np.abs(r - info["Rs"]) < 1.2 * info["re"])
		bm.verts.ensure_lookup_table()
		edges = [e for e in bm.edges if (inside[e.verts[0].index] or inside[e.verts[1].index]) and e.calc_length() > max_edge]
		if not edges:
			bm.free()
			break
		res = bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
		faces = [f for f in bm.faces if len(f.verts) > 3]
		bmesh.ops.triangulate(bm, faces=faces)
		bm.to_mesh(me)
		bm.free()
		me.update()


def refine_socket(me, lids, max_edge, passes=4, socket=None, outer=2.0):
	"""Split the head's edges round each eye: shorter than max_edge round the socket's rim (where
	the lids slide out from under the skin, so the rim and the lid crease are smooth), shorter than
	outer x max_edge over the rest of the lids' reach (so the resting lids stay under the skin)."""
	sk = dict(LID_SOCKET, **(socket or {}))
	for _ in range(passes):
		bm = bmesh.new()
		bm.from_mesh(me)
		bm.verts.ensure_lookup_table()
		co = np.array([v.co[:] for v in bm.verts])

		def zone(P):
			z = np.zeros(len(P))
			for info in lids.values():
				d = P - info["E"]
				r = _len(d)
				ang = np.arccos(np.clip((d / np.maximum(r, 1e-9)[:, None]) @ info["fr"][0], -1, 1)) / info["beta"]
				near = np.abs(r - info["Rs"]) < 1.0 * info["re"]
				z = np.maximum(z, near * (ang < info["reach"] / info["beta"] + 0.3) * 1.0)
				z = np.maximum(z, near * (ang > sk["a0"] - 0.35) * (ang < sk["a1"] + 0.45) * 2.0)
			return z
		ev = np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges])
		mid = 0.5 * (co[ev[:, 0]] + co[ev[:, 1]])
		z = np.maximum(np.maximum(zone(co[ev[:, 0]]), zone(co[ev[:, 1]])), zone(mid))
		ln = _len(co[ev[:, 0]] - co[ev[:, 1]])
		lim = np.where(z >= 2, max_edge, outer * max_edge)
		edges = [e for e, zz, l, m in zip(bm.edges, z, ln, lim) if zz > 0 and l > m]
		if not edges:
			bm.free()
			break
		bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
		faces = [f for f in bm.faces if len(f.verts) > 3]
		bmesh.ops.triangulate(bm, faces=faces)
		bm.to_mesh(me)
		bm.free()
		me.update()


def snap_socket(me, lids, socket=None, rings=4):
	"""Move the head's vertices on each socket's wall (angle only) onto a few rings round the eye,
	so its rim, and the crease where the lids slide out, is a clean smooth curve and not a zigzag
	of triangles. A vertex whose move would fold a triangle stays where it was."""
	sk = dict(LID_SOCKET, **(socket or {}))
	co = np.array([v.co[:] for v in me.vertices])
	tris = np.array([t.vertices[:] for t in me.loop_triangles]) if me.loop_triangles else None
	if tris is None or not len(tris):
		me.calc_loop_triangles()
		tris = np.array([t.vertices[:] for t in me.loop_triangles])
	for info in lids.values():
		n, u, t = info["fr"]
		b = info["beta"]
		d = co - info["E"]
		r = _len(d)
		dn = d / np.maximum(r, 1e-9)[:, None]
		ang = np.arccos(np.clip(dn @ n, -1, 1))
		phi = np.arctan2(dn @ t, dn @ u)
		levels = np.linspace(sk["a0"], sk["a1"], rings) * b
		cand = (ang > (sk["a0"] - 0.12) * b) & (ang < (sk["a1"] + 0.15) * b) & (np.abs(r - info["Rs"]) < 0.8 * info["re"])
		new_ang = np.where(cand, levels[np.argmin(np.abs(ang[:, None] - levels[None]), 1)], ang)

		def orient(a):
			x, y = a * np.cos(phi), a * np.sin(phi)
			A, B, C = tris[:, 0], tris[:, 1], tris[:, 2]
			return (x[B] - x[A]) * (y[C] - y[A]) - (y[B] - y[A]) * (x[C] - x[A])
		near = (ang[tris] < (sk["a1"] + 0.6) * b).all(1) & (np.abs(r[tris] - info["Rs"]) < 1.0 * info["re"]).all(1)
		o0 = orient(ang)
		for _ in range(20):
			o1 = orient(new_ang)
			bad = near & ((np.sign(o1) != np.sign(o0)) | (np.abs(o1) < 0.15 * np.abs(o0)))
			if not bad.any():
				break
			vs = np.unique(tris[bad])
			moved = vs[new_ang[vs] != ang[vs]]
			if not len(moved):
				break
			new_ang[moved] = ang[moved]
		perp = dn - (dn @ n)[:, None] * n
		perp /= np.maximum(_len(perp), 1e-9)[:, None]
		nd = np.cos(new_ang)[:, None] * n + np.sin(new_ang)[:, None] * perp
		co = np.where(cand[:, None], info["E"] + nd * r[:, None], co)
	me.vertices.foreach_set("co", co.ravel())
	me.update()


def tidy_eye_region(me, lids, extra=1.0):
	"""Rotate edges round the eyes for well-shaped triangles: projecting the head onto the lid
	sphere can flatten a thin triangle into a sliver, which shades as a dark speck."""
	bm = bmesh.new()
	bm.from_mesh(me)
	faces = []
	for f in bm.faces:
		c = np.array(f.calc_center_median()[:])
		for info in lids.values():
			d = c - info["E"]
			r = float(np.linalg.norm(d))
			ang = math.acos(max(-1.0, min(1.0, float(d @ info["fr"][0]) / max(r, 1e-9))))
			if ang < info["reach"] + extra * info["beta"] and abs(r - info["Rs"]) < 1.2 * info["re"]:
				faces.append(f)
				break
	edges = list({e for f in faces for e in f.edges})
	re = min(info["re"] for info in lids.values())
	bmesh.ops.dissolve_degenerate(bm, dist=0.03 * re, edges=edges)
	ng = [f for f in bm.faces if len(f.verts) > 3]
	if ng:
		bmesh.ops.triangulate(bm, faces=ng)
	faces = [f for f in faces if f.is_valid]
	edges = list({e for f in faces for e in f.edges})
	bmesh.ops.beautify_fill(bm, faces=faces, edges=edges)
	bm.to_mesh(me)
	bm.free()
	me.update()


def conform_head(verts, lids, out_reach=0.7, in_reach=0.5, plateau=0.3, falloff=1.0, eye_keep=0.85, socket=None):
	"""Pull the head surface around each eye onto the lid sphere (a soft
	eyeball dome), so the lids can lie flush and sweep over it without ever
	going inside. Returns the new vertex array and the largest move."""
	V = verts.copy()
	moved = 0.0
	for info in lids.values():
		d = V - info["E"]
		r = _len(d)
		dn = d / np.maximum(r, 1e-9)[:, None]
		ang = np.arccos(np.clip(dn @ info["fr"][0], -1, 1))
		w = smoothstep(info["reach"] + falloff * info["beta"], info["reach"] + plateau * info["beta"], ang)
		dr = r - info["Rs"]
		w = w * smoothstep((in_reach + 0.3) * info["re"], in_reach * info["re"], dr) * smoothstep(-(out_reach + 0.3) * info["re"], -out_reach * info["re"], dr)
		# Leave the painted eye itself alone (its shape and paint stay exactly as before); round it
		# the head rises smoothly into the socket's rim, which the resting lids hide under.
		sk = dict(LID_SOCKET, **(socket or {}))
		a0, a1 = sk["a0"] * info["beta"], sk["a1"] * info["beta"]
		# (snap_socket has put the wall's vertices on rings: a0 keeps its radius, the rest rise.)
		ring0 = np.abs(ang - a0) < 1e-6
		inwall = (ang > a0 + 1e-6) & (ang < a1 + 0.2 * info["beta"]) & (np.abs(r - info["Rs"]) < 0.8 * info["re"])
		w = np.where(inwall, 1.0, w * smoothstep(a0, a0 + 0.15 * info["beta"], ang))
		w = np.where(ring0, 0.0, w)
		target = info["Rs"] + sk["depth"] * info["re"] * smoothstep(a0, a1, ang)
		newp = info["E"] + dn * (r + w * (target - r))[:, None]
		moved = max(moved, float(np.abs(_len(newp - V)).max()))
		V = newp
	return V, moved


def lid_geometry(lids):
	"""Closed thin shells for the four lids. Returns (verts, faces, vert_bone, face_tag,
	face_kind) with face_tag 1..4 for LidL, LidR, LidLowL, LidLowR and face_kind
	0 outside, 1 inside (against the eye), 2 rim along the free edge, 3 other rim."""
	V, F, VB, FT, FK = [], [], [], [], []
	for which, pref in (("up", "Lid"), ("low", "LidLow")):
		for s in SIDES:
			info = lids[s]
			bone = pref + s
			tag = LID_BONES.index(bone) + 1
			PS, TH, JJ = lid_grid(which, info["beta"])
			ni, nj = PS.shape[0] - 1, PS.shape[1] - 1
			D = lid_dirs(info["fr"], PS, TH)
			# The lid sinks towards its far (attached) side, so only the free edge stands proud of the head.
			Ri = info["Rs"] + info["r"][which] * (1.0 - 0.7 * JJ ** 2)
			Q = PS / PS.max()
			Ro = Ri + info["th"][which] * (1.0 - 0.85 * JJ) * (1.0 - 0.95 * Q ** 4)
			o0 = len(V)
			inner = info["E"] + D * Ri[..., None]
			outer = info["E"] + D * Ro[..., None]
			grid_o = {}
			grid_i = {}
			for i in range(ni + 1):
				for j in range(nj + 1):
					grid_o[i, j] = len(V)
					V.append(outer[i, j])
			for i in range(ni + 1):
				for j in range(nj + 1):
					grid_i[i, j] = len(V)
					V.append(inner[i, j])
			VB.extend([bone] * (len(V) - o0))
			for i in range(ni):
				for j in range(nj):
					F.append((grid_o[i, j], grid_o[i + 1, j], grid_o[i + 1, j + 1], grid_o[i, j + 1]))
					F.append((grid_i[i, j + 1], grid_i[i + 1, j + 1], grid_i[i + 1, j], grid_i[i, j]))
					FK.extend([0, 1])
			ring = [(i, 0) for i in range(ni)] + [(ni, j) for j in range(nj)] + [(i, nj) for i in range(ni, 0, -1)] + [(0, j) for j in range(nj, 0, -1)]
			for k in range(len(ring)):
				a, b = ring[k], ring[(k + 1) % len(ring)]
				F.append((grid_o[b], grid_o[a], grid_i[a], grid_i[b]))
				FK.append(2 if a[1] == 0 and b[1] == 0 else 3)
			FT.extend([tag] * (len(F) - len(FT)))
	return np.array(V), F, VB, FT, FK


def lid_params(info, which, P):
	"""(psi, th, edge distance >= 0 away from the free edge, radial offset) of rest points on a lid."""
	n, u, t = info["fr"]
	d = P - info["E"]
	r = _len(d)
	d = d / np.maximum(r, 1e-9)[:, None]
	psi = np.arcsin(np.clip(d @ t, -1, 1))
	th = np.arctan2(d @ u, d @ n)
	e = (th - lid_edge(which, info["beta"], psi)) * LID_SHAPE[which]["sgn"]
	return psi, th, e, r - (info["Rs"] + info["r"][which])


def lid_tone(c, base=None):
	"""The lid's own colour, from the head colour round the eye: it only shows while squinting, so
	it is set apart from the face: dark coats get a clearly lighter lid, light ones a darker one."""
	if base is not None:
		return np.broadcast_to(np.asarray(base, float), c.shape).copy()
	Y = c @ np.array([0.3, 0.59, 0.11])
	light = mix(c, np.array([0.86, 0.8, 0.74]), 0.58)  # dark and mid coats: a warm, clearly lighter lid
	dark = mix(c * 0.52, np.array([0.34, 0.29, 0.27]), 0.3)  # white / pale coats: a clearly darker, duller lid
	return mix(light, dark, smoothstep(0.6, 0.72, Y))


def paint_lid_texels(P, lid_tag, lid_kind, lids, sample_fn, dark=None, push_to=1.7, lash_w=0.16, fold_hi=0.28, base=None):
	"""Lid texel colours. The lids are hidden under the socket's rim at rest, so they can stand
	out: a lid tone set apart from the face (lid_tone, or base), a lighter rim band just above a
	dark lash line along the free edge (reads against the dark eye and on dark coats) and a
	darker inside. sample_fn(Ps, Ns) paints head points (sampled round the eye)."""
	col = np.zeros((len(P), 3))
	lashc = np.array([0.055, 0.045, 0.045]) if dark is None else np.asarray(dark, float)
	for tag, bone in enumerate(LID_BONES, 1):
		m = lid_tag == tag
		if not m.any():
			continue
		which = "low" if "Low" in bone else "up"
		info = lids[bone[-1]]
		Q = P[m]
		kind = lid_kind[m]
		psi, th, e, rad = lid_params(info, which, Q)
		# Sample the head just outside the socket (above the eye for the upper lid, below for the lower).
		n, u, t = info["fr"]
		a = (push_to + 0.15 * np.clip(e / info["beta"], 0, 2)) * info["beta"]
		ds = np.cos(a)[:, None] * n + np.sin(a)[:, None] * (LID_SHAPE[which]["sgn"] * u)
		ds = ds + 0.6 * np.sin(psi)[:, None] * t
		ds /= _len(ds)[:, None]
		c = lid_tone(sample_fn(info["E"] + ds * info["Rs"], ds), base)
		Y = c @ np.array([0.3, 0.59, 0.11])
		# A soft shade towards the far side (it dives under the rim there).
		c = c * (1.0 - 0.18 * smoothstep(0.3 * info["beta"], 1.1 * info["beta"], e))[:, None]
		# Rim band: a lighter strip just above the lash line, so the free edge reads against the eye.
		band = smoothstep(0.05 * info["beta"], 0.12 * info["beta"], e) * smoothstep(0.34 * info["beta"], 0.2 * info["beta"], e) * (kind == 0)
		c = mix(c, np.minimum(c * 1.25 + 0.16, 1.0), (0.55 + 0.35 * (Y < 0.3)) * band * (fold_hi > 0))
		lash = smoothstep(lash_w * info["beta"] * 0.6, 0.02 * info["beta"], e) * (kind != 3)
		lash = np.where(kind == 2, 1.0, lash)
		if which == "low":
			lash = 0.7 * lash
		c = mix(c, lashc, 0.95 * lash)
		c = np.where((kind == 1)[:, None], c * 0.45, c)
		col[m] = c
	return col


# ---------------------------------------------------------------------------
# Blender mesh
# ---------------------------------------------------------------------------

def clear_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)


def make_manifold(me, iters=12):
	"""Remove faces around non-manifold edges / vertices and refill the holes,
	until the mesh is a closed 2-manifold. Returns the remaining bad count."""
	bad = 0
	stuck = 0
	for _ in range(iters):
		bm = bmesh.new()
		bm.from_mesh(me)
		bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
		bad_e = [e for e in bm.edges if len(e.link_faces) > 2]
		bad_v = [v for v in bm.verts if v.link_faces and not v.is_manifold]
		holes = [e for e in bm.edges if len(e.link_faces) < 2]
		bad = len(bad_e) + len(bad_v) + len(holes)
		if os.environ.get("BIRD_DEBUG"):
			print("  manifold pass:", len(bad_e), len(bad_v), len(holes))
		if bad == 0:
			bm.free()
			break
		kill = set()
		for e in bad_e:
			kill.update(e.link_faces)
		for v in bad_v:
			kill.update(v.link_faces)
		if not kill and stuck > 0:
			# A hole the filler refused: open it up a ring of faces and refill.
			for e in holes:
				for v in e.verts:
					kill.update(v.link_faces)
		stuck = stuck + 1 if not bad_e and not bad_v else 0
		if kill:
			bmesh.ops.delete(bm, geom=list(kill), context="FACES_ONLY")
		loose = [v for v in bm.verts if not v.link_faces]
		if loose:
			bmesh.ops.delete(bm, geom=loose, context="VERTS")
		loose_e = [e for e in bm.edges if not e.link_faces]
		if loose_e:
			bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
		bnd = [e for e in bm.edges if len(e.link_faces) < 2]
		if bnd:
			res = bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
			if res["faces"]:
				bmesh.ops.triangulate(bm, faces=res["faces"])
		bm.to_mesh(me)
		bm.free()
		me.update()
	return bad


def build_mesh(bird, parts):
	h = bird.VOXEL
	lo = list(bird.LO)
	hi = list(bird.HI)
	# Symmetric, voxel-aligned grid in x.
	nxh = math.ceil(max(-lo[0], hi[0]) / h)
	lo[0], hi[0] = -nxh * h, nxh * h
	verts, quads = surface_nets(parts, lo, hi, h)
	verts = laplacian_smooth(verts, quads)
	verts[:, 2] = np.maximum(verts[:, 2], 0.0)
	me = bpy.data.meshes.new("Body")
	me.from_pydata(verts.tolist(), [], quads.tolist())
	me.validate()
	me.update()
	make_manifold(me)
	ob = bpy.data.objects.new("Body", me)
	bpy.context.scene.collection.objects.link(ob)
	raw = len(me.polygons) * 2
	mod = ob.modifiers.new("Decimate", "DECIMATE")
	mod.ratio = bird.TARGET_TRIS / raw
	mod.use_symmetry = bird.SYMMETRIC
	mod.symmetry_axis = "X"
	mod.use_collapse_triangulate = True
	dg = bpy.context.evaluated_depsgraph_get()
	me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
	ob.modifiers.clear()
	ob.data = me2
	bpy.data.meshes.remove(me)
	me2.name = "Body"
	me2.validate()
	bad = make_manifold(me2)
	for v in me2.vertices:
		if v.co.z < 0:
			v.co.z = 0.0
	me2.shade_smooth()
	bm = bmesh.new()
	bm.from_mesh(me2)
	nm = sum(1 for e in bm.edges if not e.is_manifold) + sum(1 for v in bm.verts if not v.is_manifold)
	bm.free()
	print(f"{bird.SPECIES} mesh: closed 2-manifold check: {nm} bad edges/verts left")
	return ob


def split_overlaps(me, res=2048, layers=5):
	"""smart_project folds some islands over themselves (thin curved blades, a wing and the flank under it), so two places
	of the bird share texels and one shows the other's paint. This lifts the faces that lie on others off, as islands of
	their own. For birds with SPLIT_UV = True: the older ones keep the layout they were painted with."""
	uvl = me.uv_layers.active.data
	uv = np.array([l.uv[:] for l in uvl])
	loops = [list(p.loop_indices) for p in me.polygons]
	edges = {}
	for f, li in enumerate(loops):
		for a, b in zip(li, li[1:] + li[:1]):
			va, vb = me.loops[a].vertex_index, me.loops[b].vertex_index
			edges.setdefault((min(va, vb), max(va, vb)), []).append((f, (a, b) if va < vb else (b, a)))
	near = [[] for _ in loops]  # faces that share an edge in the texture too
	for e in edges.values():
		if len(e) == 2:
			(f, (a, b)), (g, (c, d)) = e
			if np.abs(uv[a] - uv[c]).max() < 1e-5 and np.abs(uv[b] - uv[d]).max() < 1e-5:
				near[f].append(g)
				near[g].append(f)

	def texels(f):
		p = uv[loops[f]] * res
		for j in range(1, len(p) - 1):
			a, b, c = p[0], p[j], p[j + 1]
			lo = np.maximum(np.floor(np.min((a, b, c), 0)).astype(int), 0)
			hi = np.minimum(np.ceil(np.max((a, b, c), 0)).astype(int), res - 1)
			d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
			if abs(d) < 1e-9:
				continue
			X, Y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
			qx, qy = X + 0.5 - a[0], Y + 0.5 - a[1]
			u = (qx * (c[1] - a[1]) - (c[0] - a[0]) * qy) / d
			v = ((b[0] - a[0]) * qy - qx * (b[1] - a[1])) / d
			m = (u > 1e-4) & (v > 1e-4) & (u + v < 1 - 1e-4)
			yield Y[m], X[m]

	todo, layer = range(len(loops)), np.zeros(len(loops), int)
	for k in range(layers):
		left, own, lifted = set(todo), np.zeros((res, res), bool), []
		while left:
			grow = [min(left)]
			left.discard(grow[0])
			for f in grow:
				put = list(texels(f))
				if any(own[at].any() for at in put):
					lifted.append(f)  # for the next layer; the island does not grow through it
					continue
				for at in put:
					own[at] = True
				layer[f] = k
				for g in near[f]:
					if g in left:
						left.discard(g)
						grow.append(g)
		todo = lifted
		if not todo:
			break
	layer[list(todo)] = layers
	for f in np.nonzero(layer)[0]:
		for li in loops[f]:
			uvl[li].uv = (uv[li][0] + 1.5 * layer[f], uv[li][1])


def unwrap(bird, ob):
	bpy.context.view_layer.objects.active = ob
	ob.select_set(True)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	me = ob.data
	if getattr(bird, "SPLIT_UV", False):
		split_overlaps(me)
	uv = me.uv_layers.active.data
	lid_tag = getattr(bird, "lid_face_tag", None)
	if lid_tag is not None and len(lid_tag) != len(me.polygons):
		lid_tag = None  # (a kit with its own lids, e.g. zone4_common)
	for poly in me.polygons:
		k = bird.FACE_UV if bird.is_face(poly.center) else 1.0
		if lid_tag is not None and lid_tag[poly.index] > 0:
			k = bird.FACE_UV * LID_UV  # the lids get extra texels: a crisp, smooth lash line in the close-up
		if k != 1.0:
			for li in poly.loop_indices:
				uv[li].uv = uv[li].uv * k
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.select_all(action="SELECT")
	bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006)
	bpy.ops.object.mode_set(mode="OBJECT")


def rasterize(ob, res):
	me = ob.data
	me.calc_loop_triangles()
	uvd = me.uv_layers.active.data
	co = np.array([v.co[:] for v in me.vertices])
	vn = np.array([v.normal[:] for v in me.vertices])
	P = np.zeros((res, res, 3))
	N = np.zeros((res, res, 3))
	M = np.zeros((res, res), bool)
	FI = -np.ones((res, res), np.int64)  # polygon index per texel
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
		ok = (l0 > -0.02) & (l1 > -0.02) & (l2 > -0.02)
		if not ok.any():
			continue
		L = np.stack([l0, l1, l2], 1)[ok]
		pi = px[ok].astype(int)
		P[pi[:, 1], pi[:, 0]] = L @ co[vi]
		N[pi[:, 1], pi[:, 0]] = L @ vn[vi]
		M[pi[:, 1], pi[:, 0]] = True
		FI[pi[:, 1], pi[:, 0]] = tri.polygon_index
	N /= np.maximum(_len(N), 1e-9)[..., None]
	rasterize.face_index = FI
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


def feature_points(bird, parts):
	pts = {}
	for s, (o, d) in bird.eye_probes().items():
		o = np.asarray(o, float)
		d = np.asarray(d, float)
		d = d / np.linalg.norm(d)
		ts = np.linspace(0, 0.6, 1201)
		P = o + ts[:, None] * d
		f = full_sdf(parts, P)
		i = int(np.argmax(f > 0))
		pts["eye" + s] = P[i]
		pts["eyedir" + s] = d
	return pts


def sdf_normal(parts, c, h=0.002):
	c = np.asarray(c, float)
	g = np.zeros(3)
	for k in range(3):
		e = np.zeros(3)
		e[k] = h
		g[k] = full_sdf(parts, (c + e)[None])[0] - full_sdf(parts, (c - e)[None])[0]
	return _unit(g)


def add_lids(bird, ob, parts, fp):
	"""Fit and append the four lid shells to Body; add the lid bones to bird.B."""
	me = ob.data
	verts = np.array([v.co[:] for v in me.vertices])
	polys = [tuple(p.vertices) for p in me.polygons]
	eyes = {s: (fp["eye" + s], sdf_normal(parts, fp["eye" + s]), bird.EYE_R) for s in SIDES}
	lids = fit_lids(verts, polys, eyes, bird.LIDS)
	# Exactly mirror the right eye onto the left (the mesh is symmetric).
	r = lids["R"]
	m = np.array([-1.0, 1.0, 1.0])
	n, u, t = r["fr"]
	lids["L"] = dict(r, c=r["c"] * m, E=r["E"] * m, fr=lid_frame(n * m))
	bird.lids = lids
	refine_socket(me, lids, getattr(bird, "SOCKET_EDGE", 0.45) * bird.EYE_R, outer=3.0)
	snap_socket(me, lids)
	verts = np.array([v.co[:] for v in me.vertices])
	verts, moved = conform_head(verts, lids)
	me.vertices.foreach_set("co", verts.ravel())
	me.update()
	tidy_eye_region(me, lids)  # may merge a few vertices: read them back
	verts = np.array([v.co[:] for v in me.vertices])
	rig = np.zeros(len(verts))
	for info in lids.values():
		d = verts - info["E"]
		ang = np.arccos(np.clip((d / np.maximum(_len(d), 1e-9)[:, None]) @ info["fr"][0], -1, 1))
		near = _len(d) < info["Rs"] + 0.6 * info["re"]
		rig = np.maximum(rig, smoothstep(info["reach"] + 1.6 * info["beta"], info["reach"] + 0.6 * info["beta"], ang) * near)
	bird.lid_rigid = np.concatenate([rig, np.zeros(10000)])
	V, F, VB, FT, FK = lid_geometry(lids)
	bm = bmesh.new()
	bm.from_mesh(me)
	n0 = len(bm.verts)
	bv = [bm.verts.new(tuple(v)) for v in V]
	bm.verts.ensure_lookup_table()
	new_f = [bm.faces.new([bv[i] for i in f]) for f in F]
	bmesh.ops.recalc_face_normals(bm, faces=new_f)
	kind = {f: k for f, k in zip(new_f, FK)}
	for f in new_f:
		f.smooth = True
	for f in new_f:
		for e in f.edges:
			ks = {kind.get(g) for g in e.link_faces}
			if len(ks) > 1:
				e.smooth = False  # crisp lid rims
	bm.to_mesh(me)
	bm.free()
	me.update()
	tag = np.zeros(len(me.polygons), np.int64)
	tag[len(me.polygons) - len(F):] = FT
	bird.lid_face_tag = tag
	kd = np.zeros(len(me.polygons), np.int64)
	kd[len(me.polygons) - len(F):] = FK
	bird.lid_face_kind = kd
	bird.lid_vert_bone = {n0 + i: b for i, b in enumerate(VB)}
	for s in SIDES:
		L = lids[s]
		E, nn = L["E"], L["fr"][0]
		bird.B["Lid" + s] = (tuple(E), tuple(E + nn * 0.8 * L["Rs"]), "Head")
		bird.B["LidLow" + s] = (tuple(E), tuple(E + nn * 0.6 * L["Rs"]), "Head")
	r = lids["R"]
	print(f"{bird.SPECIES} lids: {2 * len(F)} tris added, sphere R {r['Rs']:.3f} (eye r {r['re']:.3f}, {math.degrees(r['beta']):.1f} deg), "
		f"head deviation {r['dev_min']:+.4f}..{r['dev_max']:+.4f} (conformed, max move {moved:.4f}), lid radii {r['r']}, thickness {r['th']}")


def paint_eyes(P, col, fp, r, ring_col, ring=1.35, iris=None):
	"""Round dark eyes with a coloured ring and a white highlight."""
	for s in SIDES:
		c = fp["eye" + s]
		if iris is not None:
			ir = soft_ell(P, c, np.array(r) * 1.25, 0.12)
			col = mix(col, iris, ir)
		rr = soft_ell(P, c, np.array(r) * ring, 0.1) * (1 - soft_ell(P, c, np.array(r) * (1.25 if iris is not None else 1.0), 0.1))
		col = mix(col, ring_col, 0.85 * rr)
		e = soft_ell(P, c, r, 0.12)
		col = mix(col, rgb(26, 22, 26), e)
		d = fp["eyedir" + s]
		hl = soft_ell(P, c + np.array([0, r[1] * 0.35, r[2] * 0.4]) + d * 0.004, np.array(r) * 0.42, 0.3)
		col = mix(col, rgb(252, 250, 246), hl * e)
	return col


def make_texture(bird, parts, variant, raster, fp):
	P, N, M, FI = raster
	img = np.zeros((TEX, TEX, 3))
	tag = np.where(FI >= 0, bird.lid_face_tag[np.maximum(FI, 0)], 0)
	body = M & (tag == 0)
	img[body] = np.clip(bird.paint(parts, P[body], N[body], variant, fp), 0, 1)
	lm = M & (tag > 0)
	if lm.any():
		kind = np.where(FI >= 0, bird.lid_face_kind[np.maximum(FI, 0)], 0)
		img[lm] = np.clip(paint_lid_texels(P[lm], tag[lm], kind[lm], bird.lids, lambda Ps, Ns: bird.paint(parts, Ps, Ns, variant, fp),
			base=bird.lid_base(variant)), 0, 1)
	img = dilate(img, M)
	os.makedirs(OUT_TEX, exist_ok=True)
	name = f"{bird.SPECIES}_{variant}"
	path = os.path.join(OUT_TEX, f"{name}.png")
	im = bpy.data.images.get(name) or bpy.data.images.new(name, TEX, TEX, alpha=False)
	rgba = np.concatenate([img, np.ones((TEX, TEX, 1))], -1).astype(np.float32)
	im.pixels.foreach_set(rgba.ravel())
	im.filepath_raw = path
	im.file_format = "PNG"
	im.save()
	return path


def make_material(bird, image_path):
	mat = bpy.data.materials.new(bird.SPECIES)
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

def build_armature(bird):
	B = bird.B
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


def skin(parts, ob, arm, lid_vert_bone=None, rigid=None):
	me = ob.data
	P = np.array([v.co[:] for v in me.vertices])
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
	A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
	if rigid is not None:
		# The head around the eyes moves rigidly with Head, so the lids never cut into it.
		w = rigid[:len(A), None]
		A = A * (1 - w)
		A[:, names.index("Head")] += w[:, 0]
	order = np.argsort(-A, 1)
	keep = np.zeros_like(A, bool)
	np.put_along_axis(keep, order[:, :4], True, 1)
	A = np.where(keep & (A > 0.02), A, 0)
	A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
	# Nothing but the lids is weighted to a lid bone, and the lids 100%.
	for b in LID_BONES:
		A[:, names.index(b)] = 0
	for vi, b in (lid_vert_bone or {}).items():
		A[vi] = 0
		A[vi, names.index(b)] = 1.0
	groups = {b: ob.vertex_groups.new(name=b) for b in names}
	for vi in range(len(P)):
		for bj in np.nonzero(A[vi])[0]:
			groups[names[bj]].add([vi], float(A[vi, bj]), "REPLACE")
	mod = ob.modifiers.new("Armature", "ARMATURE")
	mod.object = arm
	ob.parent = arm
	return A, names


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------

def Rx(deg):
	return Matrix.Rotation(math.radians(deg), 3, "X")


def Ry(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Y")


def Rz(deg):
	return Matrix.Rotation(math.radians(deg), 3, "Z")


def V(x, y, z):
	return Vector((x, y, z))


def ang2(v):
	"""Angle of a (y, z) vector."""
	return math.atan2(v[1], v[0])


class Rig:
	def __init__(self, arm):
		self.arm = arm
		self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
		self.length = {b.name: b.length for b in arm.data.bones}

	def basis_from_axes(self, bone, R=None, t=None):
		r3 = self.rest[bone].to_3x3()
		inv = r3.inverted()
		M = Matrix.Identity(4)
		if R is not None:
			M = (inv @ R @ r3).to_4x4()
		if t is not None:
			M.translation = inv @ Vector(t)
		return M

	def fk(self, basis):
		P = {}
		for name in BONE_ORDER:
			par = self.parent[name]
			Bm = basis.get(name, Matrix.Identity(4))
			if par is None:
				P[name] = self.rest[name] @ Bm
			else:
				P[name] = P[par] @ self.rest[par].inverted() @ self.rest[name] @ Bm
		return P

	def frame0(self, P, name):
		par = self.parent[name]
		return P[par] @ self.rest[par].inverted() @ self.rest[name]

	def delta(self, P, name):
		"""World transform that carries the bone's rest frame to its posed frame."""
		return P[name] @ self.rest[name].inverted()


def wing_R(sx, lift=0.0, unfold=0.0, flap=0.0, droop=0.0):
	"""Upper-wing rotation (armature axes): lift the folded wing out about its
	hinge, swing it out sideways, then flap it about the body axis."""
	return Ry(-sx * flap) @ Rz(sx * unfold) @ Ry(-sx * lift) @ Rx(droop)


def wing_lower_R(sx, flex=0.0):
	"""Lower wing: positive flex bends the primaries outwards (up when spread)."""
	return Rz(sx * flex)


class Animator:
	def __init__(self, bird, rig):
		self.bird = bird
		self.rig = rig
		self.A = bird.A
		self.CLIPS = bird.CLIPS
		self.GAITS = {"Walk": bird.WALK, "Run": bird.RUN, "Flee": bird.FLEE}
		self.reach = {}
		for s, leg in bird.LEGS.items():
			self.reach[s] = rig.length[leg["lo"]] + rig.length[leg["ft"]]
		self.leglen = bird.B["Hips"][0][2]  # hip height ~ leg length
		self.H0 = Vector(bird.B["Head"][0])
		self.N0 = Vector(bird.B["Neck"][0])
		self.K0 = Vector(bird.B["Neck2"][0])

	def speed(self, clip):
		g = self.GAITS[clip]
		return g["exc"] / (g["duty"] * self.CLIPS[clip] / FPS)

	# ------------------------------------------------------------------ body
	def body(self, clip, f):
		"""Returns (b, head, legs): b = {bone: (R, t)}, head = neck IK request,
		legs = per-leg overrides."""
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in ONESHOT else (f % n) / n
		b = {}
		head = dict(dy=0.0, dz=0.0, pitch=0.0, yaw=0.0, hyaw=0.0, roll=0.0, jaw=0.0)
		fn = getattr(self, "clip_" + clip.lower())
		legs = fn(b, head, t, t * n) or {}
		extra = getattr(self.bird, "extra_pose", None)
		if extra:
			extra(self, clip, b, head, t, t * n)
		return b, head, legs

	def wings(self, b, L, R=None, lowerL=0.0, lowerR=None):
		R = R or L
		lowerR = lowerL if lowerR is None else lowerR
		b["WingL_Upper"] = (wing_R(-1, **L), None)
		b["WingR_Upper"] = (wing_R(1, **R), None)
		b["WingL_Lower"] = (wing_lower_R(-1, lowerL), None)
		b["WingR_Lower"] = (wing_lower_R(1, lowerR), None)

	def tail(self, b, a1, a2=0.0, yaw=0.0, yaw2=0.0):
		"""Tail pitch (positive = up) and yaw."""
		b["Tail1"] = (Rz(yaw) @ Rx(a1), None)
		b["Tail2"] = (Rz(yaw2) @ Rx(a2), None)

	# Clip bodies -----------------------------------------------------------
	def clip_idle(self, b, h, t, f):
		A = self.A
		tau = 2 * math.pi
		br = math.sin(tau * t * 4)
		b["Hips"] = (Rx(0.6 * br), V(0, 0, 0.004 * br))
		b["Chest"] = (Rx(0.8 * br), V(0, 0, 0.004 * br))
		# Birds look around in quick jerks with holds.
		yaw = spline(f, [(0, 0), (8, 0), (11, 28), (24, 28), (27, -6), (36, -6), (39, -30), (50, -30), (53, 8), (62, 8), (66, 0)], 72)
		tilt = spline(f, [(0, 0), (11, 0), (13, 14), (24, 14), (27, 0), (39, 0), (41, -16), (50, -16), (53, 0)], 72)
		up = spline(f, [(0, 0), (8, 0), (11, 0.03), (24, 0.03), (27, 0.0), (36, 0), (39, 0.02), (50, 0.02), (53, -0.01), (66, 0)], 72)
		h.update(dy=0.0, dz=up * self.leglen, pitch=spline(f, [(0, 0), (11, 6), (24, 6), (27, -4), (39, 2), (53, -3), (66, 0)], 72),
			yaw=0.35 * yaw, hyaw=0.65 * yaw, roll=tilt, jaw=-3 * pulse(t, 0.6, 0.04))
		rouse = pulse(t, 0.78, 0.07)
		shake = math.sin(tau * t * 24) * rouse
		self.wings(b, dict(lift=6 * rouse + 4 * shake, unfold=2 * rouse), lowerL=4 * rouse)
		b["Spine"] = (Ry(4 * shake), None)
		self.tail(b, A["tail_up"] * (2 * br + 10 * pulse(t, 0.2, 0.05) + 6 * rouse), 0, yaw=3 * math.sin(tau * t) + 6 * shake)

	def clip_squint(self, b, h, t, f):
		"""The western stand-off close-up: only the lids move (see lid_basis)."""
		return {}

	def squint_amount(self, f):
		return ease(min(max(f / SQUINT_CLOSE, 0.0), 1.0))

	def lid_basis(self, f):
		s = self.squint_amount(f)
		out = {}
		for bone in LID_BONES:
			which = "low" if "Low" in bone else "up"
			R = lid_rot(self.bird.lids[bone[-1]], which, s, self.bird.LIDS)
			out[bone] = self.rig.basis_from_axes(bone, Matrix([list(r) for r in R]))
		return out

	def head_bob(self, u, v_step):
		"""Head offset (studs, y) during one step: hold still in the world, then thrust."""
		A = self.A
		hold = A["bob_hold"]
		amp = A["bob"] * v_step * hold
		if u < hold:
			return amp * (0.5 - u / hold)
		return amp * (-0.5 + ease((u - hold) / (1 - hold)))

	def clip_walk(self, b, h, t, f):
		A = self.A
		tau = 2 * math.pi
		n = self.CLIPS["Walk"]
		v = self.speed("Walk")
		step = (t * 2) % 1.0
		bob = self.head_bob(step, v * n / FPS / 2)
		side = math.sin(tau * (t + 0.05))
		b["Hips"] = (Rz(A["waddle_yaw"] * side) @ Ry(-A["waddle"] * math.cos(tau * t)) @ Rx(1.5 * math.cos(tau * 2 * t)),
			V(A["sway"] * math.cos(tau * t), 0, 0.012 * self.leglen * math.cos(tau * 2 * (t - 0.1)) - 0.02 * self.leglen))
		b["Chest"] = (Ry(0.5 * A["waddle"] * math.cos(tau * t)), None)
		dy, dz = A["neck_walk"]
		h.update(dy=dy + bob, dz=dz + 0.01 * math.cos(tau * 2 * t), pitch=-2, yaw=-0.5 * A["waddle_yaw"] * side,
			roll=0.3 * A["waddle"] * math.cos(tau * t))
		self.wings(b, dict(lift=2 + 1.5 * math.cos(tau * 2 * t)))
		self.tail(b, A["tail_up"] * 3 * math.cos(tau * 2 * (t - 0.15)), 2 * math.cos(tau * 2 * (t - 0.3)),
			yaw=-4 * side - 0.6 * A["waddle"] * math.sin(tau * t))

	def clip_run(self, b, h, t, f):
		A = self.A
		tau = 2 * math.pi
		c2 = math.cos(tau * 2 * t)
		b["Hips"] = (Rx(A["run_pitch"] + 2.5 * c2) @ Ry(-0.6 * A["waddle"] * math.cos(tau * t)),
			V(0, 0, -0.08 * self.leglen + 0.05 * self.leglen * math.cos(tau * 2 * (t - 0.2))))
		dy, dz, p = A["run_head"]
		h.update(dy=dy - 0.02 * c2, dz=dz + 0.015 * math.cos(tau * 2 * (t - 0.12)), pitch=p - 3 * c2, jaw=-6)
		fl = 10 * math.sin(tau * 2 * t)
		self.wings(b, dict(lift=46, unfold=32, flap=fl, droop=-4), lowerL=8 + 6 * math.sin(tau * 2 * t - 1.0))
		self.tail(b, A["tail_up"] * (6 + 4 * math.cos(tau * 2 * (t - 0.25))), 4 * math.cos(tau * 2 * (t - 0.4)))

	def clip_flee(self, b, h, t, f):
		A = self.A
		tau = 2 * math.pi
		c2 = math.cos(tau * 2 * t)
		b["Hips"] = (Rx(A["flee_pitch"] + 3 * c2) @ Ry(-0.5 * A["waddle"] * math.cos(tau * t)),
			V(0, 0, -0.12 * self.leglen + 0.07 * self.leglen * math.cos(tau * 2 * (t - 0.22))))
		b["Spine"] = (Rx(-2 * c2), None)
		dy, dz, p = A["flee_head"]
		h.update(dy=dy - 0.03 * c2, dz=dz + 0.02 * math.cos(tau * 2 * (t - 0.12)), pitch=p - 4 * c2, jaw=-16 - 5 * c2)
		# Frantic flapping: two wingbeats per stride.
		fl = math.sin(tau * 2 * t)
		self.wings(b, dict(lift=70 + 10 * fl, unfold=58, flap=38 * fl, droop=-6),
			lowerL=10 - 22 * math.sin(tau * 2 * t - 1.1))
		self.tail(b, A["tail_up"] * (14 + 5 * math.cos(tau * 2 * (t - 0.25))), 6 * math.cos(tau * 2 * (t - 0.4)))

	def clip_graze(self, b, h, t, f):
		"""Pecking at the ground with head bobs (or dabbling, for ducks), a
		look around between bouts and, for chickens / turkeys, a scratch."""
		A = self.A
		n = self.CLIPS["Graze"]
		k = lambda pts: spline(f, pts, n)
		# down: 0 = head up looking, 1 = beak at the ground.
		if A["dabble"]:
			down = k([(0, 0.0), (6, 0.0), (12, 1.0), (40, 1.0), (46, 0.15), (56, 0.15), (62, 1.0), (84, 1.0), (90, 0.0)])
			nib = 0.5 + 0.5 * math.cos(2 * math.pi * f / 4.0)
			nib_y = 0.05 * math.sin(2 * math.pi * f / 24.0)
		else:
			# Peck bursts: each peck is a quick strike from a hover height.
			pecks = [16, 22, 28, 44, 50, 84, 90]
			hover = k([(0, 0.0), (8, 0.0), (12, 0.78), (34, 0.78), (38, 0.6), (40, 0.78), (55, 0.78), (60, 0.0),
				(78, 0.15), (81, 0.78), (93, 0.78), (96, 0.0)])
			strike = 0.0
			for pk in pecks:
				d = f - pk
				if -3 < d < 3:
					strike = max(strike, 0.5 * (1 + math.cos(math.pi * d / 3)))
			down = hover + (1 - hover) * strike * (hover > 0.5)
			nib = 0.0
			nib_y = 0.0
		down = min(max(down, 0.0), 1.0)
		# Body pitch / drop follow the head (anticipating it).
		lean = k([(0, 0.0), (6, 0.0), (11, 1.0), (56, 1.0), (62, 0.25), (76, 0.25), (80, 1.0), (92, 1.0), (96, 0)])
		lean = min(max(lean, 0.0), 1.0)
		b["Hips"] = (Rx(A["graze_pitch"] * lean), V(0, 0, -A["graze_drop"] * self.leglen * lean))
		b["Chest"] = (Rx(0.25 * A["graze_pitch"] * lean), None)
		# Beak target: from the rest tip to the peck spot on the ground.
		tip0 = self.bird.TIP0
		gy = A["peck_y"] + nib_y + 0.04 * math.sin(2 * math.pi * t * 2)
		ty = tip0.y + (gy - tip0.y) * down
		tz = tip0.z + (A["peck_z"] - tip0.z) * down
		look = k([(0, 0), (56, 0), (60, 20), (68, 20), (71, -18), (76, -18), (80, 0)])
		# Between bursts the head is cocked to eye the ground (one eye at a time).
		cock = k([(0, 0), (8, 18), (14, 0), (36, 0), (39, -16), (42, 0), (58, 0), (64, 14), (72, -14), (80, 0)])
		h.update(abs=(ty, tz), pitch=A["peck_pitch"] * down + 6 * (1 - down), yaw=0.4 * look, hyaw=0.6 * look, roll=cock,
			jaw=-(10 * nib if A["dabble"] else 9 * max(0.0, down - 0.85) / 0.15))
		self.wings(b, dict(lift=3 * lean, droop=-3 * lean))
		self.tail(b, A["tail_up"] * (14 * lean + 6 * pulse(t, 0.7, 0.05)), 4 * lean, yaw=8 * pulse(t, 0.65, 0.06) * math.sin(2 * math.pi * f / 3))
		legs = {}
		if A["scratch"]:
			# Two rakes with the left foot (frames 62..78), body balanced on the right.
			sc = k([(0, 0), (61, 0), (64, 1), (78, 1), (81, 0)])
			if sc > 0:
				ph = (f - 63) / 7.0  # two rakes over 14 frames
				u = ph % 1.0 if 0 <= ph < 2 else 0.0
				# forward and up, plant, rake back along the ground
				if u < 0.35:
					s = ease(u / 0.35)
					dy, dz = -0.12 + 0.34 * s, 0.10 * math.sin(math.pi * s)
				else:
					s = ease((u - 0.35) / 0.65)
					dy, dz = 0.22 - 0.34 * s, 0.0
				dy *= self.leglen * sc / 0.8
				dz *= self.leglen * sc / 0.8
				legs["L"] = (dy, dz, -20 * sc * (dz > 0.005))
		return legs

	def clip_startle(self, b, h, t, f):
		"""Flinch, crouch, a big wing-flapping jump with the legs tucked, squawk,
		land with a squash, ruffle and settle. Starts and ends at the stand."""
		A = self.A
		k = lambda pts: spline(f, pts)
		L = self.leglen
		rise = k([(0, 0), (2, 0.03), (6, -0.2), (8, -0.16), (10, 0.35), (13, 0.85), (16, 1.0), (19, 0.8), (21, 0.25),
			(22, 0.0), (24, -0.16), (26, 0.03), (28, -0.01), (30, 0)])
		pitch = k([(0, 0), (2, 6), (6, -10), (9, 8), (13, 12), (17, 6), (20, -4), (23, -8), (26, 2), (30, 0)])
		b["Hips"] = (Rx(pitch), V(0, 0, rise * A["hop"]))
		b["Spine"] = (Rx(k([(0, 0), (6, -3), (12, 4), (22, -3), (26, 1), (30, 0)])), None)
		# Head: snaps up and back (flinch), forward on the launch, squawk.
		hz = k([(0, 0), (2, 0.07), (5, 0.04), (8, -0.03), (12, 0.05), (18, 0.03), (23, -0.06), (26, 0.02), (30, 0)])
		hy = k([(0, 0), (2, -0.08), (5, -0.06), (9, 0.04), (14, 0.02), (20, 0.0), (23, 0.06), (26, -0.02), (30, 0)])
		shake = k([(0, 0), (24, 0), (25.5, 16), (27, -12), (28.5, 5), (30, 0)])
		h.update(dy=hy * L, dz=hz * L, pitch=k([(0, 0), (2, 22), (6, 10), (10, -6), (14, 10), (20, 4), (23, -12), (27, 2), (30, 0)]),
			hyaw=shake, roll=0.6 * shake,
			jaw=k([(0, 0), (2, -6), (4, -24), (7, -12), (11, -28), (16, -20), (20, -4), (23, 0), (30, 0)]))
		# Wings: burst open, three big beats in the air, fold on landing, ruffle.
		open_ = k([(0, 0), (2, 0.3), (5, 0.9), (8, 1.0), (20, 1.0), (23, 0.5), (25, 0.15), (28, 0.05), (30, 0)])
		beat = math.sin(2 * math.pi * (f - 4) / 5.0) if 4 <= f <= 22 else 0.0
		ruff = k([(0, 0), (25, 0), (26, 1), (28, 0.6), (30, 0)]) * math.sin(f * 2.6)
		self.wings(b, dict(lift=88 * open_ + 6 * ruff, unfold=64 * open_, flap=46 * beat * open_, droop=-8 * open_),
			lowerL=12 * open_ - 26 * beat * open_)
		self.tail(b, A["tail_up"] * k([(0, 0), (2, 18), (6, -8), (12, 22), (18, 16), (22, -10), (25, 6), (30, 0)]),
			k([(0, 0), (13, 10), (23, -6), (30, 0)]), yaw=8 * ruff)
		# Legs: tucked up under the body in the air, then reach for the ground.
		air = k([(0, 0), (9, 0), (11, 1), (18, 1), (21, 0.4), (22, 0), (30, 0)])
		return {"air": dict(dy=0.10 * L * air, dz=0.22 * L * air, th=-50 * air)}

	def clip_struggle(self, b, h, t, f):
		"""Held by the player: wings thrash (out of step left / right), short
		frantic hops with the feet kicking and paddling, body twisting, head
		thrashing and squawking."""
		A = self.A
		n = self.CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		L = self.leglen
		rise = k([(0, 0.0), (3, -0.08), (6, 0.32), (9, 0.08), (12, -0.06), (15, 0.28), (18, 0.36), (21, 0.06)])
		roll = k([(0, 0), (4, -10), (9, 6), (13, 12), (18, -6), (22, -4)])
		yaw = k([(0, 6), (6, -14), (12, 4), (18, 16), (22, 4)])
		pitch = k([(0, 0), (5, 10), (9, -6), (14, 8), (19, -10), (22, -2)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), V(0, 0, max(rise, -0.05) * A["hop"] * 0.7))
		b["Spine"] = (Rz(-0.4 * yaw) @ Ry(-0.3 * roll), None)
		# Head thrashing side to side, beak open.
		side = k([(0, -26), (5, 22), (9, -8), (13, 30), (18, -24), (21, -10)])
		h.update(dy=k([(0, 0.02), (6, 0.06), (12, -0.02), (18, 0.05)]) * L, dz=k([(0, 0.04), (7, 0.08), (13, 0.0), (19, 0.07)]) * L,
			pitch=k([(0, 10), (5, 24), (10, -4), (15, 18), (20, 0)]), yaw=0.5 * side, hyaw=0.6 * side, roll=k([(0, 10), (7, -18), (13, 14), (19, -16)]),
			jaw=k([(0, -24), (3, -8), (6, -30), (10, -12), (14, -32), (18, -10), (21, -28)]))
		# Wings: big, fast, out of step.
		bl = math.sin(2 * math.pi * f / 6.0)
		br = math.sin(2 * math.pi * (f - 2) / 6.0)
		oL = k([(0, 1.0), (8, 0.8), (12, 1.0), (20, 0.85)])
		oR = k([(0, 0.85), (6, 1.0), (14, 0.8), (20, 1.0)])
		self.wings(b, dict(lift=80 * oL, unfold=52 * oL, flap=50 * bl, droop=-8), dict(lift=80 * oR, unfold=56 * oR, flap=50 * br, droop=-8),
			lowerL=10 - 30 * math.sin(2 * math.pi * f / 6.0 - 1.1), lowerR=10 - 30 * math.sin(2 * math.pi * (f - 2) / 6.0 - 1.1))
		self.tail(b, A["tail_up"] * k([(0, 10), (6, 24), (12, 0), (18, 22)]), k([(0, 6), (9, -8), (15, 10)]), yaw=k([(0, -16), (6, 18), (12, -12), (18, 20)]))
		# Feet: kick and paddle while off the ground (alternate).
		kickL = math.sin(2 * math.pi * f / 8.0)
		kickR = math.sin(2 * math.pi * (f - 4) / 8.0)
		return {"kick": {"L": (-0.16 * L * kickL, 0.12 * L * max(0, kickL), -40 + 30 * kickL),
			"R": (-0.16 * L * kickR, 0.12 * L * max(0, kickR), -40 + 30 * kickR)}}

	def clip_exhausted(self, b, h, t, f):
		"""Worn out: crouched low, wings drooping to the ground, head low and
		forward, panting with the beak open (throat and chest pumping), slow
		weight shift and an occasional head sag and recovery."""
		A = self.A
		tau = 2 * math.pi
		L = self.leglen
		pant = math.sin(tau * t * 18)  # quick shallow panting
		br = math.sin(tau * t * 3)  # 3 deep heaves
		shift = math.sin(tau * t)
		sag = pulse(t, 0.55, 0.12)
		b["Hips"] = (Ry(3 * shift) @ Rx(-10 + 1.5 * br), V(0, 0, -0.22 * L + 0.01 * L * br))
		b["Spine"] = (Rx(1.2 * br + 0.5 * pant), V(0, 0, 0.004 * pant))
		b["Chest"] = (Rx(1.5 * br + 0.8 * pant), V(0, 0, 0.006 * pant + 0.004 * br))
		h.update(dy=(0.12 + 0.02 * br) * L, dz=(-0.42 - 0.12 * sag) * L + 0.008 * pant, pitch=-14 - 10 * sag + 2 * pant,
			yaw=6 * math.sin(tau * t - 0.5), hyaw=4 * math.sin(tau * t - 0.9), roll=5 * math.sin(tau * t - 1.2),
			jaw=-20 - 6 * (0.5 + 0.5 * pant))
		self.wings(b, dict(lift=30 + 3 * br, unfold=14, droop=24 + 3 * br), lowerL=-10)
		self.tail(b, A["tail_up"] * (-14 + 2 * br), -6, yaw=3 * shift)

	# ------------------------------------------------------------- neck IK
	def solve_neck(self, basis, P, hreq):
		rig = self.rig
		D = rig.delta(P, "Chest")
		Dinv = D.inverted()
		d3 = D.to_3x3()
		fwd = d3 @ Vector((0, 1, 0))
		chest_pitch = math.degrees(math.atan2(fwd.z, math.hypot(fwd.x, fwd.y)))
		tip0 = self.bird.TIP0
		if "abs" in hreq:
			ty, tz = hreq["abs"]
			Tw = Vector((0, ty, tz))
			pitch_w = hreq["pitch"]
		else:
			# Relative requests ride with the body (offsets in studs, world axes).
			Tb = D @ tip0
			Tw = Tb + Vector((0, hreq["dy"], hreq["dz"]))
			pitch_w = hreq["pitch"] + chest_pitch
		Tl = Dinv @ Tw
		phi = pitch_w - chest_pitch
		H = Tl - Rx(phi) @ (tip0 - self.H0)
		N0, K0, H0 = self.N0, self.K0, self.H0
		n0 = Vector((N0.y, N0.z))
		k0 = Vector((K0.y, K0.z))
		h0 = Vector((H0.y, H0.z))
		h2 = Vector((H.y, H.z))
		L1 = (k0 - n0).length
		L2 = (h0 - k0).length
		dv = h2 - n0
		d = max(abs(L1 - L2) + 1e-4, min(dv.length, L1 + L2 - 1e-4))
		a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		base = ang2(dv)
		# Bend: keep the rest pose's bend direction. The rest neck bulges slightly
		# backwards, so a low or forward head always gives an arched neck (never a
		# hook or a sagging U), and the choice never flips inside a clip.
		s0 = (k0 - n0).x * (h0 - k0).y - (k0 - n0).y * (h0 - k0).x
		Hc = n0 + dv.normalized() * d
		K = None
		for cand in (base + a, base - a):
			Kc = n0 + L1 * Vector((math.cos(cand), math.sin(cand)))
			sc = (Kc - n0).x * (Hc - Kc).y - (Kc - n0).y * (Hc - Kc).x
			if K is None or sc * s0 > 0:
				K = Kc
				if sc * s0 > 0:
					break
		self.last_neck_angle = math.degrees(base)
		th1 = math.degrees(ang2(K - n0) - ang2(k0 - n0))
		th2 = math.degrees(ang2(Hc - K) - ang2(h0 - k0)) - th1
		thh = phi - th1 - th2
		basis["Neck"] = rig.basis_from_axes("Neck", Rz(hreq["yaw"]) @ Rx(th1))
		basis["Neck2"] = rig.basis_from_axes("Neck2", Rx(th2))
		basis["Head"] = rig.basis_from_axes("Head", Rz(hreq["hyaw"]) @ Ry(hreq["roll"]) @ Rx(thh))
		basis["Jaw"] = rig.basis_from_axes("Jaw", Rx(hreq["jaw"]))

	# -------------------------------------------------------------- leg IK
	def plan(self, P, leg, F):
		"""Femur angle and ankle for a ball-of-foot target F (world).

		The shank keeps a natural angle: the rest shank swung like a pendulum
		about the hip (by `A['pendulum']` of the hip->ball swing angle). The femur
		is then rotated (about X, in the hips frame) so the knee lands exactly one
		drumstick length from that ankle. Returns (femur_deg, ankle) or None when
		the leg cannot reach."""
		rig = self.rig
		B = self.bird.B
		up, lo = leg["up"], leg["lo"]
		Hr = Vector(B[up][0])
		Kr = Vector(B[up][1])
		Ar = Vector(B[lo][1])
		Br = leg["ball"]
		Dh = rig.delta(P, rig.parent[up])
		Hw = Dh @ Hr
		pend = math.atan2(F.y - Hw.y, Hw.z - F.z) - math.atan2(Br.y - Hr.y, Hr.z - Br.z)
		Aw = F + Matrix.Rotation(self.A["pendulum"] * pend, 3, "X") @ (Ar - Br)
		Al = Dh.inverted() @ Aw
		c1 = Vector((Hr.y, Hr.z))
		r1 = (Vector((Kr.y, Kr.z)) - c1).length
		c2 = Vector((Al.y, Al.z))
		r2 = rig.length[lo]
		d = (c2 - c1).length
		if d > r1 + r2 or d < abs(r1 - r2) or d < 1e-6:
			return None
		a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
		hh = math.sqrt(max(r1 * r1 - a * a, 0.0))
		e = (c2 - c1) / d
		pm = c1 + e * a
		nrm = Vector((-e.y, e.x))
		k0 = ang2(Vector((Kr.y, Kr.z)) - c1)
		best = None
		for K in (pm + nrm * hh, pm - nrm * hh):
			phi = math.degrees(ang2(K - c1) - k0)
			phi = (phi + 180) % 360 - 180
			if best is None or abs(phi) < abs(best):
				best = phi
		return best, Aw

	def solvable(self, P, leg, F):
		return self.plan(P, leg, F) is not None

	def stance(self, P, s, leg, gy):
		"""Planted foot with its ball at ground y = gy. Returns (F, theta)."""
		F0 = Vector((leg["ball"].x, gy, leg["ball"].z))
		if self.solvable(P, leg, F0):
			return F0, 0.0
		# Roll over the toe tips (heel lift): the ball rises and comes closer.
		tipv = leg["tip"] - leg["ball"]
		piv = F0 + tipv

		def Fp(th):
			return piv - Matrix.Rotation(-th, 3, "X") @ tipv
		lo_, hi_ = 0.0, math.radians(70)
		if not self.solvable(P, leg, Fp(hi_)):
			th = hi_
		else:
			for _ in range(24):
				mid = 0.5 * (lo_ + hi_)
				if self.solvable(P, leg, Fp(mid)):
					hi_ = mid
				else:
					lo_ = mid
			th = hi_
		return Fp(th), -math.degrees(th)

	def solve_leg(self, basis, P, s, leg, F, theta):
		rig = self.rig
		up, lo, ft, toe = leg["up"], leg["lo"], leg["ft"], leg["toe"]
		pl = self.plan(P, leg, F)
		femur = pl[0] if pl else 0.0
		M0 = rig.frame0(P, up)
		Bu = rig.basis_from_axes(up, Rx(femur))
		basis[up] = Bu
		P[up] = M0 @ Bu
		M1 = rig.frame0(P, lo)
		K = M1.translation
		L1, L2 = rig.length[lo], rig.length[ft]
		if pl:
			Aj = pl[1]
			Ft = F
		else:
			dv = F - K
			d = max(abs(L1 - L2) + 1e-4, min(dv.length, L1 + L2 - 1e-4))
			dh = dv.normalized()
			a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
			hh = math.sqrt(max(L1 * L1 - a * a, 0.0))
			pole = Vector((0, -1, 0))
			nrm = pole - dh * pole.dot(dh)
			if nrm.length < 1e-6:
				nrm = Vector((0, 0, 1))
			nrm.normalize()
			Aj = K + dh * a + nrm * hh
			Ft = K + dh * d
		r3 = M1.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((Aj - K).normalized())
		Bl = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		basis[lo] = Bl
		P[lo] = M1 @ Bl
		M2 = rig.frame0(P, ft)
		r3 = M2.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((Ft - M2.translation).normalized())
		Bf = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		basis[ft] = Bf
		P[ft] = M2 @ Bf
		M3 = rig.frame0(P, toe)
		Rw = Rx(theta) @ rig.rest[toe].to_3x3()
		Bt = (M3.to_3x3().inverted() @ Rw).to_4x4()
		basis[toe] = Bt
		P[toe] = M3 @ Bt

	def gait_target(self, clip, g, s, leg, t):
		duty, E = g["duty"], g["exc"]
		ph = 0.0 if s == "L" else 0.5
		u = (t - ph) % 1.0
		if u < duty:
			gy = leg["g"] + E / 2 - E * u / duty
			return ("stance", gy)
		sw = (u - duty) / (1 - duty)
		t_lift = (t - (u - duty)) % 1.0
		t_touch = (t + (1 - u)) % 1.0
		return ("swing", sw, t_lift, t_touch)

	def body_basis(self, clip, f):
		b, hreq, legs = self.body(clip, f)
		basis = {}
		for name, (R, tr) in b.items():
			basis[name] = self.rig.basis_from_axes(name, R, tr)
		P = self.rig.fk(basis)
		self.solve_neck(basis, P, hreq)
		P = self.rig.fk(basis)
		return basis, P, legs

	def pose(self, clip, f):
		n = self.CLIPS[clip]
		basis, P, legs = self.body_basis(clip, f)
		gait = self.GAITS.get(clip)
		t = min(max(f, 0), n) / n if clip in ONESHOT else (f % n) / n
		for s, leg in self.bird.LEGS.items():
			if gait is not None:
				st_ = self.gait_target(clip, gait, s, leg, t)
				if st_[0] == "stance":
					F, th = self.stance(P, s, leg, st_[1])
				else:
					_, sw, tl, tt = st_
					E = gait["exc"]
					_, Pl, _ = self.body_basis(clip, tl * n)
					_, Pt, _ = self.body_basis(clip, tt * n)
					F1, th1 = self.stance(Pl, s, leg, leg["g"] - E / 2)
					F0, th0 = self.stance(Pt, s, leg, leg["g"] + E / 2)
					e = ease(sw)
					F = F1.lerp(F0, e)
					F.z += gait["lift"] * math.sin(math.pi * sw) ** 0.9
					th = th1 + (th0 - th1) * e - gait["curl"] * math.sin(math.pi * min(1.0, sw * 1.1)) ** 1.2
					th = self.clamp_toe(leg, F, th, 0.025 * math.sin(math.pi * sw) ** 0.5)
			elif "air" in legs or "kick" in legs:
				F, th = self.air_target(P, s, leg, legs)
			elif s in legs:
				dy, dz, thx = legs[s]
				F, th = self.stance(P, s, leg, leg["g"] + dy)
				F = F + Vector((0, 0, dz))
				th += thx
			else:
				F, th = self.stance(P, s, leg, leg["g"])
			th = self.clamp_toe(leg, F, th)
			self.solve_leg(basis, P, s, leg, F, th)
		if clip == SQUINT:
			basis.update(self.lid_basis(f))
		return basis

	def clamp_toe(self, leg, F, th, margin=0.0):
		"""Curl the toes no further than keeps the toe tips above the ground."""
		tipv = leg["tip"] - leg["ball"]
		floor = leg["tip"].z - 0.002 + margin

		def tz(a):
			r = math.radians(a)
			return F.z + tipv.y * math.sin(r) + tipv.z * math.cos(r)
		if tz(th) >= floor:
			return th
		lo_, hi_ = th, max(th, 0.0) + 40.0  # tz(lo_) < floor <= tz(hi_)
		if tz(hi_) < floor:
			return hi_
		for _ in range(20):
			mid = 0.5 * (lo_ + hi_)
			if tz(mid) < floor:
				lo_ = mid
			else:
				hi_ = mid
		return hi_

	def air_target(self, P, s, leg, legs):
		"""A foot stays planted until the body carries it off the ground, then it
		rides with the hips plus a tuck / kick offset (blended over 0.08 x leg)."""
		if "air" in legs:
			a = legs["air"]
			dy, dz, th_air = a["dy"], a["dz"], a["th"]
		else:
			dy, dz, th_air = legs["kick"][s]
		Fp, thp = self.stance(P, s, leg, leg["g"])
		Dh = self.rig.delta(P, "Hips")
		Fb = Dh @ leg["ball"]
		Fc = Vector((Fb.x, Fb.y + dy, Fb.z + dz))
		hgt = Fc.z - Fp.z
		if hgt <= 0:
			return Fp, thp
		w = ease(min(1.0, hgt / (0.08 * self.leglen)))
		F = Fp.lerp(Fc, w)
		F.z = Fc.z
		return F, thp + (th_air - thp) * w

	def make_action(self, clip):
		arm = self.rig.arm
		act = bpy.data.actions.new(clip)
		act.use_fake_user = True
		arm.animation_data_create()
		arm.animation_data.action = act
		n = self.CLIPS[clip]
		prevq = {}
		# Squint keys only the lid bones; every other clip leaves them unkeyed (open).
		keyed = [pb for pb in arm.pose.bones if (pb.name in LID_BONES) == (clip == SQUINT)]
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)
		for f in range(n + 1):
			basis = self.lid_basis(f) if clip == SQUINT else self.pose(clip, f)
			for pb in keyed:
				Bm = basis.get(pb.name, Matrix.Identity(4))
				loc, q, _ = Bm.decompose()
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

def build_all(bird, textures=True):
	clear_scene()
	parts = bird.build_parts()
	ob = build_mesh(bird, parts)
	fp = feature_points(bird, parts)
	add_lids(bird, ob, parts, fp)
	unwrap(bird, ob)
	tex_paths = {}
	if textures:
		raster = rasterize(ob, TEX) + (rasterize.face_index,)
		tex_paths = {v: make_texture(bird, parts, v, raster, fp) for v in bird.VARIANTS}
	else:
		tex_paths = {v: os.path.join(OUT_TEX, f"{bird.SPECIES}_{v}.png") for v in bird.VARIANTS}
	mat = make_material(bird, tex_paths[bird.VARIANTS[0]])
	ob.data.materials.append(mat)
	arm = build_armature(bird)
	skin(parts, ob, arm, bird.lid_vert_bone, bird.lid_rigid)
	rig = Rig(arm)
	anim = Animator(bird, rig)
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
		export_animation_mode="ACTIONS", export_force_sampling=False,  # keyed channels only: lid bones stay unkeyed outside Squint
		export_optimize_animation_size=False,
		export_def_bones=True, export_materials="EXPORT", export_image_format="AUTO",
		export_normals=True, export_texcoords=True,
	)
	return path


def remove_actions():
	for a in list(bpy.data.actions):
		bpy.data.actions.remove(a)


def export_all(bird, ob, arm, mat, anim, tex_paths):
	paths = []
	set_variant_image(mat, tex_paths[bird.VARIANTS[0]])
	for clip in bird.CLIPS:
		remove_actions()
		anim.make_action(clip)
		paths.append(export(os.path.join(OUT_CLIPS, f"{bird.SPECIES}_{clip}.glb"), arm, ob))
	remove_actions()
	for clip in bird.CLIPS:
		anim.make_action(clip)
	arm.animation_data.action = bpy.data.actions["Idle"]
	for v in bird.VARIANTS:
		set_variant_image(mat, tex_paths[v])
		paths.append(export(os.path.join(OUT_ANIMALS, f"{bird.SPECIES}_{v}.glb"), arm, ob))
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


def verify(bird, paths, speeds):
	rows = []
	errors = []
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
		want = [name.split("_", 1)[1]] if is_clip else list(bird.CLIPS)
		for w in want:
			a = find_action(w)
			if not a:
				errors.append(f"{name}: missing action {w}")
			elif int(a.frame_range[1]) != bird.CLIPS[w]:
				errors.append(f"{name}: action {w} ends at {a.frame_range[1]} (want {bird.CLIPS[w]})")
		if is_clip and len(acts) != 1:
			errors.append(f"{name}: expected exactly one action, got {list(acts)}")
		check_lid_keys(name, arm, errors)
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
		if not bird.TRIS[0] <= tris <= bird.TRIS[1]:
			errors.append(f"{name}: {tris} triangles (want {bird.TRIS[0]}..{bird.TRIS[1]})")
		(x0, x1), (y0, y1), (z0, z1) = bird.SIZE
		if not (x0 <= size[0] <= x1 and y0 <= size[1] <= y1 and z0 <= size[2] <= z1):
			errors.append(f"{name}: size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} outside the expected range")
		rows.append((name, tris, len(bones), len(ob.vertex_groups), " ".join(f"{k}[{v[0]}-{v[1]}]" for k, v in acts.items()), minz, size, kb))
		if name == f"{bird.SPECIES}_{bird.VARIANTS[0]}":
			gait_checks(bird, arm, ob, speeds, errors)
			lid_checks(bird, arm, ob, errors)
	print()
	print(f"{'file':22} {'tris':>5} {'bones':>5} {'vgrp':>4} {'minZ':>6} {'size (x,y,z) Blender':>22} {'KB':>6}  actions")
	for r in rows:
		print(f"{r[0]:22} {r[1]:5d} {r[2]:5d} {r[3]:4d} {r[5]:6.3f} {r[6][0]:6.2f} {r[6][1]:6.2f} {r[6][2]:6.2f}  {r[7]:6.0f}  {r[4]}")
	if errors:
		print("\nERRORS:")
		for e in errors:
			print("  " + e)
		raise SystemExit(1)
	print("\nall checks passed")
	return rows


def check_lid_keys(name, arm, errors):
	"""Lid bones are children of Head; Squint keys exactly them, no other action keys them."""
	for b in LID_BONES:
		bb = arm.data.bones.get(b)
		if bb is None:
			errors.append(f"{name}: missing bone {b}")
		elif bb.parent is None or bb.parent.name != "Head":
			errors.append(f"{name}: bone {b} is not a child of Head")
	for a in bpy.data.actions:
		paths = {fc.data_path.split('"')[1] for fc in iter_fcurves(a) if '"' in fc.data_path}
		lid_keyed = paths & set(LID_BONES)
		if a.name.split("|")[0].startswith(SQUINT):
			if paths - set(LID_BONES) or len(lid_keyed) != 4:
				errors.append(f"{name}: {a.name} should key exactly the 4 lid bones, keys {sorted(paths)}")
			elif int(a.frame_range[1]) != SQUINT_N:
				errors.append(f"{name}: {a.name} ends at {a.frame_range[1]} (want {SQUINT_N})")
		elif lid_keyed:
			errors.append(f"{name}: {a.name} keys the lid bones {sorted(lid_keyed)}")


def lid_coverage(co, tris, tri_bone, lids, bones):
	"""Fraction of each painted eye hidden behind the given lid bones' triangles
	(rays straight in along the eye normal from outside)."""
	from mathutils.bvhtree import BVHTree
	sel = [t for t, b in zip(tris, tri_bone) if b in bones]
	if not sel:
		return {s: 0.0 for s in lids}
	bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(t) for t in sel])
	out = {}
	for s, info in lids.items():
		beta = info["beta"]
		g = np.linspace(-beta, beta, 17)
		PS, TH = np.meshgrid(g, g, indexing="ij")
		ok = np.cos(PS) * np.cos(TH) > math.cos(beta * 0.97)
		D = lid_dirs(info["fr"], PS[ok], TH[ok])
		hit = 0
		for d in D:
			q = info["E"] + d * info["Rs"]
			o = q + d * info["Rs"]
			if bvh.ray_cast(Vector(o.tolist()), Vector((-d).tolist()), info["Rs"] * 1.02)[0] is not None:
				hit += 1
		out[s] = hit / len(D)
	return out


def lid_checks(bird, arm, ob, errors, lids=None, clips=None, head_bones=("Head", "Jaw")):
	"""Lid bones, rest pose open, Squint's last frame squinting, lids never
	inside the head in any clip (from the re-imported file)."""
	from mathutils.bvhtree import BVHTree
	lids = lids or bird.lids
	clips = clips or bird.CLIPS
	me = ob.data
	gname = {g.index: g.name for g in ob.vertex_groups}
	vb = [None] * len(me.vertices)
	headw = np.zeros(len(me.vertices))
	for v in me.vertices:
		for g in v.groups:
			if gname[g.group] in head_bones:
				headw[v.index] += g.weight
			if g.weight > 0.01 and gname[g.group] in LID_BONES:
				if g.weight < 0.999:
					errors.append(f"lid vertex {v.index} weighted only {g.weight:.3f} to {gname[g.group]}")
				vb[v.index] = gname[g.group]
	me.calc_loop_triangles()
	tris = [tuple(t.vertices) for t in me.loop_triangles]
	tri_bone = [vb[t[0]] if vb[t[0]] == vb[t[1]] == vb[t[2]] else None for t in tris]
	nlid = sum(1 for b in tri_bone if b)
	lidv = np.array([b is not None for b in vb])
	body_tris = [t for t, b in zip(tris, tri_bone) if b is None]
	# The head surface: what the lids must stay outside of (the neck folding
	# against the back of the head in a peck is not the lids' business).
	head_tris = [t for t in body_tris if min(headw[i] for i in t) > 0.5]
	if any(b is None and any(lidv[i] for i in t) for t, b in zip(tris, tri_bone)):
		errors.append("a triangle mixes lid and body vertices")
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	ad = arm.animation_data
	if ad:
		ad.action = None
	bpy.context.view_layer.update()
	co = eval_verts(ob)
	up_rest = lid_coverage(co, tris, tri_bone, lids, {"LidL", "LidR"})
	all_rest = lid_coverage(co, tris, tri_bone, lids, set(LID_BONES))
	assign(arm, find_action(SQUINT))
	n = clips[SQUINT]
	bpy.context.scene.frame_set(n)
	co = eval_verts(ob)
	up_sq = lid_coverage(co, tris, tri_bone, lids, {"LidL", "LidR"})
	all_sq = lid_coverage(co, tris, tri_bone, lids, set(LID_BONES))
	bpy.context.scene.frame_set(n - 6)
	still = np.abs(eval_verts(ob) - co).max()
	print(f"Lids: {nlid} tris; eye covered at rest: upper {up_rest['L']:.2f}/{up_rest['R']:.2f}, all {all_rest['L']:.2f}/{all_rest['R']:.2f} (L/R); "
		f"Squint last frame: upper {up_sq['L']:.2f}/{up_sq['R']:.2f}, all {all_sq['L']:.2f}/{all_sq['R']:.2f}; hold drift {still:.5f}")
	for s in lids:
		if all_rest[s] > 0.08:
			errors.append(f"rest pose: lids cover {all_rest[s]:.2f} of eye {s}")
		if not 0.45 <= up_sq[s] <= 0.8:
			errors.append(f"Squint end: upper lid covers {up_sq[s]:.2f} of eye {s} (want about 0.6)")
		if all_sq[s] > 0.93:
			errors.append(f"Squint end: eye {s} fully shut ({all_sq[s]:.2f})")
	if still > 1e-4:
		errors.append(f"Squint: the held squint moves ({still:.5f})")
	# In every clip: over the eye (inside the socket) the lids stay outside the eye; round it they
	# stay under the skin of the socket's rim (hidden), and nowhere do they stand out of the head.
	scale = min(l["re"] for l in lids.values())
	a0 = LID_SOCKET["a0"]
	hb = arm.data.bones["Head"]
	worst_in, worst_show, worst_out = (1.0, ""), (-1.0, ""), (-1.0, "")
	lid_idx = np.nonzero(lidv)[0]
	for clip, nf in clips.items():
		assign(arm, find_action(clip))
		for f in sorted(set(list(range(0, nf + 1, 3)) + [nf])):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			M = np.array(arm.matrix_world @ arm.pose.bones["Head"].matrix @ hb.matrix_local.inverted())
			bvh = BVHTree.FromPolygons([tuple(v) for v in co], head_tris)
			for vi in lid_idx:
				loc, nrm, _, dist = bvh.find_nearest(Vector(co[vi].tolist()))
				sd = (Vector(co[vi].tolist()) - loc).dot(nrm)
				# where on the head (rest frame) is the nearest point: inside the socket or on its rim?
				q = np.linalg.solve(M[:3, :3], np.array(loc) - M[:3, 3])
				ang = min(math.acos(max(-1.0, min(1.0, float(_unit(q - l["E"]) @ l["fr"][0])))) / l["beta"] for l in lids.values())
				if ang < a0 - 0.05:
					if sd < worst_in[0]:
						worst_in = (sd, f"{clip} f{f}")
				elif ang > LID_SOCKET["a1"] + 0.1 and sd > worst_show[0]:
					worst_show = (sd, f"{clip} f{f} {vb[vi]} at {ang:.2f} beta")
				if sd > worst_out[0]:
					worst_out = (sd, f"{clip} f{f}")
	print(f"Lids over all clips: closest to the eye {worst_in[0]:+.4f} ({worst_in[1]}), highest over the rim {worst_show[0]:+.4f} "
		f"({worst_show[1]}), highest over the head {worst_out[0]:+.4f} studs ({worst_out[1]})")
	if worst_in[0] < -0.04 * scale:
		errors.append(f"lid inside the eye by {-worst_in[0]:.4f} at {worst_in[1]}")
	if worst_show[0] > 0.02 * scale:
		errors.append(f"lid shows through the socket rim by {worst_show[0]:.4f} at {worst_show[1]}")
	if worst_out[0] > 0.6 * scale:
		errors.append(f"lid stands {worst_out[0]:.4f} out of the head at {worst_out[1]}")


def gait_checks(bird, arm, ob, speeds, errors):
	co_rest = np.array([v.co[:] for v in ob.data.vertices])
	low = co_rest[:, 2].min()
	feet, down = np.nonzero(co_rest[:, 2] < max(0.012, low + .008))[0], max(0.006, low + .004)
	for clip in ("Walk", "Run", "Flee"):
		assign(arm, find_action(clip))
		n = bird.CLIPS[clip]
		v = speeds[clip]
		lows, slide, prev = [], [], None
		for f in range(n + 1):
			bpy.context.scene.frame_set(f)
			c = eval_verts(ob)[feet]
			lows.append(c[:, 2].min())
			if prev is not None:
				both = (c[:, 2] < down) & (prev[:, 2] < down)
				if both.any():
					slide.append(np.abs((c[both, 1] - prev[both, 1]) + v / FPS).max())
			prev = c
		slide = max(slide) if slide else 0.0
		lo = min(lows)
		print(f"{clip}: lowest foot z over the loop {lo:.3f} (highest frame-min {max(lows):.3f}), max planted sole slip {slide:.4f} studs/frame, ground speed {v:.2f} studs/s")
		if clip == "Walk" and lo < -0.05:
			errors.append(f"Walk: foot below ground ({lo:.3f})")
		if clip == "Walk" and max(lows) > 0.02:
			errors.append(f"Walk: no foot on the ground at some frame ({max(lows):.3f})")
		if lo < -0.08:
			errors.append(f"{clip}: foot below ground ({lo:.3f})")
		if slide > 0.02:
			errors.append(f"{clip}: planted foot slides {slide:.3f} studs/frame")
	assign(arm, find_action("Idle"))
	bpy.context.scene.frame_set(0)
	stand = eval_verts(ob)
	for clip in ("Idle", "Graze", "Startle", "Struggle", "Exhausted"):
		assign(arm, find_action(clip))
		lows = []
		for f in range(bird.CLIPS[clip] + 1):
			bpy.context.scene.frame_set(f)
			co = eval_verts(ob)
			lows.append(co[:, 2].min())
			if clip == "Startle" and f in (0, bird.CLIPS[clip]):
				dev = np.abs(co[feet] - stand[feet]).max()
				if dev > 0.03:
					errors.append(f"Startle frame {f}: feet not at the standing pose ({dev:.3f})")
		air = max(lows)
		print(f"{clip}: lowest vertex z over the clip {min(lows):.3f}, highest frame-min {air:.3f}")
		if min(lows) < -0.06:
			errors.append(f"{clip}: mesh below ground ({min(lows):.3f})")
		if clip == "Startle" and air < 0.15 * bird.A["hop"] / 0.6:
			errors.append(f"Startle: the jump never leaves the ground ({air:.3f})")
	# Graze: the beak reaches the ground in front of the feet.
	assign(arm, find_action("Graze"))
	tip = np.argmin(np.linalg.norm(co_rest - np.array(bird.BEAK_TIP), axis=1))
	near = np.linalg.norm(co_rest - co_rest[tip], axis=1) < 0.06
	zs, ys = [], []
	for f in range(0, bird.CLIPS["Graze"] + 1, 2):
		bpy.context.scene.frame_set(f)
		co = eval_verts(ob)[near]
		zs.append(co[:, 2].min())
		ys.append(co[:, 1].mean())
	toe_y = max(l["tip"].y for l in bird.LEGS.values())
	print(f"Graze: beak lowest z {min(zs):.3f} (at y {ys[int(np.argmin(zs))]:.2f}; toe tips at y {toe_y:.2f})")
	if min(zs) > 0.08:
		errors.append(f"Graze: beak never reaches the ground ({min(zs):.3f})")


# ---------------------------------------------------------------------------
# Previews (Cycles CPU, 1 thread, low samples)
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


def camera(loc, target, lens=50):
	sc = bpy.context.scene
	cd = bpy.data.cameras.new("Cam")
	cd.lens = lens
	cam = bpy.data.objects.new("Cam", cd)
	sc.collection.objects.link(cam)
	cam.location = loc
	cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
	sc.camera = cam
	return cam


def render(path):
	bpy.context.scene.render.filepath = path
	bpy.ops.render.render(write_still=True)


def variant_copy(ob, arm, tex_path):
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
	me = bpy.data.meshes.new("Player")
	ob = bpy.data.objects.new("Player", me)
	bpy.context.scene.collection.objects.link(ob)
	r, h = 0.85, 5.2
	verts, faces = [], []
	rings, seg = 24, 32
	for i in range(rings + 1):
		a = math.pi * i / rings
		zc = (h - r) if a < math.pi / 2 else r
		for j in range(seg):
			bb = 2 * math.pi * j / seg
			verts.append((r * math.sin(a) * math.cos(bb), r * math.sin(a) * math.sin(bb), zc + r * math.cos(a)))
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


def hide_sources(ob, arm):
	for o in (ob, arm):
		o.hide_render = True


def preview_lineup(bird, ob, arm, tex_paths):
	k = bird.PREVIEW_K
	setup_render((900, 380), 12)
	hide_sources(ob, arm)
	nv = len(bird.VARIANTS)
	xs = [(i - (nv - 1) / 2) * 1.55 * k for i in range(nv)]
	for i, v in enumerate(bird.VARIANTS):
		a2, b2 = variant_copy(ob, arm, tex_paths[v])
		a2.location = (xs[i], 0, 0)
		a2.rotation_euler = (0, 0, math.radians(-125))
	camera((0.3 * k, -9.5 * k, 1.9 * k), (0.3 * k, 0, 0.62 * k), lens=45)
	render(os.path.join(OUT_PREV, f"{bird.SPECIES.lower()}_lineup.png"))


def preview_scale(bird, ob, arm, tex_paths):
	setup_render((900, 500), 12)
	hide_sources(ob, arm)
	a2, b2 = variant_copy(ob, arm, tex_paths[bird.VARIANTS[0]])
	a2.rotation_euler = (0, 0, math.radians(-90))
	player = capsule_player(0.0, -2.0 - bird.PREVIEW_K * 0.3)
	camera((17.5, -1.2, 2.9), (0.0, -1.2, 2.55), lens=50)
	render(os.path.join(OUT_PREV, f"{bird.SPECIES.lower()}_scale.png"))


def preview_sheet(bird, ob, arm, anim, tex_paths, rows, out_name, variant=None):
	"""rows: [(clip, frames, view)]; view 'side' or '34'."""
	k = bird.PREVIEW_K
	w, h = 300, 225
	setup_render((w, h), 10)
	hide_sources(ob, arm)
	a2, b2 = variant_copy(ob, arm, tex_paths[variant or getattr(bird, "ACTION_VARIANT", bird.VARIANTS[1])])
	tiles = []
	cols = max(len(fr) for _, fr, _ in rows)
	for clip, frames, view in rows:
		if view == "side":
			camera((5.6 * k, 0.0, 1.2 * k), (0, 0.0, 1.0 * k), lens=42)
		else:
			camera((3.2 * k, 3.8 * k, 1.7 * k), (0, 0.0, 0.8 * k), lens=40)
		for f in frames:
			apply_basis(a2, anim.pose(clip, f))
			p = f"/tmp/{bird.SPECIES}_tile_{clip}_{f}_{view}.png"
			render(p)
			tiles.append(p)
	grid_tiles(tiles, w, h, cols, os.path.join(OUT_PREV, out_name))


def preview_squint(bird, ob, arm, anim, tex_paths):
	"""Head close-up, 3/4 front: rest pose next to Squint's last (held) frame,
	for a light and a dark variant."""
	w, h = 450, 250
	setup_render((w, h), 14)
	hide_sources(ob, arm)
	L = bird.lids
	hc = 0.5 * (L["L"]["c"] + L["R"]["c"]) + np.array([0, 0.25, 0.1]) * L["R"]["re"]
	re = L["R"]["re"]
	d = _unit(getattr(bird, "SQUINT_VIEW", (0.7, 0.7, 0.14)))
	tiles = []
	for v in getattr(bird, "SQUINT_VARIANTS", (bird.VARIANTS[0], bird.VARIANTS[-1])):
		a2, b2 = variant_copy(ob, arm, tex_paths[v])
		for f in (None, SQUINT_N):
			apply_basis(a2, {} if f is None else anim.pose(SQUINT, f))
			camera(tuple(hc + d * re * getattr(bird, "SQUINT_DIST", 30.0)), tuple(hc), lens=60)
			p = f"/tmp/{bird.SPECIES}_squint_{v}_{f}.png"
			render(p)
			tiles.append(p)
		a2.hide_render = b2.hide_render = True
	grid_tiles(tiles, w, h, 2, os.path.join(OUT_PREV, f"{bird.SPECIES.lower()}_squint.png"))


ACTION_ROWS = [
	("Startle", (3, 7, 12, 16, 23), "side"),
	("Flee", (0, 2, 4, 6, 9), "side"),
	("Struggle", (0, 4, 8, 13, 18), "34"),
	("Exhausted", (0, 6, 20, 40, 60), "34"),
]
MOTION_ROWS = [
	("Walk", (0, 6, 12, 18), "side"),
	("Run", (0, 3, 7, 10), "side"),
	("Graze", (0, 16, 40, 66), "34"),
	("Idle", (0, 18, 44, 56), "34"),
]


def chase_diag(bird, ob, arm, anim):
	for clip in bird.CLIPS:
		lows = []
		for f in range(0, bird.CLIPS[clip] + 1, 2):
			apply_basis(arm, anim.pose(clip, f))
			bpy.context.view_layer.update()
			lows.append(eval_verts(ob)[:, 2].min())
		print(f"{clip:10s} min z: " + " ".join(f"{v:+.2f}" for v in lows))
	apply_basis(arm, {})


def run(cls):
	bird = cls()
	bird.setup()
	args = sys.argv[1:]
	t_ = "--fast" not in args
	speeds = {}
	parts, ob, arm, mat, anim, tex_paths = build_all(bird, textures=t_)
	for c in ("Walk", "Run", "Flee"):
		speeds[c] = anim.speed(c)
	me = ob.data
	me.calc_loop_triangles()
	print(f"{bird.SPECIES} Body: {len(me.vertices)} verts, {len(me.loop_triangles)} tris")
	if "--diag" in args:
		chase_diag(bird, ob, arm, anim)
	shots = [a.split("=", 1)[1] for a in args if a.startswith("--shot=")]
	if shots:
		# Debug close-ups (not committed): --shot=Clip:frame:view[,Clip:frame:view...]
		k = bird.PREVIEW_K
		setup_render((480, 360), 10)
		hide_sources(ob, arm)
		a2, b2 = variant_copy(ob, arm, tex_paths[bird.VARIANTS[1 if len(bird.VARIANTS) > 1 else 0]])
		tiles = []
		for spec in shots[0].split(","):
			clip, f, view = spec.split(":")
			apply_basis(a2, anim.pose(clip, float(f)))
			if view == "side":
				camera((3.6 * k, 0.0, 1.0 * k), (0, 0.0, 0.8 * k), lens=40)
			elif view == "front":
				camera((0.6 * k, 3.8 * k, 1.2 * k), (0, 0.0, 0.8 * k), lens=40)
			elif view == "back":
				camera((-2.0 * k, -3.4 * k, 1.6 * k), (0, 0.0, 0.8 * k), lens=40)
			else:
				camera((2.4 * k, 2.9 * k, 1.5 * k), (0, 0.0, 0.8 * k), lens=40)
			p = f"/tmp/{bird.SPECIES}_shot_{clip}_{f}_{view}.png"
			render(p)
			tiles.append(p)
		grid_tiles(tiles, 480, 360, min(3, len(tiles)), f"/tmp/{bird.SPECIES}_shots.png")
		return
	sheets = [a for a in args if a.startswith("--sheet=")]
	if sheets:
		which = set(sheets[0].split("=", 1)[1].split(","))
		if "all" in which:
			which = {"lineup", "scale", "action", "motion"}
		if "lineup" in which:
			preview_lineup(bird, ob, arm, tex_paths)
			parts, ob, arm, mat, anim, tex_paths = build_all(bird, textures=False)
		if "scale" in which:
			preview_scale(bird, ob, arm, tex_paths)
			parts, ob, arm, mat, anim, tex_paths = build_all(bird, textures=False)
		if "action" in which:
			preview_sheet(bird, ob, arm, anim, tex_paths, ACTION_ROWS, f"{bird.SPECIES.lower()}_action.png")
			parts, ob, arm, mat, anim, tex_paths = build_all(bird, textures=False)
		if "motion" in which:
			preview_sheet(bird, ob, arm, anim, tex_paths, MOTION_ROWS, f"{bird.SPECIES.lower()}_motion.png")
			parts, ob, arm, mat, anim, tex_paths = build_all(bird, textures=False)
		if "squint" in which:
			preview_squint(bird, ob, arm, anim, tex_paths)
		return
	if "--no-export" in args:
		return
	paths = export_all(bird, ob, arm, mat, anim, tex_paths)
	verify(bird, paths, speeds)
	print(f"Ground speed: Walk {speeds['Walk']:.2f} studs/s, Run {speeds['Run']:.2f} studs/s, Flee {speeds['Flee']:.2f} studs/s")
	print("Clip lengths: " + ", ".join(f"{c} {bird.CLIPS[c]} frames ({bird.CLIPS[c] / FPS:.2f} s{'' if c in ONESHOT else ', loop'})" for c in bird.CLIPS))
