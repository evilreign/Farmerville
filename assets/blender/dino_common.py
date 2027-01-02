"""Shared base of the dinosaurs (first used by World 2, zone 3: compsognathus, protoceratops, gallimimus, plateosaurus,
kentrosaurus). Not run on its own: a species is a subclass of Dino in its own file, with main(Species) at the end.

The pipeline (mesh, eyes and lids, texture, rig, export, checks, previews, command line) is zone6_common.py, the lids
are zone9_common.py's and the legs' solver is cat_legs.py's. This adds what dinosaurs share:

  * the trunk from tail tip to skull as one loft (SPINE), with its bones and weights from TAIL_CUTS and FORE_CUTS;
  * hind legs with thigh, shin, long upright foot and toes (LegB*_Upper, _Lower, _Hock, _Hoof); a two-legged species'
    arms are LegF*_Upper, _Lower, _Hoof, moved by hand, and a four-legged one has front legs with a shoulder blade;
  * a mouth that is cut open along the lip line, so shut lips meet exactly and nothing stretches between open ones,
    with a lined inside, teeth and a tongue;
  * pieces: claws, teeth, spikes and plates as clean little meshes of their own, one bone each;
  * a scaly hide (dino_skin.py) over the species' own colour pattern, on a 2048 texture. The rules are in DINOSAUR_SKIN.md. No spots, pits or bumps in
    clusters: they upset people with trypophobia;
  * all eight clips, tuned by M and extended in act(); Graze finds the ground by itself, the tail never enters it;
  * checks of every clip: knees that fold too far, legs out of reach, pieces that cut into the body, the pupil in Squint.

Coordinates are studs, the animal looks along +Y, its left is -X. Side views are (y, z). Head coordinates are (x, a, b):
a runs forward from HEAD_AT along the skull, b up, tilted nose down by TILT degrees.
Angles in the clips: [pitch, yaw, roll] in degrees. Pitch + lifts the nose, swings a hanging arm forward and lowers the
tail; a jaw opens with -. Yaw + turns the nose to the animal's left. Roll + lowers its right side.
Besides zone6_common.py's options, --draft takes --mouth (the open jaws) and --check (the checks above).
"""

from __future__ import annotations

import io
import json
import math
import os
import struct
import sys
from collections import defaultdict

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import dino_skin  # noqa: E402
import zone6_common as Z  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, noise3, pulse, rgb, rot_x, rot_y, rot_z,  # noqa: E402, F401
	sd_ellipsoid, sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)
from zone9_common import Zone9Animal  # noqa: E402

MOUTH, PIECE = 10, 100  # vertex kinds after zone6_common's: the lining of the mouth; PIECE + n: piece n
main = Z.main


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def ell(c, r, rot=None):
	return lambda P: sd_ellipsoid(P, c, r, rot)


def cone(a, b, r1, r2):
	return lambda P: sd_roundcone(P, a, b, r1, r2)


def flat_cone(a, b, r1, r2, flat):
	"""A round cone squeezed from side to side to `flat` of its width (a thigh, a shoulder)."""
	k = np.array([1 / flat, 1, 1])
	a, b = np.asarray(a, float) * k, np.asarray(b, float) * k
	return lambda P: sd_roundcone(P * k, a, b, r1, r2) * (flat + 1) / 2


def smooth_path(pts, n=24):
	pts = np.asarray(pts, float)
	x = np.linspace(0, len(pts) - 1, n)
	return np.array([[spline(v, list(enumerate(pts[:, a]))) for a in range(pts.shape[1])] for v in x])


def tube(pts, rad, n=24):
	"""A tube on a smooth curve; rad: a radius for each point."""
	fine = smooth_path([(*p, r) for p, r in zip(pts, rad)], n)
	return lambda P: sd_polyline(P, fine[:, :3], fine[:, 3])[0]


def monotone(x, v, q):
	"""Smooth curve through (x, v) that never overshoots."""
	x, v = np.asarray(x, float), np.asarray(v, float)
	h, s = np.diff(x), np.diff(v) / np.diff(x)
	m = np.concatenate([[s[0]], np.zeros(len(x) - 2), [s[-1]]])
	for i in range(1, len(x) - 1):
		if s[i - 1] * s[i] > 0:
			a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
			m[i] = (a + b) / (a / s[i - 1] + b / s[i])
	i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1)
	t = (q - x[i]) / h[i]
	return ((2 * t ** 3 - 3 * t ** 2 + 1) * v[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
		+ (-2 * t ** 3 + 3 * t ** 2) * v[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])


class Trunk:
	"""A body lofted along a curve in the y-z plane. Stations, tail tip first: (y, z, half width, height above the line,
	depth below it[, squareness]). Squareness 2 is an ellipse, 3 a box with round corners."""

	def __init__(self, stations, n=100):
		st = np.array([tuple(s) + (2.0,) * (6 - len(s)) for s in stations], float)
		u = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(st[:, :2], axis=0).T))])
		q = np.linspace(0, u[-1], n)
		m = np.empty((len(st), 2))
		m[1:-1] = (st[2:, :2] - st[:-2, :2]) / (u[2:] - u[:-2])[:, None]
		m[0], m[-1] = (st[1, :2] - st[0, :2]) / (u[1] - u[0]), (st[-1, :2] - st[-2, :2]) / (u[-1] - u[-2])
		i = np.clip(np.searchsorted(u, q) - 1, 0, len(u) - 2)
		h = (u[i + 1] - u[i])[:, None]
		t = ((q - u[i])[:, None]) / h
		self.C = ((2 * t ** 3 - 3 * t ** 2 + 1) * st[i, :2] + (t ** 3 - 2 * t ** 2 + t) * h * m[i]
			+ (-2 * t ** 3 + 3 * t ** 2) * st[i + 1, :2] + (t ** 3 - t ** 2) * h * m[i + 1])
		self.L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.C, axis=0).T))])  # length along the line
		self.at_station = np.interp(u, q, self.L)
		self.R = np.stack([monotone(u, st[:, k], q) for k in (2, 3, 4, 5)], 1)
		T = np.gradient(self.C, axis=0)
		self.T = T / _len(T)[:, None]

	def length(self, station):
		"""Length along the line at a station number (may lie between two)."""
		return float(np.interp(station, np.arange(len(self.at_station)), self.at_station))

	def point(self, station):
		s = self.length(station)
		return (0.0, float(np.interp(s, self.L, self.C[:, 0])), float(np.interp(s, self.L, self.C[:, 1])))

	def radii(self, s):
		return np.stack([np.interp(s, self.L, self.R[:, k]) for k in range(4)], 1)

	def coords(self, P):
		"""(s, v, over, R): length along the line, height over it, how far past its ends, and the radii there."""
		q = P[:, 1:]
		near = np.concatenate([np.argmin(((q[i:i + 40000, None] - self.C[None]) ** 2).sum(-1), 1) for i in range(0, len(q), 40000)]) if len(q) else np.zeros(0, int)
		best, s = np.full(len(q), 1e9), np.zeros(len(q))
		c = np.zeros((len(q), 2))
		for k in (-1, 0):
			i = np.clip(near + k, 0, len(self.C) - 2)
			a, d = self.C[i], self.C[i + 1] - self.C[i]
			t = np.clip(((q - a) * d).sum(1) / (d * d).sum(1), 0, 1)
			p = a + t[:, None] * d
			dist = ((q - p) ** 2).sum(1)
			m = dist < best
			best[m], c[m], s[m] = dist[m], p[m], (self.L[i] + t * (self.L[i + 1] - self.L[i]))[m]
		T = np.stack([np.interp(s, self.L, self.T[:, k]) for k in (0, 1)], 1)
		T /= _len(T)[:, None]
		e = q - c
		v, over = e[:, 1] * T[:, 0] - e[:, 0] * T[:, 1], np.abs((e * T).sum(1))
		over = np.where((s <= 0) | (s >= self.L[-1]), over, 0)
		return s, v, over, self.radii(s)

	def __call__(self, P):
		s, v, over, R = self.coords(P)
		w, h, p = np.maximum(R[:, 0], 0.01), np.maximum(np.where(v > 0, R[:, 1], R[:, 2]), 0.01), R[:, 3]
		a, b = np.abs(P[:, 0]) / w, np.abs(v) / h
		r = np.maximum((a ** p + b ** p) ** (1 / p), 1e-6)
		g = r ** (1 - p) * np.hypot(a ** (p - 1) / w, b ** (p - 1) / h)
		d = np.maximum((r - 1) / np.maximum(g, 1e-6), -np.minimum(w, h))
		return np.where(over > 0, np.hypot(np.maximum(d, 0), over), d)


# ---------------------------------------------------------------------------
# Patterns, 0..1 (P in studs)
# ---------------------------------------------------------------------------

def fbm(P, f, octaves=3, seed=0.0):
	P = np.asarray(P) * f + 17.3 * seed + 40
	return sum(noise3(P * 2.0 ** k + 7.3 * k) * 0.5 ** k for k in range(octaves)) / sum(0.5 ** k for k in range(octaves))


def cells(P):
	"""Distance to the nearest and second nearest of one scattered point a unit cell."""
	i = np.floor(P).astype(int)
	d1, d2 = np.full(len(P), 9.0), np.full(len(P), 9.0)
	for o in np.ndindex(3, 3, 3):
		c = i + np.array(o) - 1
		x, y, z = (c & 63).T
		q = c + 0.1 + 0.8 * np.stack([Z._LATTICE[x, y, z], Z._LATTICE[y, z, x], Z._LATTICE[z, x, y]], 1)
		d = _len(P - q)
		d1, d2 = np.minimum(d1, d), np.minimum(d2, np.maximum(d1, d))
	return d1, d2


def bands(v, period, duty=0.5, soft=0.15):
	"""Soft stripes across v."""
	return smoothstep(soft, -soft, np.abs((v / period) % 1.0 - 0.5) * 2 - duty)


def blob(P, c, r, e=0.3):
	"""A soft ellipsoidal patch, 1 inside."""
	return smoothstep(1 + e, 1 - e, _len((P - np.array(c)) / np.array(r)))


# ---------------------------------------------------------------------------
# Gaits: see cat_legs.py. Here `pair` (hock against knee) and `elbow` are degrees more than when standing.
# ---------------------------------------------------------------------------

def gait(frames, duty, exc, phase, lift, front=None, track=0.0, centre=0.0, drop=38, curl=60, fold=14, swing=2.4):
	"""One gait. exc: studs a foot travels on the ground; lift: how high the toes swing; track: how far under the body the
	feet are set; drop / curl: how far the heel end has risen at lift-off and how far the toes hang in the swing."""
	back = dict(lift=lift, early=0.85, over=4, trail=3, centre=centre, track=track,
		paw=[(0, 6), (0.12, 0), (0.7, 0), (0.86, -0.32 * drop), (1, -drop), (1.25, -curl), (1.62, -0.42 * curl), (1.93, 8)],
		pair=[(0, 0), (0.4, -0.3 * fold), (1, 0.5 * fold), (1.35, fold), (1.8, 0.3 * fold)])
	g = dict(frames=frames, duty=duty, exc=exc, phase=phase, back=back)
	if front is not None:
		g["front"] = dict(dict(back, elbow=[(0, 4), (0.35, -3), (0.8, 2), (1, 0), (1.4, -26), (1.8, 0)], load=[(0, 1), (1, 1), (1.45, 0.4)]), **front)
	return g


def two_legs(hip, walk=(26, 0.62, 0.72, 0.1), run=(15, 0.36, 0.78, 0.15), flee=(12, 0.3, 0.88, 0.18), track=0.08):
	"""GAIT for a two-legged dinosaur with hips `hip` studs high. Each gait: frames, duty, stroke and lift in hip heights."""
	out = {}
	for clip, (n, d, e, l), drop, curl in (("Walk", walk, 36, 56), ("Run", run, 42, 60), ("Flee", flee, 46, 66)):
		out[clip] = gait(n, d, e * hip, {"BL": 0.0, "BR": 0.5}, l * hip, track=track * hip, drop=drop, curl=curl)
	return out


def four_legs(hip, walk=(30, 0.66, 0.6, 0.09), run=(16, 0.45, 0.75, 0.18), flee=(12, 0.38, 0.85, 0.22), track=0.04, front=None):
	"""GAIT for a four-legged one: a four-beat walk, then a trot."""
	out, front = {}, front or {}
	ph = dict(Walk={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72}, Run={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, Flee={"BL": 0.0, "FR": 0.05, "BR": 0.5, "FL": 0.55})
	for clip, (n, d, e, l), drop, curl in (("Walk", walk, 28, 42), ("Run", run, 36, 54), ("Flee", flee, 40, 60)):
		out[clip] = gait(n, d, e * hip, ph[clip], l * hip, front=front, track=track * hip, drop=drop, curl=curl)
	return out


def jpeg_images(path):
	"""Packs the textures inside a GLB as JPEG: a scaly 2048 texture is 5 MB as a PNG and looks the same at a third of that.
	The PNG in assets/textures stays the original."""
	raw = open(path, "rb").read()
	n = int.from_bytes(raw[12:16], "little")
	js, binary = json.loads(raw[20:20 + n]), raw[28 + n:]
	images = {im["bufferView"]: im for im in js.get("images", []) if im["mimeType"] == "image/png"}
	if not images:
		return
	out = bytearray()
	for i, v in enumerate(js["bufferViews"]):
		at = v.get("byteOffset", 0)
		data = binary[at:at + v["byteLength"]]
		if i in images and (im := Image.open(io.BytesIO(data))).convert("RGBA").getextrema()[3][0] == 255:  # see-through hair stays a PNG
			b = io.BytesIO()
			im.convert("RGB").save(b, "JPEG", quality=95, subsampling=0)
			data, images[i]["mimeType"] = b.getvalue(), "image/jpeg"
		out += b"\0" * (-len(out) % 4)
		v["byteOffset"], v["byteLength"] = len(out), len(data)
		out += data
	out += b"\0" * (-len(out) % 4)
	js["buffers"][0]["byteLength"] = len(out)
	head = json.dumps(js, separators=(",", ":")).encode()
	head += b" " * (-len(head) % 4)
	with open(path, "wb") as f:
		f.write(b"glTF" + struct.pack("<II", 2, 28 + len(head) + len(out)))
		f.write(struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(out), b"BIN\0") + out)


class Dino(cat_legs.CatLegs, Zone9Animal):
	BIPED = True
	K = 1.0  # cat_legs.py's design scale: everything here is in studs
	SLIDE = 0.2
	# -- shape, set by the species --
	SPINE: list = []  # stations of Trunk
	TAIL_CUTS: tuple = ()  # station numbers where the tail's bones begin, hips first; the last one ends at station 0
	FORE_CUTS: tuple = ()  # where Spine, Chest, Neck, Neck2 (...) and Head begin
	RIBS = None  # (first, last) station of the flanks that swell with the breath
	HIND: dict = {}  # x, then (y, z) of top, knee, ankle, ball and y of ground (under the toes)
	FRONT: dict = {}  # four legs: x, (y, z) of blade, top, joint, foot (wrist) and y of ground
	ARM: dict = {}  # two legs: (x, y, z) of top, joint, foot (wrist), tip of the right arm
	HEAD_AT, TILT = (0.0, 0.0), 0.0  # (y, z) of the back of the skull, and how far the nose points down
	HEAD_LONG = 1.0
	LIP: list = []  # the closed mouth, (a, b) from the corner to past the tip of the snout
	JAW_AT = (0.0, 0.0)  # the jaw's hinge (a, b)
	MOUTH_DEPTH = (0.1, 0.1)  # how high the palate and how deep the floor lie
	MOUTH_INSET = 0.1  # how far behind the tip of the snout they reach their full depth
	CHEEK = 0.28  # share of the mouth's length over which the corner opens as a wedge
	GAPE = 22  # degrees the jaw opens at most, in any clip
	NOSTRILS = None  # (x, a, b, half length, half height, turn in degrees)
	FOLDS: list = []  # skin folds: ([(y, z), ...], depth, width, side), see rhino.py
	FOLD_X = 0.1  # none nearer to the middle than this
	SCALE = 0.05  # size of a scale on the body, in studs: 5 texels at the least (the build prints how many it has)
	WRINKLES = 1.0  # how wrinkled the hide is, 0..1.3
	RINGS = 22  # wrinkles across a limb or the neck, to the length of a hind leg
	EMBOSS = 0.5  # how strongly the relief of the hide is lit
	COATS: dict = {}  # variant -> colours; needs hide, dark (creases), lid, iris, claw
	KNEE_MIN, ANKLE_MIN = 66, 72  # degrees: no knee and no ankle folds further than this in a gait
	FACE_DETAIL = 0.3  # how readily the face gives up triangles against the body: less keeps more
	MEAL = 0.03  # height of the snout over the ground while it eats
	# -- motion --
	M0 = dict(
		look=16, quick=False, breath=0.7, sway=0.03, tail=5,
		walk=dict(bob=0.025, roll=2.5, yaw=4, sway=0.03, pitch=0, neck=0, pump=2.5, tail=5, lift=0),
		run=dict(bob=0.04, roll=2, yaw=4, sway=0.01, pitch=-3, neck=-10, pump=3, tail=5, lift=-3, jaw=-2),
		flee=dict(bob=0.05, roll=2, yaw=5, sway=0.0, pitch=-6, neck=-18, pump=4, tail=7, lift=-5, jaw=-9),
		graze=dict(hips=-26, chest=-6, neck=-62, head=18, crouch=0.12, bites=3, up=0.16),
		startle=dict(jump=0.16, crouch=0.1, pitch=9, neck=12, jaw=0.8),
		struggle=dict(back=0.06, crouch=0.08, pitch=7, thrash=17, step=0.12, tail=7),
		exhausted=dict(crouch=0.12, pitch=-7, neck=-26, head=10, jaw=0.4, heave=0.05),
	)
	M: dict = {}
	LEG_CLASH = True
	EYE_SEGS, LID_SEGS, EYE_UV = 18, 14, (3.4, 2.4)
	LID = dict(open=48, low=-50, close=42, low_close=38, angry=15)  # Squint: a slit from 6 degrees above the pupil's middle to 12 below
	WIDE = 0.25
	IRIS, PUPIL, SLIT = 54, 27, 1.0  # half angles; SLIT under 1: an upright pupil
	TRIS, MAX_TRIS = 5200, 8500
	TEX_RES = 2048  # Roblox takes up to 4096
	MAX_KB = 7168

	# -- set up --
	def __init__(self, voxel_scale=1.0):
		self.memo, self.pieces = {}, []
		self.M = {k: ({**v, **self.M.get(k, {})} if isinstance(v, dict) else self.M.get(k, v)) for k, v in self.M0.items()}
		t = math.radians(self.TILT)
		self.H0 = np.array([0, *self.HEAD_AT], float)
		self.FWD, self.UP = np.array([0, math.cos(t), -math.sin(t)]), np.array([0, math.sin(t), math.cos(t)])
		self.HR = rot_x(-self.TILT)
		self.trunk = Trunk(self.SPINE)
		self.HIP = self.HIND["top"][1]  # hip height: the measure of most movements
		self.CAT = dict(back=dict(top=self.HIND["top"], knee=self.HIND["knee"], joint=self.HIND["ankle"], foot=self.HIND["ball"], ground=self.HIND["ground"]), front=self.FRONT, x=self.HIND["x"])
		self.GAITS = cat_legs.gaits(self.GAIT)
		self.CLIPS = cat_legs.clips(self.GAIT, dict(Z.Animal.CLIPS, **{k: v for k, v in self.CLIPS.items() if k not in self.GAIT}))
		keys = ("BL", "BR") if self.BIPED else ("FL", "FR", "BL", "BR")
		self.LEGS = {k: (f"Leg{k}_Upper", f"Leg{k}_Lower", f"Leg{k}_Hoof") for k in keys}
		super().__init__(voxel_scale)

	def once(self, key, P, fn):
		"""fn(), kept for the next colour."""
		key = (key, len(P), P[:3].tobytes(), P[-3:].tobytes())
		if key not in self.memo:
			self.memo[key] = fn()
		return self.memo[key]

	# -- head coordinates --
	def hp(self, x, a, b):
		return np.array([x, 0, 0]) + self.H0 + a * self.FWD + b * self.UP

	def head_ab(self, P):
		q = np.asarray(P) - self.H0
		return q @ self.FWD, q @ self.UP

	def lip(self, a):
		return monotone([p[0] for p in self.LIP], [p[1] for p in self.LIP], np.clip(a, self.LIP[0][0], self.LIP[-1][0]))

	# -- bones --
	def fore_names(self):
		n = len(self.FORE_CUTS) - 4  # neck bones after the first
		return ["Spine", "Chest", "Neck"] + [f"Neck{i + 2}" for i in range(n)] + ["Head"]

	def bones(self):
		T, H = self.trunk, self.HIND
		B = {"Root": ((0, 0, 0), (0, 0.4 + 0.05 * self.HIP, 0), None)}
		fore = self.fore_names()
		at = [T.point(c) for c in self.FORE_CUTS]
		B["Hips"] = ((0, *H["top"]), at[0], "Root")
		for i, n in enumerate(fore[:-1]):
			B[n] = (at[i], at[i + 1], "Hips" if i == 0 else fore[i - 1])
		B["Head"] = (at[-1], tuple(self.hp(0, self.HEAD_LONG, 0)), fore[-2])
		B["Jaw"] = (tuple(self.hp(0, *self.JAW_AT)), tuple(self.hp(0, self.HEAD_LONG * 0.95, self.lip(np.array([self.HEAD_LONG]))[0] - 0.02)), "Head")
		at = [T.point(c) for c in (*self.TAIL_CUTS, 0)]
		for i in range(len(self.TAIL_CUTS)):
			B[f"Tail{i + 1}"] = (at[i], at[i + 1], "Hips" if i == 0 else f"Tail{i}")
		if self.RIBS:
			m = sum(self.RIBS) / 2
			y, z = T.point(m)[1:]
			w = float(T.radii(np.array([T.length(m)]))[0, 0])
			for s, sx in SIDES.items():
				B["Flank" + s] = ((sx * w * 0.5, y, z), (sx * w, y, z), "Spine")
		if self.BIPED:
			for s, sx in SIDES.items():
				par = "Chest"
				pts = [tuple(np.array(self.ARM[k]) * (sx, 1, 1)) for k in ("top", "joint", "foot", "tip")]
				for n, a, b in zip(("Upper", "Lower", "Hoof"), pts, pts[1:]):
					B[f"LegF{s}_{n}"] = (a, b, par)
					par = f"LegF{s}_{n}"
		for n, v in self.leg_bones().items():
			B[n] = v
		B.update(self.more_bones())
		return B

	def more_bones(self):
		return {}

	def leg_bones(self):
		B = {}
		pairs = [("B", self.HIND, "Hips", (("Upper", "top"), ("Lower", "knee"), ("Hock", "ankle"), ("Hoof", "ball")))]
		if not self.BIPED:
			pairs.insert(0, ("F", self.FRONT, "Chest", (("Shoulder", "blade"), ("Upper", "top"), ("Lower", "joint"), ("Hoof", "foot"))))
		for fb, L, par0, chain in pairs:
			for s, sx in SIDES.items():
				par, x = par0, sx * L["x"]
				pts = [(x, *L[k]) for _, k in chain] + [(x, L["ground"], 0.0)]
				for (n, _), a, b in zip(chain, pts, pts[1:]):
					B[f"Leg{fb}{s}_{n}"] = (a, b, par)
					par = f"Leg{fb}{s}_{n}"
		return B

	# -- weights --
	def axis_w(self, P):
		"""Weights of the trunk, tail to skull, by the place along it."""
		T = self.trunk
		s, v, _, R = T.coords(P)
		names = [f"Tail{i + 1}" for i in range(len(self.TAIL_CUTS))][::-1] + ["Hips"] + self.fore_names()
		cuts = [T.length(c) for c in (*self.TAIL_CUTS[::-1], *self.FORE_CUTS)]
		ends = [0.0, *cuts, T.L[-1] + (cuts[-1] - cuts[-2])]
		past = [np.ones(len(P))]
		for i, c in enumerate(cuts):
			w = 0.48 * min(c - ends[i], ends[i + 2] - c)
			past.append(smoothstep(c - w, c + w, s))
		past.append(np.zeros(len(P)))
		W = {n: past[i] - past[i + 1] for i, n in enumerate(names)}
		if self.RIBS:
			lo, hi = (T.length(c) for c in self.RIBS)
			k = 0.7 * np.sin(np.pi * np.clip((s - lo) / (hi - lo), 0, 1)) ** 2 * smoothstep(0.35, 0.9, np.abs(P[:, 0]) / np.maximum(R[:, 0], 0.01))
			W = {n: w * (1 - k) for n, w in W.items()}
			W["FlankL"], W["FlankR"] = k * (P[:, 0] < 0), k * (P[:, 0] > 0)
		return W

	def limb_w(self, names, pts, soft, own=(-0.15, 0.5)):
		"""Weights along a limb: each point goes with its nearest bone, blended over `soft` studs at the joints (a number, or
		one for each bone). At its root the limb takes over from the trunk between the shares own[0] and own[1] of the first bone."""
		pts = [np.asarray(p, float) for p in pts]
		soft = np.broadcast_to(np.asarray(soft, float), len(names))

		def f(P):
			D = np.stack([_len(P - (a + seg_t(P, a, b)[:, None] * (b - a))) for a, b in zip(pts, pts[1:])], 1)
			W = np.exp(-(D - D.min(1, keepdims=True)) / soft)
			W /= W.sum(1, keepdims=True)
			d = pts[1] - pts[0]
			o = np.maximum(smoothstep(own[0], own[1], ((P - pts[0]) @ d) / (d @ d)), 1 - W[:, 0])
			out = {n: W[:, i] * o for i, n in enumerate(names)}
			for b, w in self.axis_w(P).items():
				out[b] = out.get(b, 0) + w * (1 - o)
			return out
		return f

	def leg_w(self, key, own=(-0.15, 0.55)):
		"""Weights of a leg ("BL", "BR", and with four legs "FL", "FR")."""
		L = self.HIND if key[0] == "B" else self.FRONT
		sx, r = SIDES[key[1]], L["soft"]
		if key[0] == "B":
			names, ks = ("Upper", "Lower", "Hock", "Hoof"), ("top", "knee", "ankle", "ball")
		else:
			names, ks = ("Shoulder", "Upper", "Lower", "Hoof"), ("blade", "top", "joint", "foot")
		g = L["ground"] + L.get("toe", 0.0)
		pts = [(sx * L["x"], *L[k]) for k in ks] + [(sx * L["x"], g, 0.03)]
		return self.limb_w([f"Leg{key}_{n}" for n in names], pts, r, own)

	def arm_w(self, s, own=(-0.2, 0.45)):
		pts = [np.array(self.ARM[k]) * (SIDES[s], 1, 1) for k in ("top", "joint", "foot", "tip")]
		return self.limb_w([f"LegF{s}_{n}" for n in ("Upper", "Lower", "Hoof")], pts, self.ARM["soft"], own)

	def head_w(self, P):
		"""Skull and jaw. In front of the corner of the mouth each point has one of them alone; behind it the cheek gives."""
		a, b = self.head_ab(P)
		c, h = self.LIP[0][0], self.JAW_AT[0]
		far = max(c - h, 0.05)
		g = b - self.lip(a)
		wide = 0.004 + 0.5 * far * smoothstep(c, c - 0.8 * far, a)
		j = smoothstep(wide, -wide, g) * smoothstep(h - 0.35 * far, h + 0.6 * far, a)
		return {"Head": 1 - j, "Jaw": j}

	# -- parts --
	def add(self, name, sdf, k, bones, region, tau=None):
		self.out.append(Part(name, sdf, k, bones, region, tau if tau is not None else max(0.02, 0.5 * k)))

	def parts(self):
		self.out = []
		self.add("trunk", self.trunk, 0, self.axis_w, "torso", 0.05)
		self.shape()
		return self.out

	def shape(self):
		"""The species' parts: self.add(name, distance, blend, weights, region)."""
		raise NotImplementedError

	def head(self, name, c, r, k=0.1, region="head", rot=0.0, pair=False):
		"""An ellipsoid of the head: centre (x, a, b), radii along x, a, b, turned nose up by `rot` degrees. pair: on both sides."""
		R = self.HR @ rot_x(rot)
		for sx in (-1, 1) if pair else (1,):
			self.add(name, ell(self.hp(sx * c[0], c[1], c[2]), r, R), k, self.head_w, region)

	def head_cone(self, name, p, q, r1, r2, k=0.1, region="head", squash=(1, 1), pair=False):
		"""A round cone between two head points; squash: its width and height in shares of its radii."""
		S = np.array([1 / squash[0], 1, 1 / squash[1]])
		for sx in (-1, 1) if pair else (1,):
			def f(P, sx=sx):
				a, b = self.head_ab(P)
				Q = np.stack([P[:, 0], a, b], 1) * S
				return sd_roundcone(Q, np.array((sx * p[0], *p[1:])) * S, np.array((sx * q[0], *q[1:])) * S, r1, r2) * min(squash)
			self.add(name, f, k, self.head_w, region)

	def hind_leg(self, thigh, calf, shin, foot, flat=0.7, k=0.2, lean=0.0):
		"""Both hind legs to the ball of the foot. Radii: thigh (hip, knee), calf (its bulge), shin (knee, ankle), foot (ankle,
		ball). flat: width of the thigh against its depth; lean: how far the thigh's top sits inwards of the leg."""
		H = self.HIND
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * H["x"]
			top, knee, ankle, ball = ((x, *H[n]) for n in ("top", "knee", "ankle", "ball"))
			up = (x - sx * lean, *H["top"])
			self.add("thigh" + s, flat_cone(up, knee, *thigh, flat), k, w, "leg")
			c = np.array(knee) + 0.3 * (np.array(ankle) - knee) + (0, -0.35 * calf, 0)
			tilt = math.degrees(math.atan2(knee[1] - ankle[1], knee[2] - ankle[2]))
			self.add("calf" + s, ell(c, (calf * 0.85, calf, 0.36 * np.linalg.norm(np.array(ankle) - knee)), rot_x(-tilt)), 0.6 * k, w, "leg")
			self.add("shin" + s, cone(knee, ankle, *shin), 0.5 * k, w, "leg")
			self.add("foot" + s, cone(ankle, ball, *foot), 0.4 * k, w, "leg")

	def front_leg(self, shoulder, arm, forearm, flat=0.75, k=0.2):
		"""Both front legs to the wrist. Radii: shoulder (blade, joint), arm (shoulder, elbow), forearm (elbow, wrist)."""
		F = self.FRONT
		for s, sx in SIDES.items():
			w, x = self.leg_w("F" + s, own=(0.0, 1.1)), sx * F["x"]
			blade, top, elbow, wrist = ((x, *F[n]) for n in ("blade", "top", "joint", "foot"))
			self.add("shoulder" + s, flat_cone(blade, top, *shoulder, flat), 1.2 * k, w, "torso")
			self.add("arm" + s, flat_cone(top, elbow, *arm, 0.85), k, w, "leg")
			self.add("forearm" + s, cone(elbow, wrist, *forearm), 0.5 * k, w, "leg")

	def arm_parts(self, upper, lower, k=0.12):
		"""Both arms of a two-legged one to the wrist. Radii: (shoulder, elbow), (elbow, wrist)."""
		for s, sx in SIDES.items():
			w = self.arm_w(s)
			a, b, c = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("top", "joint", "foot"))
			self.add("arm" + s, cone(a, b, *upper), k, w, "arm")
			self.add("forearm" + s, cone(b, c, *lower), 0.4 * k, w, "arm")

	def toes(self, fb, spread, r, k=0.05, claw=None, at=None, pad=None):
		"""Toes of a pair of feet ("B" or "F"): spread = [(degrees outwards, length), ...] from `at` (y, default the ball or
		wrist), each a cone of radii r = (root, tip) flat on the ground. claw: (length, radius) of its claw or None.
		pad: radii of a pad under them."""
		L = self.HIND if fb == "B" else self.FRONT
		y0 = L["ball" if fb == "B" else "foot"][0] if at is None else at
		for s, sx in SIDES.items():
			w, x = self.leg_w(fb + s), sx * L["x"]
			if pad:
				self.add("pad" + fb + s, ell((x, y0, pad[2] * 0.85), pad), k * 1.5, w, "foot")
			for i, (deg, long) in enumerate(spread):
				d = np.array([sx * math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0.0])
				a, b = np.array([x, y0, r[0] * 0.95]), np.array([x, y0, r[1] * 0.9]) + d * long
				self.add(f"toe{fb}{s}{i}", cone(a, b, *r), k, w, "foot", 0.02)
				if claw:
					self.claw(f"claw{fb}{s}{i}", b + d * r[1] * 0.4 + (0, 0, r[1] * 0.15), d + (0, 0, 0.12), claw[0], claw[1], f"Leg{fb}{s}_Hoof")

	# -- pieces --
	def piece(self, name, V, F, bone, paint, uv=1.0, base=None):
		"""A little mesh of its own. bone: a bone's name or {bone: share}; paint(P, N, C) gives its colours; base: a point at its
		root (the check for pieces that cut into the body leaves out what is near it)."""
		V = np.asarray(V, float)
		vol = sum(float(V[f[0]] @ np.cross(V[f[i]], V[f[i + 1]])) for f in F for i in range(1, len(f) - 1))
		F = [tuple(f) if vol > 0 else tuple(f)[::-1] for f in F]
		self.pieces.append(dict(name=name, V=V, F=F, w={bone: 1.0} if isinstance(bone, str) else bone, paint=paint, uv=uv, base=base))

	def spike(self, name, pts, rad, bone, paint, n=8, flat=None, uv=1.0):
		"""A horn, spike, claw or tooth: rings of n points round a smooth curve through pts, closed at the root, a point at the
		tip. flat: (direction, share) squeezes it that way."""
		pts = np.asarray(pts, float)
		V, F = [], []
		m = len(pts)
		T = np.gradient(pts, axis=0)
		side = np.cross(unit(T[0]), (0.31, 0.2, 0.93) if abs(unit(T[0])[2]) < 0.9 else (0, 1, 0))
		for i in range(m - 1):
			t = unit(T[i])
			side = unit(side - (side @ t) * t)
			up = np.cross(t, side)
			for j in range(n):
				q = TAU * j / n
				o = rad[i] * (math.cos(q) * side + math.sin(q) * up)
				if flat is not None:
					d = unit(flat[0])
					o = o - (1 - flat[1]) * (o @ d) * d
				V.append(pts[i] + o)
		V.append(pts[-1])
		for i in range(m - 2):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [((m - 2) * n + j, (m - 2) * n + (j + 1) % n, len(V) - 1) for j in range(n)]
		F.append(tuple(range(n - 1, -1, -1)))
		self.piece(name, V, F, bone, paint, uv, pts[0])

	def claw(self, name, at, out, long, r, bone, droop=0.45, n=6):
		"""A curved claw from `at` along `out`, its point bent down."""
		out, at = unit(out), np.asarray(at, float)
		pts = [at + out * long * t + np.array([0, 0, -droop * long * t * t]) for t in (-0.15, 0.3, 0.68, 1.0)]
		for p in pts:
			p[2] = max(p[2], 0.012)
		tip, base = pts[-1], pts[0]

		def paint(P, N, C):
			t = seg_t(P, base, tip)
			c = mix(np.tile(C["claw"] * 0.8, (len(P), 1)), np.minimum(C["claw"] * 1.35, 1), smoothstep(0.1, 0.9, t))
			return c * (0.85 + 0.3 * smoothstep(0, 0.9, N[:, 2]))[:, None]
		self.spike(name, pts, (r, r * 0.92, r * 0.55), bone, paint, n)

	def extras(self):
		"""Pieces that need the finished mouth (teeth, tongue) or don't belong to a part. Called while the mesh is built."""

	# -- mouth --
	def rim_at(self, q, sx):
		"""A point on the lip line (q: 0 at the corner, 1 at the middle of the snout) and the way inwards."""
		R = self.rim
		half = np.concatenate([[0], np.cumsum(_len(np.diff(R, axis=0)))])
		mid = np.interp(0, R[:, 0], half) if R[0, 0] < R[-1, 0] else half[-1] / 2
		s = q * mid if sx < 0 else half[-1] - q * (half[-1] - mid)
		p = np.array([np.interp(s, half, R[:, k]) for k in range(3)])
		e = 0.02 * half[-1]
		t = np.array([np.interp(s + e, half, R[:, k]) - np.interp(s - e, half, R[:, k]) for k in range(3)])
		into = unit(np.cross(self.UP, unit(t)))
		c = self.hp(0, self.LIP[0][0], 0)
		return p, into if into @ (c - p) > 0 or abs(p[0]) < 1e-6 else -into

	def teeth(self, upper, places, high, r, inset=0.05, lean=0.15, n=6, flat=None):
		"""Teeth along the lips: places = [q, ...] as in rim_at; high, r: numbers, or functions of q. Shut, the upper ones
		stand in the lower jaw's hollow behind its lip, out of sight."""
		num = lambda v, q: v(q) if callable(v) else v
		up = -1.0 if upper else 1.0
		back = -self.FWD

		def paint(P, N, C):
			a, b = self.head_ab(P)
			t = np.clip(up * (b - self.lip(a)) / max(num(high, 0.5), 1e-3), -0.5, 1)
			return mix(np.tile(rgb(196, 170, 122), (len(P), 1)), rgb(240, 230, 204), smoothstep(-0.2, 0.5, t))
		for q in places:
			for sx in (-1, 1):
				p, into = self.rim_at(q, sx)
				h, w = num(high, q), num(r, q)
				root = p + into * inset - self.UP * up * 0.25 * h
				pts = [root + self.UP * up * h * 1.25 * t + back * lean * h * t * t for t in (0, 0.4, 0.75, 1)]
				self.spike(f"tooth{'U' if upper else 'L'}", pts, (w, w * 0.95, w * 0.6), "Head" if upper else "Jaw", paint, n, flat, uv=0.8)

	def tongue(self, a0, a1, wide, thick=0.25, sink=0.55, n=8):
		"""A flat tongue on the floor of the mouth, from a0 to a1."""
		V, F = [], []
		rings = 6
		for i in range(rings):
			t = i / (rings - 1)
			a = a0 + (a1 - a0) * t
			w = wide * (0.85 + 0.3 * math.sin(math.pi * t)) * (1 if i < rings - 1 else 0.55)
			b = float(self.lip(np.array([a]))[0]) - self.MOUTH_DEPTH[1] * sink
			V += [self.hp(w * math.cos(TAU * j / n), a, b + thick * wide * math.sin(TAU * j / n)) for j in range(n)]
		for i in range(rings - 1):
			F += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
		F += [tuple(range(n - 1, -1, -1)), tuple((rings - 1) * n + j for j in range(n))]

		def paint(P, N, C):
			a, _ = self.head_ab(P)
			c = mix(rgb(150, 66, 76), C.get("tongue", rgb(206, 112, 116)), smoothstep(a0, a0 + 0.6 * (a1 - a0), a))
			return c * (0.85 + 0.2 * smoothstep(0, 1, N @ self.UP))[:, None]
		self.piece("tongue", V, F, "Jaw", paint, 1.0)

	def cut_mouth(self, V, F):
		"""Cuts the skin along the lip line and lines the hollow behind it. Returns the new vertices and faces, with
		self.fixed = {vertex: weights} for the lips and the lining, and the number of skin vertices."""
		corner = self.LIP[0][0]
		V = [np.array(v, float) for v in V]
		A = np.array(V)
		a, b = self.head_ab(A)
		g = b - self.lip(a)
		front = a > corner
		snap = front & (np.abs(g) < 0.12 * self.h)
		for i in np.nonzero(snap)[0]:
			V[i] = V[i] - g[i] * self.UP
		g = np.where(snap, 0.0, g)
		g, front = list(g), list(front)
		new, out = {}, []

		def cut(i, j):
			if g[i] * g[j] >= 0 or not (front[i] and front[j]):
				return None
			key = (min(i, j), max(i, j))
			if key not in new:
				p = V[i] + (V[j] - V[i]) * g[i] / (g[i] - g[j])
				pa, pb = self.head_ab(p[None])
				new[key] = len(V)
				V.append(p - (pb - self.lip(pa))[0] * self.UP)
				g.append(0.0)
				front.append(True)
			return new[key]
		for f in F:
			loop, cuts = [], []
			for k in range(len(f)):
				loop.append(f[k])
				c = cut(f[k], f[(k + 1) % len(f)])
				if c is not None:
					cuts.append(len(loop))
					loop.append(c)
			if not cuts:
				out.append(tuple(f))
				continue
			loop = loop[cuts[0]:] + loop[:cuts[0]]
			if len(cuts) == 2:
				k = cuts[1] - cuts[0]
				for part in (loop[:k + 1], loop[k:] + loop[:1]):
					out += [(part[0], part[i], part[i + 1]) for i in range(1, len(part) - 1)]
			else:
				out += [(loop[0], loop[i], loop[i + 1]) for i in range(1, len(loop) - 1)]
		lower = [sum(g[i] for i in f) < 0 for f in out]
		sides = defaultdict(set)
		for f, low in zip(out, lower):
			for i, j in zip(f, f[1:] + f[:1]):
				if g[i] == 0 and g[j] == 0 and front[i] and front[j]:
					sides[(min(i, j), max(i, j))].add(low)
		near = defaultdict(list)
		for (i, j), s in sides.items():
			if len(s) == 2:
				near[i].append(j)
				near[j].append(i)
		paths, seen = [], set()
		for start in [i for i, n in near.items() if len(n) == 1]:
			if start in seen:
				continue
			path, last = [start], None
			while True:
				step = [j for j in near[path[-1]] if j != last and j not in path]
				if not step:
					break
				last = path[-1]
				path.append(step[0])
			seen.update(path)
			paths.append(path)
		assert paths, "the lip line does not cut the skin: check LIP"
		path = max(paths, key=len)
		if V[path[0]][0] > V[path[-1]][0]:
			path = path[::-1]
		assert V[path[0]][0] < 0 < V[path[-1]][0], "the lip line is broken: it must run from cheek to cheek round the snout, clear of everything else"
		if len(paths) > 1:
			print(f"mouth: {len(paths) - 1} loose bits of lip line left shut")
		self.rim = np.array([V[i] for i in path])
		twin = {}
		used = [{i for f, low in zip(out, lower) if low == want for i in f} for want in (False, True)]
		for i in sorted(used[0] & used[1] - {path[0], path[-1]}):
			if front[i]:
				twin[i] = len(V)
				V.append(V[i].copy())
		out = [tuple(twin.get(i, i) for i in f) if low else f for f, low in zip(out, lower)]
		skin = len(V)

		def held(q, low, off=0.0):
			"""Right at the corner of the mouth the lips hold together, so they open as a wedge and the cheek gives a little."""
			u = float(smoothstep(0.0, self.CHEEK * (self.HEAD_LONG - corner), q - corner))
			w = 0.5 * (1 - u) * math.exp(-(off / (0.12 * self.HEAD_LONG)) ** 2)
			return {"Jaw" if low else "Head": 1 - w, "Head" if low else "Jaw": w} if w > 0.01 else {"Jaw" if low else "Head": 1.0}
		self.fixed = {}
		for low in (False, True):
			for i in used[low] - (used[0] if low else set()):
				if front[i] and self.in_face(V[i][None])[0]:
					self.fixed[i] = held(float(self.head_ab(V[i][None])[0][0]), low, g[i])
		self.fixed.update({j: held(float(self.head_ab(V[i][None])[0][0]), True) for i, j in twin.items()})
		self.fixed.update({path[0]: {"Head": 0.5, "Jaw": 0.5}, path[-1]: {"Head": 0.5, "Jaw": 0.5}})
		# The lining: rings from the lips inwards to the middle, up to the palate and down to the floor.
		ra, _ = self.head_ab(self.rim)
		tip = ra.max() - self.MOUTH_INSET
		rows = {}
		for low, sign, depth in ((False, 1.0, self.MOUTH_DEPTH[0]), (True, -1.0, self.MOUTH_DEPTH[1])):
			lips = [twin.get(i, i) if low else i for i in path]
			rows[low] = [[len(V) + k for k in range(len(lips))]]  # points of its own, or the lips would be shaded as if they rolled inwards
			for i in lips:
				self.fixed[len(V)] = dict(self.fixed[i])
				V.append(V[i].copy())
			for f, rise in ((0.14, 0.06), (0.36, 0.7), (0.66, 1.0), (1.0, 1.0)):
				row = []
				for p, pa in zip(self.rim, ra):
					q = pa + (min(pa, tip) - pa) * min(1.0, 1.6 * f)
					row.append(len(V))
					V.append(self.hp(p[0] * (1 - f), q, float(self.lip(np.array([q]))[0]) + sign * depth * rise))
					self.fixed[row[-1]] = held(pa, low)
				rows[low].append(row)

		def quad(q, to):
			P = [V[i] for i in q]
			n = np.cross(P[2] - P[0], P[3] - P[1])
			out.append(tuple(q) if n @ (to - sum(P) / 4) > 0 else tuple(q[::-1]))
		for low, R in rows.items():
			for r0, r1 in zip(R, R[1:]):
				for i in range(len(path) - 1):
					q = [r0[i], r0[i + 1], r1[i + 1], r1[i]]
					m = sum(V[k] for k in q) / 4
					ma = float(self.head_ab(m[None])[0][0])
					quad(q, self.hp(0, min(ma, tip) - 0.02, float(self.lip(np.array([ma]))[0])))
		for e in (0, -1):  # the back wall, between the palate and the floor
			for j in range(len(rows[False]) - 1):
				q = [rows[False][j][e], rows[False][j + 1][e], rows[True][j + 1][e], rows[True][j][e]]
				q = [k for i, k in enumerate(q) if k not in q[:i]]
				to = self.hp(0, corner + 1.0, float(self.lip(np.array([corner]))[0]))
				P = [V[i] for i in q]
				n = np.cross(P[1] - P[0], P[2] - P[0])
				out.append(tuple(q) if n @ (to - P[0]) > 0 else tuple(q[::-1]))
		return V, [f for f in out if len(set(f)) == len(f)], skin

	def body_mesh(self):
		"""zone6_common.py's body with eyes and lids, but the face, and what detail() names, keeps more of its triangles."""
		verts, quads = Z.surface_nets(self.sdf, self.LO, self.HI, self.h)
		verts = Z.laplacian_smooth(verts, quads)
		verts[:, 2] = np.maximum(verts[:, 2], 0.0)
		me = bpy.data.meshes.new("Raw")
		me.from_pydata(verts.tolist(), [], quads.tolist())
		me.validate()
		ob = bpy.data.objects.new("Raw", me)
		bpy.context.scene.collection.objects.link(ob)
		w = self.detail(np.array([v.co[:] for v in me.vertices]))
		g = ob.vertex_groups.new(name="give")
		for lv in np.unique(np.round(w, 2)):
			g.add(np.nonzero(np.round(w, 2) == lv)[0].tolist(), float(lv), "REPLACE")
		mod = ob.modifiers.new("Decimate", "DECIMATE")
		mod.ratio = self.TRIS / (len(me.polygons) * 2)
		mod.use_symmetry, mod.symmetry_axis = self.symmetric, "X"
		mod.use_collapse_triangulate = True
		mod.vertex_group, mod.vertex_group_factor = "give", 1.0
		me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
		# Thinning out can leave a point sticking out of a tight curve, such as the chin: back onto the surface with it.
		tree = BVHTree.FromPolygons(verts.tolist(), quads.tolist())
		on = [tree.find_nearest(v.co)[0] for v in me2.vertices]
		V = [(p.x, p.y, max(p.z, 0.0)) for p in on]
		F = [tuple(p.vertices) for p in me2.polygons]
		bpy.data.objects.remove(ob)
		kind, side = [Z.BODY] * len(V), [""] * len(V)
		for s, e in self.eyes.items():
			ev, ef, ek = self.eye_mesh(e)
			n = len(V)
			V += [tuple(float(x) for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			kind += ek
			side += [s] * len(ev)
		self.kind, self.side = np.array(kind), np.array(side)
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V, [], F)
		me.validate()
		ob = bpy.data.objects.new("Body", me)
		bpy.context.scene.collection.objects.link(ob)
		return ob

	def detail(self, P):
		"""1 where the mesh may be thinned out as usual, less where it should keep its triangles."""
		d = _len(P - self.hp(0, self.HEAD_LONG * 0.6, 0)) / self.HEAD_LONG
		return self.FACE_DETAIL + (1 - self.FACE_DETAIL) * smoothstep(0.55, 0.85, d)

	def build_mesh(self):
		ob = self.body_mesh()
		me = ob.data
		V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
		body = [f for f in F if self.kind[f[0]] == Z.BODY]
		rest = [f for f in F if self.kind[f[0]] != Z.BODY]
		n0 = len(V)
		V, body, skin = self.cut_mouth(V, body)
		F = body + rest
		kind = list(self.kind) + [Z.BODY] * (skin - n0) + [MOUTH] * (len(V) - skin)
		self.mouth_faces = {tuple(sorted(f)) for f in body if any(i >= skin for i in f)}
		self.extras()
		for k, p in enumerate(self.pieces):
			at = len(V)
			V += list(p["V"])
			F += [tuple(at + i for i in f) for f in p["F"]]
			kind += [PIECE + k] * len(p["V"])
			self.fixed.update((at + i, p["w"]) for i in range(len(p["V"])))
		new = bpy.data.meshes.new("Body2")
		new.from_pydata([tuple(float(x) for x in v) for v in V], [], F)
		new.validate()
		new.shade_smooth()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		self.kind = np.array(kind)
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		return ob

	def skin(self, ob, arm):
		with np.errstate(invalid="ignore", divide="ignore"):
			super().skin(ob, arm)
		for i, w in self.fixed.items():
			for g in ob.vertex_groups:
				if g.name not in w:
					g.remove([i])
			for n, v in w.items():
				ob.vertex_groups[n].add([i], v, "REPLACE")

	def in_face(self, P):
		"""The part of the skin in front of the corner of the mouth that belongs to the face (not a chest under a low head)."""
		q = P - self.hp(0, self.HEAD_LONG * 0.6, 0)
		return _len(q) < self.HEAD_LONG * 0.75

	def unwrap(self, ob):
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.008, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		for poly in me.polygons:
			k = max(self.kind[i] for i in poly.vertices)
			s = self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k in (Z.LID_UP, Z.LID_LOW) else 0.8 if k == MOUTH else \
				self.pieces[k - PIECE]["uv"] if k >= PIECE else self.uv_scale(np.array(poly.center[:]))
			if s != 1:
				for li in poly.loop_indices:
					uv[li].uv = uv[li].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	def rasterize(self, ob, res):
		me = ob.data
		me.calc_loop_triangles()
		uv = me.uv_layers.active.data
		skin = [t for t in me.loop_triangles if max(self.kind[i] for i in t.vertices) == Z.BODY]
		flat = lambda t: abs((uv[t.loops[1]].uv - uv[t.loops[0]].uv).cross(uv[t.loops[2]].uv - uv[t.loops[0]].uv)) / 2
		fine = np.array([(t.area, flat(t)) for t in skin])
		every = sum(flat(t) for t in me.loop_triangles)
		sharp = np.median(np.sqrt(fine[:, 1] / np.maximum(fine[:, 0], 1e-9))) * res
		print(f"texture: {sharp:.0f} texels a stud, {sharp * self.SCALE:.1f} a scale, {every:.0%} of it used", flush=True)
		return super().rasterize(ob, res)

	def uv_scale(self, c):
		"""Twice the detail on the face."""
		return 2.0 if np.linalg.norm(c - self.hp(0, self.HEAD_LONG * 0.55, 0)) < self.HEAD_LONG * 0.7 else 1.0

	# -- the surface --
	def sdf(self, P):
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.25)[0]
		if not len(m):
			return d
		Q, v = P[m], d[m]
		if self.FOLDS:
			groove, bulge = self.fold_field(Q)
			v = v + groove - 0.5 * bulge
		if self.NOSTRILS:
			v = v + self.NOSTRILS[4] * 0.7 * smoothstep(1.15, 0.5, self.nostril(Q))
		d[m] = v
		return np.maximum(d, -P[:, 2])

	def nostril(self, P):
		"""Under 1 inside a nostril."""
		x, a0, b0, ra, rb, turn = self.NOSTRILS
		a, b = self.head_ab(P)
		c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
		u, v = (a - a0) * c + (b - b0) * s, (b - b0) * c - (a - a0) * s
		return np.where(np.abs(np.abs(P[:, 0]) - x) < max(x, ra) * 1.2, np.hypot(u / ra, v / rb), 9.0)

	def fold_field(self, P):
		"""(groove, bulge) of the skin folds, in studs; they fade out at their ends."""
		groove, bulge = np.zeros(len(P)), np.zeros(len(P))
		q = P[:, 1:]
		for pts, depth, width, side in self.FOLDS:
			pts = np.array(pts, float)
			m = np.nonzero(np.all((q > pts.min(0) - 5 * width) & (q < pts.max(0) + 5 * width), 1) & (np.abs(P[:, 0]) > self.FOLD_X * 0.5))[0]
			if not len(m):
				continue
			n = 12
			C = smooth_path(pts, n + 1)
			best, sign, along = np.full(len(m), 9.0), np.ones(len(m)), np.zeros(len(m))
			for j in range(n):
				ba, pa = C[j + 1] - C[j], q[m] - C[j]
				t = seg_t(q[m], C[j], C[j + 1])
				d = _len(pa - t[:, None] * ba)
				w = d < best
				best[w], along[w] = d[w], (j + t[w]) / n
				sign[w] = np.sign(ba[1] * pa[w, 0] - ba[0] * pa[w, 1])
			fade = np.sin(np.pi * np.clip(along, 0, 1)) ** 0.9 * smoothstep(0.5 * self.FOLD_X, 2 * self.FOLD_X, np.abs(P[m, 0])) * depth
			groove[m] = np.maximum(groove[m], fade * np.exp(-(best / width) ** 2))
			s = best * sign * -side
			bulge[m] = np.maximum(bulge[m], fade * np.exp(-((s - 2.1 * width) / (1.5 * width)) ** 2))
		return groove, bulge

	# -- paint --
	def pattern(self, P, N, region, C):
		"""The species' own colours (n, 3), before folds, wrinkles and shade. self.along(P) helps to place stripes."""
		return self.counter(P, N, region, C)

	def along(self, P):
		"""(share of the way from tail tip to skull, height over the spine line in shares of the body there: 1 top, -1 belly)."""
		def f():
			s, v, _, R = self.trunk.coords(P)
			return s / self.trunk.L[-1], v / np.maximum(np.where(v > 0, R[:, 1], R[:, 2]), 0.01)
		return self.once("along", P, f)

	def counter(self, P, N, region, C):
		"""Darker above, pale below, with soft clouds: C["hide"], C["back"], C["belly"]."""
		_, h = self.along(P)
		wob = self.once("wob", P, lambda: fbm(P, 2.2 / self.HIP * 2, 3, 1) - 0.5)
		wild = self.once("wild", P, lambda: fbm(P, 5.5 / self.HIP * 2, 3, 2) - 0.5)
		trunk = np.isin(region, ["torso", "head", "jaw"])
		col = np.tile(C["hide"], (len(P), 1))
		col = mix(col, C["back"], np.where(trunk, smoothstep(0.0, 0.85, h + 0.9 * wob + 0.4 * wild), 0.45 * smoothstep(-0.2, 0.8, N[:, 2])))
		low = np.where(trunk, smoothstep(-0.15, -0.85, h + 0.7 * wob + 0.3 * wild), 0.55 * smoothstep(0.3, -0.9, N[:, 0] * np.sign(P[:, 0])))
		col = mix(col, C["belly"], low)
		return col * (1 + 0.16 * wob + 0.12 * wild)[:, None]

	def lie(self, P, region):
		"""(U, A, share): length along the part of the body a point lies on, the way that part runs, and how wrinkled it is.
		Wrinkles lie across it. Trunk and limbs pass over into each other."""
		s, h = self.along(P)
		T = self.trunk
		q = s * T.L[-1]
		U = q.copy()
		A = np.stack([np.zeros(len(P)), np.interp(q, T.L, T.T[:, 0]), np.interp(q, T.L, T.T[:, 1])], 1)
		neck, hips = T.length(self.FORE_CUTS[2]), T.length(self.FORE_CUTS[0])
		share = 0.42 + 0.58 * smoothstep(neck - 0.12 * T.L[-1], neck + 0.02 * T.L[-1], q) + 0.3 * smoothstep(hips, hips - 0.12 * T.L[-1], q)
		off = T(P)
		limbs = [[(self.HIND["x"], *self.HIND[n]) for n in ("top", "knee", "ankle", "ball")]]
		if self.BIPED:
			limbs.append([self.ARM[n] for n in ("top", "joint", "foot", "tip")])
		else:
			limbs.append([(self.FRONT["x"], *self.FRONT[n]) for n in ("blade", "top", "joint", "foot")])
		Q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
		best, at, way = np.full(len(P), 9e9), np.zeros(len(P)), np.zeros((len(P), 3))
		for pts in limbs:
			pts, gone = np.array(pts, float), 0.0
			for a, b in zip(pts, pts[1:]):
				t = seg_t(Q, a, b)
				d = _len(Q - a - t[:, None] * (b - a))
				m = d < best
				long = np.linalg.norm(b - a)
				best[m], at[m], way[m] = d[m], (gone + t * long)[m], (b - a) / long
				gone += long
		way[:, 0] *= np.sign(P[:, 0])
		limb = smoothstep(0.0, 0.07 * self.HIP, off - 0.02 * self.HIP) * ~np.isin(region, ["head", "jaw", "beak", "frill"])
		# The two lengths can't be mixed where they meet: there the wrinkles fade out instead.
		on = limb > 0.5
		U[on], A[on] = at[on] + 40, way[on]
		share = np.where(on, 0.75, share) * smoothstep(0.0, 0.9, np.abs(2 * limb - 1))
		face = np.isin(region, ["head", "jaw", "beak", "frill"])
		return U, A, np.where(face, 0.12, share)

	def scales(self, P, region):
		"""Size of a scale at each point, in studs: SCALE on the body, smaller on face, throat, hands and feet."""
		k = np.where(np.isin(region, ["head", "jaw", "beak"]), 0.62, np.where(np.isin(region, ["foot", "arm", "hand"]), 0.8, 1.0))
		return self.SCALE * k

	def hide(self, P, N, region, C, col):
		"""The reptile hide of dino_skin.py laid over the pattern: scales, wrinkles, creases and folds, lit from above."""
		def f():
			U, A, share = self.lie(P, region)
			return dino_skin.hide(P, N, U, A, self.scales(P, region), self.WRINKLES * share, np.full(len(P), self.RINGS / self.HIP))
		shade, seam, tone, ring, crease = self.once("scales", P, f)
		smooth = self.smooth_skin(P, region)
		cloud = self.once("cloud", P, lambda: fbm(P, 3.4 / self.HIP * 2, 4, 21) - 0.5)
		dust = self.once("dust", P, lambda: smoothstep(0.42, 0.72, fbm(P, 1.5 / self.HIP * 2, 5, 33)))
		# Weathered: no large patch of one flat colour, tops rubbed paler and warmer, every low place darker.
		col = col * (1 + 0.42 * cloud * smooth)[:, None]
		col = mix(col, col * np.array([1.2, 1.1, 0.96]), 0.55 * dust * smooth)
		col = col * (1 + smooth * (0.2 * (tone - 0.5) + self.EMBOSS * np.clip(shade, -1, 1)))[:, None]
		low = np.clip(0.3 * seam + 0.46 * np.clip(ring, 0, 1) + 0.18 * crease, 0, 0.75) * smooth
		col = mix(col, mix(col * 0.42, C["dark"], 0.35), low)
		if self.FOLDS:
			groove, bulge = self.once("folds", P, lambda: self.fold_field(P))
			deep = max(f[1] for f in self.FOLDS)
			col = mix(col, C["dark"], 0.55 * np.clip(groove / deep, 0, 1) ** 1.4)
			col = col * (1 + 0.12 * np.clip(bulge / deep, 0, 1))[:, None]
		return np.clip(col, 0, 1)

	def smooth_skin(self, P, region):
		"""How much of the net and the wrinkles shows, 0..1 (0 on a beak, for instance)."""
		return np.ones(len(P))

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		a, b = self.head_ab(P)
		col = self.hide(P, N, region, C, self.pattern(P, N, region, C))
		face = np.isin(region, ["head", "jaw", "beak"]) & self.in_face(P)
		if self.NOSTRILS:
			col = mix(col, C["dark"] * 0.4, 0.92 * smoothstep(1.0, 0.6, self.nostril(P)) * face)
		gap = np.abs(b - self.lip(a))
		w = 0.0055 * self.HEAD_LONG + 0.003
		col = mix(col, C["dark"] * 0.6, 0.8 * smoothstep(2.2 * w, 0.5 * w, gap) * smoothstep(self.LIP[0][0] - 0.02 * self.HEAD_LONG, self.LIP[0][0] + 0.03 * self.HEAD_LONG, a) * face)
		for e in self.eyes.values():
			d = _len(P - e["c"]) / e["r"]
			col = mix(col, C["dark"], 0.6 * smoothstep(1.45, 1.1, d) * face)
			col = mix(col, C.get("rim", C["lid"]), 0.35 * smoothstep(2.1, 1.7, d) * smoothstep(1.3, 1.6, d) * face)
		nz = N[:, 2]
		occ = self.once("occ", P, lambda: self.occlusion(P, N, reach=tuple(self.HIP * k for k in (0.012, 0.03, 0.07))))
		shade = 0.94 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		return np.clip(col * (shade * (1 - 0.42 * smoothstep(0.12, 0.85, occ)))[:, None], 0, 1)

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=self.PUPIL, ring=self.IRIS, slit=self.SLIT, **({"inner": C["inner"]} if "inner" in C else {}))

	def paint_all(self, raster, variant):
		"""The skin, then the lids in their own colour, the lining of the mouth and the pieces."""
		img = super().paint_all(raster, variant)
		P, N, M, K, S = raster
		C = self.COATS[variant]
		for e in self.eyes.values():
			lid = M & ((K == Z.LID_UP) | (K == Z.LID_LOW)) & (S == e["sx"])
			q = P[lid] - e["c"]
			lon = np.degrees(np.arctan2(q @ e["u"], q @ e["f"]))
			up = K[lid] == Z.LID_UP
			edge = np.where(up, lon - self.LID["open"], self.LID["low"] - lon)
			edge = np.where(edge < -40, edge + 360, edge)
			c = np.tile(np.asarray(C["lid"], float), (len(edge), 1)) * (1 - 0.16 * smoothstep(10, 60, edge))[:, None]
			c = mix(c, c * 0.8, smoothstep(5, 1, np.abs(edge - 24)))
			img[lid] = np.clip(mix(c, rgb(24, 18, 18), 0.9 * smoothstep(7, 4, edge)), 0, 1)
		m = M & (K == MOUTH)
		if m.any():
			a, b = self.head_ab(P[m])
			g = np.abs(b - self.lip(a))
			c0, c1 = self.LIP[0][0], self.LIP[-1][0]
			flesh = mix(rgb(84, 30, 38), C.get("flesh", rgb(196, 104, 106)), smoothstep(c0 + 0.02, c0 + 0.6 * (c1 - c0), a))
			img[m] = mix(flesh, C["dark"] * 0.5, 0.75 * smoothstep(0.02 * self.HEAD_LONG, 0.004, g))
		for k, p in enumerate(self.pieces):
			m = M & (K == PIECE + k)
			if m.any():
				img[m] = np.clip(p["paint"](P[m], N[m], C), 0, 1)
		return Z.dilate(np.where(M[..., None], img, 0), M)

	# -- legs: cat_legs.py's, with angles from the standing pose --
	def limb(self, leg):
		fresh = "D0" not in leg
		super().limb(leg)
		if fresh:
			L = self.rig.length
			if leg["front"]:
				c = (L[leg["up"]] ** 2 + L[leg["lo"]] ** 2 - leg["D0"] ** 2) / (2 * L[leg["up"]] * L[leg["lo"]])
				leg["elbow0"] = math.degrees(math.acos(max(-1, min(1, c))))
			else:
				leg["fold"] = cat_legs.third(L[leg["up"]], L[leg["lo"]], self.KNEE_MIN)
				leg["least"] = self.folded(*(L[leg[n]] for n in ("up", "lo", "hk")))
		return leg

	def folded(self, a, b, c):
		"""Hip to ball of the foot with knee and ankle folded as far as they may be."""
		k, h = math.radians(self.KNEE_MIN + 4), math.radians(self.ANKLE_MIN + 4)
		p = np.array([0.0, -a])
		turn = lambda v, q: np.array([v[0] * math.cos(q) - v[1] * math.sin(q), v[0] * math.sin(q) + v[1] * math.cos(q)])
		shin = turn(-p / a, -k)
		foot = turn(-shin, h)
		return float(np.linalg.norm(p + b * shin + c * foot))

	def gait_target(self, clip, g, leg, t, P):
		self.limb(leg)
		F, th = super().gait_target(clip, g, leg, t, P)
		if leg["front"]:
			e, load = leg["hold"]
			leg["hold"] = max(60.0, min(cat_legs.ELBOW_MAX, leg["elbow0"] + e)), load
		else:
			leg["pair"] += leg["pair0"]
			# In the swing the leg folds only so far: a foot that would come too near the hip is pushed down.
			S = self.rig.frame0(P, leg["up"]).translation
			v = F - S
			if v.length < leg["least"]:
				F = F + v.normalized() * (leg["least"] - v.length)
		return F, th

	def hip_drop(self, clip):
		"""For each frame of a gait, how far the body has to sink for the hind feet to reach the ground."""
		key = ("drop", clip)
		if key not in self.memo:
			n, out = self.CLIPS[clip], []
			for f in range(n):
				P = self.rig.fk({b: self.rig.basis(b, R, tr) for b, (R, tr) in self.body(clip, f / n, f).items()})
				need = 0.0
				for leg in self.legs.values():
					if leg["front"]:
						continue
					F, _ = self.gait_target(clip, self.GAITS[clip], leg, f / n, P)
					S = self.rig.frame0(P, leg["up"]).translation
					r, h = self.limb(leg)["max"] * 0.993, math.hypot(F.x - S.x, F.y - S.y)
					need = max(need, S.z - F.z - math.sqrt(max(r * r - h * h, 0.0)))
				out.append(need)
			d = np.array(out)
			d = np.maximum(d, np.maximum(np.roll(d, 1), np.roll(d, -1)))
			for _ in range(3):
				d = 0.25 * np.roll(d, 1) + 0.5 * d + 0.25 * np.roll(d, -1)
			self.memo[key] = np.maximum(d, out)
			print(f"{clip}: the hips sink {d.min():.2f} to {d.max():.2f} for the feet to reach", flush=True)
		return self.memo[key]

	def body_basis(self, clip, t):
		"""The body's pose: low enough for the feet in a gait, and with the tail bent up where it would enter the ground."""
		basis = super().body_basis(clip, t)
		if clip in self.GAITS:
			d = self.hip_drop(clip)
			x = (t % 1.0) * len(d)
			i = int(x) % len(d)
			drop = d[i] + (d[(i + 1) % len(d)] - d[i]) * (x - int(x))
			M = basis.get("Hips", Matrix.Identity(4)).copy()
			M.translation += self.rig.rest["Hips"].to_3x3().inverted() @ Vector((0, 0, -drop))
			basis["Hips"] = M
		P = self.rig.fk(basis)
		n = len(self.TAIL_CUTS)
		low = self.trunk.radii(np.array([self.trunk.length(c) for c in (*self.TAIL_CUTS[1:], 0)]))[:, 2] + 0.02 * self.HIP
		for i in range(n):
			b = f"Tail{i + 1}"
			F0 = self.rig.frame0(P, b)
			M = F0 @ basis.get(b, Matrix.Identity(4))
			L = self.rig.length[b]
			d = M @ Vector((0, L, 0)) - M.translation
			if M.translation.z + d.z < low[i]:
				flat = math.hypot(d.x, d.y)
				up = math.asin(max(-0.95, min(0.95, (low[i] - M.translation.z) / L)))
				side = d.cross(Vector((0, 0, 1))).normalized()
				M3 = Matrix.Rotation(up - math.atan2(d.z, flat), 3, side) @ M.to_3x3()
				basis[b] = (F0.to_3x3().inverted() @ M3).to_4x4()
				M = Matrix.Translation(M.translation) @ M3.to_4x4()
			P[b] = M
		return basis

	# -- clips --
	def body(self, clip, t, f):
		A, T = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: Vector((0, 0, 0)))
		if clip in self.GAITS:
			self.stride(A, T, clip, t)
		else:
			getattr(self, "m_" + clip.lower())(A, T, t, f)
		self.act(A, T, clip, t, f)
		if "Jaw" in A:
			A["Jaw"][0] = max(-self.GAPE, min(0.0, A["Jaw"][0]))
		return {n: (Rz(A[n][1]) @ Ry(A[n][2]) @ Rx(A[n][0]), T[n] if n in T else None) for n in {*A, *T} if n in self.B}

	def act(self, A, T, clip, t, f):
		"""A species' own touches: change A[bone] = [pitch, yaw, roll] and T[bone] = Vector."""

	@property
	def necks(self):
		return [n for n in self.fore_names() if n.startswith("Neck")]

	def spread(self, A, bones, k, total, shares=None):
		"""Adds `total` degrees of angle k (0 pitch, 1 yaw, 2 roll) over the bones."""
		for i, n in enumerate(bones):
			A[n][k] += total * (shares[i] if shares else 1 / len(bones))

	def steady(self, A, pitch=0.0, yaw=0.0, roll=0.0, keep=0.9):
		"""Turns the head so that it holds its place in the world, but for the given angles."""
		line = ["Hips", *self.fore_names()[:-1]]
		for k, want in enumerate((pitch, yaw, roll)):
			A["Head"][k] = want - keep * sum(A[n][k] for n in line)

	def wag(self, A, size, t, n=1, late=0.09, at=0.0, pitch=0.0, zero=False):
		"""A wave down the tail: `size` degrees at its root, growing towards the tip. pitch: all of it up (-) or down (+)."""
		m = len(self.TAIL_CUTS)
		for i in range(m):
			ph = at - late * i
			A[f"Tail{i + 1}"][1] += size * (0.6 + 0.9 * i / m) * (math.sin(TAU * (n * t + ph)) - (math.sin(TAU * ph) if zero else 0))
			A[f"Tail{i + 1}"][0] += pitch / m

	def arms(self, A, up=0.0, fore=0.0, hand=0.0, swing=0.0, t=0.0, out=0.0):
		"""A two-legged one's arms: pitch of upper arm, forearm and hand, and a swing in turn."""
		if not self.BIPED:
			return
		for s, sx in SIDES.items():
			w = swing * sx * math.sin(TAU * t)
			A[f"LegF{s}_Upper"][0] += up + w
			A[f"LegF{s}_Upper"][2] += -sx * out
			A[f"LegF{s}_Lower"][0] += fore - 0.4 * w
			A[f"LegF{s}_Hoof"][0] += hand

	def breathe(self, T, k):
		"""The flanks swell by k studs."""
		if self.RIBS:
			T["FlankL"].x -= k
			T["FlankR"].x += k

	def stride(self, A, T, clip, t):
		m, H = self.M[clip.lower()], self.HIP
		walk, d = clip == "Walk", self.GAITS[clip]["duty"]
		c = lambda n, at: math.cos(TAU * n * (t - at))
		stand = c(1, d / 2)  # 1 in the middle of the left hind foot's step, -1 of the right one's
		T["Hips"] += Vector((-m["sway"] * H * stand, 0, m["bob"] * H * c(2, d / 2 if walk else d / 2 + 0.25)))
		yaw, roll = -m["yaw"] * c(1, -0.03), m["roll"] * stand
		A["Hips"] = [m["pitch"] + (0.6 if walk else 1.4) * c(2, d / 2 + 0.1), yaw, roll]
		A["Spine"] = [0, -0.7 * yaw, -0.5 * roll]
		A["Chest"] = [0, -0.9 * yaw, -0.6 * roll]
		if not self.BIPED:
			A["Hips"][0] *= 0.4
		N = self.necks
		self.spread(A, N, 0, m["neck"] + m["pump"] * c(2, d / 2 + 0.16))
		self.spread(A, N, 1, 0.4 * yaw)
		self.steady(A, pitch=m.get("head", 0) + 0.5 * m["pump"] * c(2, d / 2 + 0.3))
		A["Jaw"][0] = m.get("jaw", 0.0) * (1 + 0.25 * c(2, 0.1))
		self.wag(A, m["tail"], t, 1, 0.09, 0.27, m["lift"])  # against the hips, each piece later than the one before
		for i in range(len(self.TAIL_CUTS)):
			A[f"Tail{i + 1}"][0] += (0.6 if walk else 1.3) * c(2, d / 2 + 0.1 + 0.06 * i)
		self.arms(A, up=m.get("arm", 0 if walk else -8), fore=m.get("fore", 0 if walk else 10), swing=6 if walk else 9, t=t + 0.25)
		self.breathe(T, 0.006 * H * c(2, 0.2))

	def m_idle(self, A, T, t, f):
		m, H = self.M, self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph)) - math.sin(TAU * ph)  # starts in the standing pose
		br = s(3)
		N = self.necks
		if m["quick"]:  # a bird's looks: a snap of the head, then still
			look = m["look"] * spline(f, [(0, 0), (8, 0), (11, 1), (27, 1), (30, 0.1), (42, 0.1), (45, -1), (61, -1), (65, 0), (72, 0)])
			tip = spline(f, [(0, 0), (27, 0), (30, 7), (42, 7), (45, 0), (72, 0)])
		else:
			look = m["look"] * spline(f, [(0, 0), (6, 0), (22, 1), (32, 1), (52, -0.9), (60, -0.9), (72, 0)])
			tip = 0.0
		T["Hips"] += Vector((-m["sway"] * H * s(1), 0, 0.004 * H * br))
		A["Hips"] = [0.2 * br, 0, 1.2 * s(1)]
		A["Chest"] = [m["breath"] * br, 0, -0.8 * s(1)]
		self.spread(A, N, 1, 0.45 * look)
		self.spread(A, N, 0, 1.2 * s(2) + 0.08 * abs(look))
		self.steady(A, pitch=0.8 * s(2, 0.1), yaw=look, roll=tip, keep=0.6)
		self.wag(A, m["tail"], t, 1, 0.1, 0.0, zero=True)
		self.arms(A, up=1.5 * s(2), fore=-2 * s(2, 0.1), hand=6 * (pulse(t, 0.55, 0.05) + pulse(t, 0.64, 0.05)))
		self.breathe(T, 0.012 * H * br)

	def snout_z(self, A, T):
		"""Height of the lowest point of the head, with the jaw as open as A says, for a pose of the trunk."""
		basis = {n: self.rig.basis(n, Rz(A[n][1]) @ Ry(A[n][2]) @ Rx(A[n][0]), T[n] if n in T else None) for n in {*A, *T} if n in ("Hips", "Jaw", *self.fore_names())}
		P = self.rig.fk(basis)
		if "low" not in self.memo:
			V = np.array([v.co[:] for v in self.ob.data.vertices])
			a, b = self.head_ab(V)
			face, jaw = (a > 0.1 * self.HEAD_LONG) & self.in_face(V), (a > self.LIP[0][0]) & (b < self.lip(a) + 0.01)
			self.memo["low"] = {"Head": V[face & ~jaw], "Jaw": V[face & jaw]}
		M = {n: np.array(P[n] @ self.rig.rest[n].inverted()) for n in ("Head", "Jaw")}
		return min(float((v @ M[n][2, :3]).min() + M[n][2, 3]) for n, v in self.memo["low"].items() if len(v))

	def m_graze(self, A, T, t, f):
		"""Bends until the snout is at the height it eats at; `bites` times it tears off a mouthful and lifts it a little to chew."""
		m, H = self.M["graze"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		n = m["bites"]
		u = (t * n) % 1.0
		up = spline(u, [(0, 0), (0.42, 0), (0.62, 1), (0.8, 1), (1.0, 0)])
		nip = (1 - up) * max(0.0, math.sin(TAU * 2 * u / 0.5)) if u < 0.5 else 0.0
		chew = up * (0.5 - 0.5 * math.cos(TAU * 3 * u / 0.6))
		jaw = -0.45 * self.GAPE * nip - 0.22 * self.GAPE * chew
		want = self.MEAL * (1 + 0.4 * nip) + m["up"] * H * up
		N = self.necks

		def bend(k):
			B, S = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: Vector((0, 0, 0)))
			side = 5 * s(1)
			B["Hips"] = [k * m["hips"], 0, 0]
			B["Spine"], B["Chest"] = [0.4 * k * m["chest"], 0, 0], [0.6 * k * m["chest"], 0.3 * side, 0]
			S["Hips"].z = -k * m["crouch"] * H
			if not self.BIPED:
				S["Chest"].z = -k * m.get("bow", 0.0) * H
			self.spread(B, N, 0, k * m["neck"])
			self.spread(B, N, 1, side)
			B["Head"] = [k * m["head"] + 2 * nip, 0.4 * side, 0]
			B["Jaw"] = [jaw, 0, 0]
			return B, S
		lo, hi = 0.0, 1.8
		for _ in range(16):
			k = (lo + hi) / 2
			lo, hi = (k, hi) if self.snout_z(*bend(k)) > want else (lo, k)
		B, S = bend((lo + hi) / 2)
		A.update(B)
		T.update(S)
		self.wag(A, 0.8 * self.M["tail"], t, 1, 0.1, 0.0, -0.5 * A["Hips"][0])
		self.arms(A, up=-0.6 * A["Hips"][0], fore=6 + 3 * s(2))
		self.breathe(T, 0.01 * H * s(3))

	def m_startle(self, A, T, t, f):
		m, H = self.M["startle"], self.HIP
		q = lambda *p: spline(f, p)
		J, C = m["jump"] * H, m["crouch"] * H
		T["Hips"].z += q((0, 0), (3, -0.5 * C), (6, -C), (8, -0.3 * C), (11, 0.85 * J), (13, J), (15.5, 0.6 * J), (18, -0.1 * C), (20.5, -0.9 * C), (25, -0.35 * C), (33, 0))
		p = m["pitch"]
		A["Hips"] = [q((0, 0), (5, -0.6 * p), (10, p), (15, 0.8 * p), (20, -0.4 * p), (26, 0.3 * p), (33, 0)), 0, 0]
		A["Chest"] = [q((0, 0), (5, 2), (11, 3), (19, -3), (26, 1), (33, 0)), 0, 0]
		self.spread(A, self.necks, 0, m["neck"] * q((0, 0), (3, 0.5), (6, -0.5), (12, 1), (16, 0.8), (20, -0.6), (26, 0.4), (33, 0)))
		self.steady(A, pitch=q((0, 0), (5, -4), (12, 9), (16, 8), (21, -2), (26, 4), (33, 0)), yaw=q((0, 0), (18, 0), (21, 9), (24.5, -8), (28, 3), (33, 0)), keep=0.6)
		A["Jaw"][0] = -self.GAPE * m["jaw"] * q((0, 0), (4, 0), (9, 0.8), (13, 1), (17, 0.45), (21, 0.8), (26, 0.2), (31, 0), (33, 0))
		self.wag(A, 0, t, pitch=q((0, 0), (6, 6), (12, -22), (18, 8), (24, -7), (33, 0)))
		for i in range(len(self.TAIL_CUTS)):
			A[f"Tail{i + 1}"][1] += 5 * q((0, 0), (16 + i, 0), (20 + i, 1), (24 + i, -0.7), (33, 0))
		self.arms(A, up=q((0, 0), (6, -8), (12, 26), (18, 8), (24, -4), (33, 0)), fore=q((0, 0), (6, 8), (12, -14), (20, 8), (33, 0)), out=q((0, 0), (12, 12), (20, 3), (33, 0)))
		self.breathe(T, 0.02 * H * q((0, 0), (5, 1), (12, -0.5), (20, 0.8), (33, 0)))

	def m_struggle(self, A, T, t, f):
		"""Leans back against the rope, stamping, and throws its head and tail from side to side."""
		m, H = self.M["struggle"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		pull = 0.5 + 0.5 * s(2, 0.05)
		T["Hips"] += Vector((0.02 * H * s(1), -m["back"] * H * (0.5 + 0.5 * pull), -m["crouch"] * H * (0.6 + 0.4 * pull)))
		A["Hips"] = [m["pitch"] * (0.3 + 0.7 * pull), 0.35 * m["thrash"] * s(1), 3 * s(1, 0.15)]
		A["Spine"] = [0, -0.25 * m["thrash"] * s(1), 0]
		A["Chest"] = [-2 * pull, -0.25 * m["thrash"] * s(1), 3 * s(1, 0.2)]
		self.spread(A, self.necks, 1, m["thrash"] * s(1, 0.32))
		self.spread(A, self.necks, 0, m.get("neck", 4) * (2 * pull - 1))
		A["Head"] = [0.5 * m["thrash"] * s(2, 0.42), 0.8 * m["thrash"] * s(1, 0.22), -0.55 * m["thrash"] * s(1, 0.22)]
		A["Jaw"][0] = -self.GAPE * (0.5 + 0.35 * s(2, 0.2))
		self.wag(A, m["tail"], t, 1, 0.12, 0.5)
		self.arms(A, up=10 + 14 * s(2), fore=-8 + 14 * s(2, 0.2), out=8)
		self.breathe(T, 0.012 * H * s(2))

	def m_exhausted(self, A, T, t, f):
		m, H = self.M["exhausted"], self.HIP
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		br = s(4) + 0.18 * s(8, 0.1)
		T["Hips"] += Vector((0.025 * H * s(1), 0, -m["crouch"] * H + 0.006 * H * br))
		A["Hips"] = [m["pitch"] + 0.5 * br, 0, 1.8 * s(1)]
		A["Spine"], A["Chest"] = [0.6 * br, 0, 0], [-1.5 + 0.9 * br, 0, -s(1)]
		if not self.BIPED:
			T["Chest"].z = -m.get("bow", 0.04) * H + 0.006 * H * br
		droop = self.memo.get("droop")
		if droop is None:  # as far as `neck` says, but clear of the ground
			droop = 1.0
			while droop > -2:
				B, S = defaultdict(lambda: [0.0, 0.0, 0.0], {k: list(v) for k, v in A.items()}), {k: v.copy() for k, v in T.items()}
				self.spread(B, self.necks, 0, droop * m["neck"] - 3)
				B["Head"] = [droop * m["head"] - 3, 0, 0]
				B["Jaw"] = [-self.GAPE * (m["jaw"] + 0.16), 0, 0]
				if self.snout_z(B, S) > 0.05 * H + 0.05:
					break
				droop -= 0.05
			self.memo["droop"] = droop
		self.spread(A, self.necks, 0, droop * m["neck"] + 2.4 * s(4, -0.12))
		self.spread(A, self.necks, 1, 4 * s(1, -0.08))
		A["Head"] = [droop * m["head"] + 2.5 * s(4, -0.2), 3 * s(1, -0.16), 2 * s(1)]
		A["Jaw"][0] = -self.GAPE * (m["jaw"] + 0.16 * s(4, -0.08))
		self.wag(A, 2.5, t, 1, 0.1, 0.0, 10)
		self.arms(A, up=-m["pitch"] - 6 + 2 * br, fore=-6)
		self.breathe(T, m["heave"] * 0.6 * H * (0.35 + 0.65 * br))

	standing = False

	def pose(self, clip, f):
		self.standing = clip in ("Idle", "Exhausted", "Graze")
		return super().pose(clip, f)

	def stance(self, P, leg, dy=0.0, dx=0.0):
		"""Standing still a hip gives a little: a foot must not tip up with every breath."""
		F = leg["fet"] + Vector((dx, dy, 0))
		if self.standing and (F - self.shoulder(P, leg)).length <= self.reach(leg) + 0.03 * self.HIP:
			return F, 0.0
		return super().stance(P, leg, dy, dx)

	def leg_target(self, clip, t, f, key, leg, P):
		front, H = leg["front"], self.HIP
		side = 1 if leg["ground"].x > 0 else -1
		if clip == "Startle":
			air = spline(f, ((0, 0), (8, 0), (12, 1), (14.5, 1), (18, 0), (33, 0)))
			return self.air_follow(P, leg, dy=(0.05 if front else -0.03) * H * air, dz=0.02 * H * air, pitch=-26 * air, blend=0.1 * H)
		if clip == "Struggle":
			w = self.M["struggle"]["step"] * H
			u = (t + (0.0 if side < 0 else 0.5) + (0.25 if front else 0.0)) % 1.0
			up = max(0.0, math.sin(math.pi * u / 0.36)) ** 1.3 if u < 0.36 else 0.0
			F, th = self.stance(P, leg, 0.05 * H if front else 0.02 * H, side * 0.03 * H)
			return F + Vector((0, 0.4 * w * up * (1 if front else -0.3), w * up)), th - math.radians(26) * up
		if clip == "Exhausted":
			return self.stance(P, leg, 0.0, side * 0.03 * H)
		return None

	# -- checks --
	def slit(self):
		"""How far the squinting lids stay clear of the pupil's middle, above and below (degrees)."""
		L = self.LID
		return L["open"] - L["close"], -(L["low"] + L["low_close"])

	def pose_verts(self, clip, f):
		b = self.pose(clip, f)
		for pb in self.arm.pose.bones:
			pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))
		bpy.context.view_layer.update()
		return Z.eval_verts(self.ob)

	def clash_groups(self, P, region):
		"""{name: (vertices to watch, faces' vertices they must not enter)} as masks over the body's vertices, on top of the
		pieces (each against the whole skin). For a frill or a horn that is part of the skin."""
		return {}

	def self_check(self, clips=None, every=1):
		"""Poses the rig through the clips and lists what is wrong."""
		bad = []
		up, low = self.slit()
		if not (3 <= up <= 14 and 5 <= low <= 24):
			bad.append(f"Squint: the slit is {up:.0f} degrees over and {low:.0f} under the pupil's middle, want about 6 and 12")
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		skin = [tuple(p.vertices) for p in self.ob.data.polygons if all(body[i] for i in p.vertices)]
		region = np.full(len(rest), "piece", object)
		region[body] = self.regions(rest[body])
		tol = 0.012 * self.HIP
		watch = {}
		far = np.zeros(len(rest), bool)
		hard = [k for k, p in enumerate(self.pieces) if not p["name"].startswith(("tooth", "tongue"))]
		for k in hard:
			m = self.kind == PIECE + k
			far |= m & (np.where(m, 1, 0) > 0)
		d = np.full(len(rest), -1.0)
		if far.any():
			d[far] = self.sdf(rest[far])
		out = far & (d > 1.5 * tol)
		if out.any():
			watch["pieces"] = (np.nonzero(out)[0], skin)
		for n, (a, b) in self.clash_groups(rest, region).items():
			watch[n] = (np.nonzero(a & body)[0], [f for f in skin if all(b[i] for i in f)])
		name_of = lambda i: self.pieces[self.kind[i] - PIECE]["name"] if self.kind[i] >= PIECE else str(region[i])
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			n, worst, knees, hocks = self.CLIPS[clip], {}, [], []
			self.short = 0.0
			for f in range(0, n + 1, every):
				V = self.pose_verts(clip, f)
				for leg in self.legs.values():
					j = [self.arm.pose.bones[b].head for b in ((leg["up"], leg["lo"], leg.get("hk", leg["ho"]), leg["ho"]))]
					knees.append(math.degrees((j[0] - j[1]).angle(j[2] - j[1])) if not leg["front"] else 180.0)
					if not leg["front"]:
						hocks.append(math.degrees((j[1] - j[2]).angle(j[3] - j[2])))
				if V[:, 2].min() < -0.03 * max(1, self.HIP / 3):
					i = int(V[:, 2].argmin())
					worst.setdefault("ground", []).append((float(-V[i, 2]), f, name_of(i)))
				for w, (idx, faces) in watch.items():
					tree = BVHTree.FromPolygons(V.tolist(), faces)
					for i in idx:
						at, nrm, _, dist = tree.find_nearest(Vector(V[i]))
						if at is not None and (Vector(V[i]) - at).dot(nrm) < 0 and dist > tol:
							worst.setdefault(w, []).append((dist, f, name_of(i)))
			line = f"{clip}: knee {min(knees):.0f} to {max(k for k in knees if k < 180) if any(k < 180 for k in knees) else 180:.0f}, ankle {min(hocks):.0f} to {max(hocks):.0f} degrees"
			if min(knees) < self.KNEE_MIN - 4 or min(hocks) < self.ANKLE_MIN - 8:
				bad.append(f"{clip}: a leg folds up, knee {min(knees):.0f} and ankle {min(hocks):.0f} degrees")
			if self.short > 0.045 * self.HIP:
				bad.append(f"{clip}: a leg is {self.short:.2f} studs too short: lower the body or shorten the stride")
			for w, hits in worst.items():
				dist, f, who = max(hits)
				bad.append(f"{clip}: {who} is {dist:.2f} {'under the ground' if w == 'ground' else 'inside the body'} at frame {f} ({len({h[1] for h in hits})} frames, also {', '.join(sorted({h[2] for h in hits})[:6])})")
			print("  " + line, flush=True)
		print("\n".join("  WRONG " + b for b in bad) if bad else "  nothing cuts in, folds up or falls short", flush=True)
		return bad

	def export_all(self):
		bad = self.self_check()
		if bad:
			raise SystemExit("fix these first")
		paths = super().export_all()
		for p in paths:
			jpeg_images(p)
		return paths

	def luau(self):
		"""Lines that go round the neck itself: pieces are no part of it."""
		return super().luau()

	# -- pictures --
	def draft(self, args):
		super().draft(args)
		out = f"/tmp/z6/{self.SPECIES}"

		def poser(jaw):
			for pb in self.arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			self.arm.pose.bones["Jaw"].matrix_basis = self.rig.basis("Jaw", Rx(-jaw))
		if "--mouth" in args:
			tiles, sc = [], bpy.context.scene
			sc.render.resolution_x, sc.render.resolution_y = 560, 500
			for i, (v, jaw) in enumerate((v, j) for j in (0, self.GAPE) for v in ("head_side", "head_q", "head_front")):
				poser(jaw)
				self.head_view(v)
				tiles.append(f"{out}/mouth{i}.png")
				Z.render(tiles[-1])
			Z.grid_tiles(tiles, 560, 500, 3, f"{out}/mouth.png")
			for p in tiles:
				os.remove(p)
		if "--check" in args:
			self.self_check()
