"""Farmerville Arthropleura generator (Blender 5.x, run as a Python module).

    python assets/blender/arthropleura.py --preview     # options in zone6_common.py

The giant millipede of the coal forests, 13 studs long, 3 wide and 1.6 tall: a wide, gently arched body of 20
broad smooth plates that overlap like roof tiles, each with a raised middle lobe and two side lobes that sweep out
and back to a blunt point; a small round head like a shield, partly under the first plate, with short stalked eyes
and bent antennae of seven segments under its rim (the head as in the 2024 description of the Montceau-les-Mines fossils).
The real animal had about 30 plates; ours are fewer and bigger. It is kept free of the fossil's tubercles.

What is its own here:
  * the head, eyes and lids come out of the shared SDF pipeline (zone6_common.py); plates, legs, belly, antennae and
    jaws are lofted shells that sit in each other, with their own UVs;
  * the trunk is a line laid out from heading and pitch along the body, `trunk`, with one bone for every two plates;
  * each leg is one bone, aimed from its hip to its foot. What the foot needs beyond that the hip gives, hidden
    under the plates. The legs step in a wave that runs from the tail to the head, left and right together.

Clips (24 fps): Idle 72, Walk 18, Run 10, Graze 96, Startle 33, Flee 8, Struggle 24, Exhausted 72, Squint 48.
Ground speeds (studs/s): Walk 2.37, Run 6.33, Flee 10.20 (printed by the full run).
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import zone6_common as Z  # noqa: E402
import zone8_common as Z8  # noqa: E402
from zone6_common import (FPS, TAU, Part, Rx, Ry, Rz, _len, assign, const_w, ease, find_action, mix, noise3, pulse, rgb,  # noqa: E402
	sd_ellipsoid, sd_roundcone, smin, smoothstep, spline)

JAW_SIZE = (1.35, 1.75, 1.5)  # the pincers' breadth, length and height, over the lines they are drawn with
# The noise is laid out askew to the body, or its lattice shows as lines along and across the plates.
TURN = np.array((Rz(37) @ Rx(28) @ Ry(33)))
PLATE, LEG, BELLY, ANTENNA, JAW = 4, 5, 6, 7, 8  # vertex kinds, after those of zone6_common

AXIS = 0.9  # height of the trunk's bones
FWD = [("Hips", 1.25), ("Spine", 1.25), ("Spine2", 1.25), ("Chest", 1.15), ("Neck", 0.85), ("Neck2", 0.55)]
BACK = [("Tail1", 1.2), ("Tail2", 1.1), ("Tail3", 1.0), ("Tail4", 0.9), ("Tail5", 0.9)]
Y0 = -0.9  # the Hips joint
Y_FWD = Y0 + np.concatenate([[0], np.cumsum([n for _, n in FWD])])
Y_BACK = Y0 - np.concatenate([[0], np.cumsum([n for _, n in BACK])])
Y_HEAD = float(Y_FWD[-1])
MID = {b: (Y_FWD[i] + Y_FWD[i + 1]) / 2 for i, (b, _) in enumerate(FWD)}
MID.update({b: (Y_BACK[i] + Y_BACK[i + 1]) / 2 for i, (b, _) in enumerate(BACK)})
TRUNK = sorted(MID, key=MID.get)  # tail to head

# -- plates: 0 is the collar, the last one the tail plate --
N_PLATES = 20
_U = np.linspace(0, 1, N_PLATES)
PITCH = np.interp(_U, [0, 0.06, 0.25, 0.6, 1], [0.5, 0.54, 0.65, 0.63, 0.42])
PITCH *= (5.42 + 5.92) / PITCH.sum()
Y_PLATE = 5.42 - np.cumsum(PITCH) + PITCH / 2
_c = lambda *p: np.array([spline(u, p) for u in _U])
WIDTH = _c((0, 1.2), (0.053, 1.66), (0.16, 1.96), (0.33, 2.08), (0.55, 2.0), (0.76, 1.62), (0.9, 1.12), (0.95, 0.86), (1, 0.42))
TOP = _c((0, 1.305), (0.06, 1.44), (0.2, 1.53), (0.45, 1.56), (0.7, 1.42), (0.9, 1.12), (1, 0.93))
DROP = _c((0, 0.72), (0.053, 0.98), (0.12, 1.12), (0.3, 1.24), (0.6, 1.2), (0.85, 0.82), (1, 0.3))  # from the crown to the tips, which hang low over the feet
SWEEP = _c((0, 0.08), (0.06, 0.3), (0.2, 0.5), (0.5, 0.56), (0.75, 0.56), (0.9, 0.44), (0.95, 0.34), (1, 0.0))  # how far back the tips point
COLS = np.array([0, 0.22, 0.36, 0.43, 0.5, 0.66, 0.82, 0.93, 1.0])
COLS = np.concatenate([-COLS[:0:-1], COLS])
THICK = 0.075

LEGS_OF = list(range(1, 18))  # the plates that carry a pair of legs


def plate_edges(k, a):
	"""(front, rear) edge of plate k at the share a (0 middle, 1 tip) of its width. k and a: arrays."""
	p, y, sw = PITCH[k], Y_PLATE[k], SWEEP[k]
	t = np.clip((a - 0.5) / 0.5, 0, 1)
	tail, collar = k == N_PLATES - 1, k == 0
	# The middle lobe bulges back a little, a shallow notch at the ridge, then the side lobe sweeps back to a hooked point.
	rear = y - 0.62 * p - sw * t ** 1.9 - 0.07 * p * (1 - np.clip(a / 0.5, 0, 1) ** 2)
	tip = y - 0.62 * p - sw + 0.05  # where the front edge comes down to
	front = y + 0.62 * p
	front = front - (front - tip) * (1 - (1 - np.minimum(t, 1) ** 2.1) ** 0.62)
	# The last plate is a broad spine.
	rear = np.where(tail, y + 0.1 * p - 1.7 * p * (1 - np.minimum(a, 1)) ** 0.8, rear)
	front = np.where(tail, y + 0.62 * p - 0.3 * p * a ** 4, front)
	front = np.where(collar, np.minimum(front, y + 0.5 * p), front)
	return front, rear


def plate_top(k, a):
	"""Height of plate k's middle line at the share a of its width: a raised middle lobe, a hard ridge on each side of it, and side lobes."""
	d = DROP[k]
	t = np.clip((a - 0.5) / 0.5, 0, 1)
	mid = 0.27 * d * (np.minimum(a, 0.5) / 0.5) ** 2.2
	side = 0.73 * d * (0.42 * t + 0.58 * t ** 2)
	ridge = 0.06 * np.exp(-((a - 0.43) / 0.055) ** 2) * (k < N_PLATES - 1)
	return TOP[k] - mid - side + ridge


def plate_slope(k, a):
	"""How the back rises (studs a stud, forwards) through plate k, so that a plate lies on the next one."""
	b, c = max(k - 1, 0), min(k + 1, N_PLATES - 1)
	z = [plate_top(j, np.minimum(a * WIDTH[k] / WIDTH[j], 1)) for j in (b, c)]
	return np.clip((z[0] - z[1]) / (Y_PLATE[b] - Y_PLATE[c]), -0.3, 0.6)


class Shells:
	"""Collects lofted shells: positions, faces, a UV for every face corner, and kind, id and a parameter per vertex."""

	def __init__(self):
		self.V, self.F, self.UV, self.K, self.I, self.T, self.page = [], [], [], [], [], [], 0

	def add(self, verts, faces, uvs, kind, idx, t):
		"""One closed shell. uvs: for each face its corners' UVs (studs); islands keep apart by themselves."""
		self.last = verts, faces, uvs, kind, t
		v = np.asarray(verts, float)
		vol = 0.0
		for f in faces:
			for i in range(1, len(f) - 1):
				vol += v[f[0]] @ np.cross(v[f[i]], v[f[i + 1]])
		n = len(self.V)
		for f, uv in zip(faces, uvs):
			if vol < 0:
				f, uv = f[::-1], uv[::-1]
			self.F.append(tuple(n + i for i in f))
			self.UV.append([(x + self.page, y) for x, y in uv])
		self.page += 20
		self.V += [tuple(x) for x in v]
		self.K += [kind] * len(v)
		self.I += [idx] * len(v)
		self.T += list(np.broadcast_to(t, len(v)))

	def mirror(self, idx):
		"""The last shell again on the other side, on the same piece of texture."""
		v, faces, uvs, kind, t = self.last
		self.page -= 20
		self.add(np.asarray(v) * [-1, 1, 1], faces, uvs, kind, idx, t)

	def tube(self, pts, radii, sides, kind, idx, t, scale=1.0, up=(0, 0, 1), flat=1.0):
		"""A closed tube along pts; flat: height over width."""
		pts, radii = np.asarray(pts, float), np.asarray(radii, float)
		d = np.gradient(pts, axis=0)
		d /= _len(d)[:, None]
		x = np.cross(d, up)
		x /= _len(x)[:, None]
		u = np.cross(x, d)
		a = np.linspace(0, TAU, sides, endpoint=False)
		V = [p + r * (math.cos(q) * i + flat * math.sin(q) * j) for p, r, i, j in zip(pts, radii, x, u) for q in a]
		run = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)) + 0.5 * np.abs(np.diff(radii)))]) * scale
		w = TAU * radii.max() / sides * scale
		F, UV = [], []
		for i in range(len(pts) - 1):
			for j in range(sides):
				j1 = (j + 1) % sides
				F.append((i * sides + j, i * sides + j1, (i + 1) * sides + j1, (i + 1) * sides + j))
				UV.append([(j * w, run[i]), ((j + 1) * w, run[i]), ((j + 1) * w, run[i + 1]), (j * w, run[i + 1])])
		cap = lambda i, off: [(off + scale * radii[i] * math.cos(q), scale * radii[i] * math.sin(q)) for q in a]
		last = (len(pts) - 1) * sides
		F += [tuple(range(sides))[::-1], tuple(last + j for j in range(sides))]
		UV += [cap(0, 5)[::-1], cap(-1, 7)]
		self.add(V, F, UV, kind, idx, np.repeat(t, sides))


class Arthropleura(Z8.Zone8Animal):
	SPECIES = "Arthropleura"
	VARIANTS = ["RustBrown", "BlackAndGold", "MossGreen", "DarkRed"]
	CLIPS = {"Idle": 72, "Walk": 18, "Run": 10, "Graze": 96, "Startle": 33, "Flee": 8, "Struggle": 24, "Exhausted": 72}
	GAITS = {  # exc: how far a foot is swept back while down; waves: steps along the body at one time
		"Walk": dict(duty=0.62, exc=1.1, lift=0.13, waves=2.0),
		"Run": dict(duty=0.55, exc=1.45, lift=0.15, waves=1.7),
		"Flee": dict(duty=0.5, exc=1.7, lift=0.16, waves=1.5),
	}
	LEGS = {}  # not the four-legged kind: see `feet`
	VOXEL = 0.022
	TRIS = 1040  # the head
	LO, HI = (-2.2, -6.9, -0.05), (2.2, 7.8, 1.7)
	SIZE = ((3.9, 4.4), (12.5, 14.8), (1.4, 1.75))
	TEX_RES, MAX_TRIS, MAX_KB = 2048, 9200, 7168
	START_AIR = -0.05  # rears up, but its back legs stay down
	SNOUT_Y, SNOUT_MAX = Y_HEAD + 0.6, 0.25
	EYE = dict(r=0.16)
	LID_KIT = dict(cover=0.51, rise=0.25, angry=14)
	HEAD_LOOK = (0, 0.05, -0.1, 2.6)
	H0 = np.array([0, Y_HEAD, AXIS])
	NECK = dict(at=(0, Y_HEAD + 0.07, AXIS), axis=(0, 1, 0), reach=1.5)

	def make_eye(self, sx):
		f = Z.unit((sx * 0.7, 0.8, 0.1))
		u = Z.unit(np.array([0, 0, 1.0]) - f[2] * f)
		c = self.H0 + np.array([sx * 0.83, 0.42, 0.04])
		return dict(sx=sx, c=c, r=self.EYE["r"], f=f, u=u, s=np.cross(f, u))

	# -- rig --
	def bones(self):
		B = {"Root": ((0, 0, 0), (0, 0.4, 0), None)}
		at = lambda y: (0, float(y), AXIS)
		for names, ys in ((FWD, Y_FWD), (BACK, Y_BACK)):
			par = "Root" if names is FWD else "Hips"
			for i, (b, _) in enumerate(names):
				B[b] = (at(ys[i]), at(ys[i + 1]), par)
				par = b
		h = self.H0
		B["Head"] = (at(Y_HEAD), at(Y_HEAD + 0.9), "Neck2")
		self.feelers, self.pincers, self.feet = {}, {}, {}
		for s, sx in Z.SIDES.items():
			p = h + np.array(self.ANTENNA) * [sx, 1, 1]
			B["Antenna" + s] = (tuple(p[0]), tuple(p[3]), "Head")
			B["Antenna" + s + "2"] = (tuple(p[3]), tuple(p[-1]), "Antenna" + s)
			B["Mandible" + s] = (tuple(h + [sx * 0.32, 0.3, -0.32]), tuple(h + [sx * 0.42, 0.75, -0.42]), "Head")
			self.feelers[s] = p
		for k in LEGS_OF:
			for s, sx in Z.SIDES.items():
				pts = self.leg_line(k) * [sx, 1, 1]
				y = float(pts[0][1])
				par = min(TRUNK, key=lambda b: abs(MID[b] - y))
				B[f"Leg{s}{k}"] = (tuple(pts[0]), tuple(pts[-1]), par)
				self.feet[f"Leg{s}{k}"] = dict(k=k, sx=sx, hip=Vector(pts[0]), foot=Vector((pts[-1][0], pts[-1][1], 0)), parent=par)
		return B

	# Right antenna from the Head joint: out and up in a long arch, the tips bent down; seven segments.
	ANTENNA = [(0.22, 0.76, -0.14), (0.31, 1.03, 0.03), (0.45, 1.27, 0.17), (0.62, 1.51, 0.25), (0.8, 1.75, 0.26), (0.96, 1.99, 0.2), (1.08, 2.21, 0.09), (1.14, 2.4, -0.05)]

	@staticmethod
	def leg_line(k):
		"""Right leg of plate k: joints from the hip, hidden in the belly, over the knee to the foot."""
		w, z = WIDTH[k], TOP[k] - DROP[k]
		y, up = Y_PLATE[k] - 0.1 * PITCH[k], float(plate_top(k, 0.62)) - 0.27
		return np.array([(0.27 * w, y + 0.06, min(0.72, up)), (0.5 * w, y + 0.05, up), (0.68 * w, y + 0.02, up - 0.12), (0.81 * w, y - 0.06, 0.5 * up), (0.9 * w, y - 0.18, 0.05)])

	@staticmethod
	def trunk_weights(y):
		"""{bone: weight} of the trunk at y."""
		y = np.asarray(y, float)
		return {b: np.interp(y, [MID[c] for c in TRUNK], [float(c == b) for c in TRUNK]) for b in TRUNK}

	# -- the head --
	@staticmethod
	def rim(y):
		"""Height of the shield's lower edge at y, both from the Head joint: lower in front."""
		return -0.19 - 0.07 * smoothstep(0.1, 0.8, y)

	def parts(self):
		h, out = self.H0, []
		H = lambda x, y, z: (x, h[1] + y, h[2] + z)

		def add(name, sdf, k):
			out.append(Part(name, sdf, k, const_w(Head=1), "head"))
		def shield(P):
			"""A low dome, open below: its front comes down to a level rim, with the face and the jaws under it."""
			r = np.array([0.76, 0.68, 0.6])
			q = np.abs(P - H(0, 0.2, -0.27)) / r + 1e-6
			n = (q ** 2.45).sum(1) ** (1 / 2.45)  # a little fuller than an ellipsoid, so the front stands steep
			dome = (n - 1) / _len((q / n[:, None]) ** 1.45 / r)
			return -smin(-dome, P[:, 2] - h[2] - self.rim(P[:, 1] - h[1]), 0.045)
		add("neck", lambda P: sd_roundcone(P, H(0, -0.3, -0.06), H(0, 0.2, -0.02), 0.34, 0.34), 0)
		add("shield", shield, 0.06)
		add("face", lambda P: sd_ellipsoid(P, H(0, 0.22, -0.25), (0.52, 0.46, 0.17)), 0.05)
		for sx in (-1, 1):
			e = self.make_eye(sx)
			back = e["c"] - 0.08 * e["f"]
			add(f"stalk{sx}", lambda P, sx=sx, b=tuple(back): sd_roundcone(P, H(sx * 0.45, 0.28, -0.04), b, 0.1, 0.21), 0.05)
			# A hard brow over the eye, slanting down to the middle: it glares.
			add(f"brow{sx}", lambda P, sx=sx: sd_roundcone(P, H(sx * 0.4, 0.72, 0.0), H(sx * 0.9, 0.3, 0.2), 0.07, 0.12), 0.09)
		return out

	# -- mesh --
	def build_mesh(self):
		box, h = (self.LO, self.HI), self.H0
		self.LO, self.HI = tuple(h + [-1.2, -0.85, -0.65]), tuple(h + [1.2, 1.25, 0.6])
		ob = Z.Animal.build_mesh(self)
		self.LO, self.HI = box
		me = ob.data
		V, F = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons]
		self.n_head = len(F)
		S = self.shells()
		n = len(V)
		F += [tuple(n + i for i in f) for f in S.F]
		self.kind = np.concatenate([self.kind, S.K]).astype(int)
		self.side = np.concatenate([self.side, np.full(len(S.V), "")])
		self.idx = np.concatenate([np.zeros(n, int), S.I]).astype(int)
		self.par = np.concatenate([np.zeros(n), S.T]).astype(float)
		self.shell_uv = S.UV
		new = bpy.data.meshes.new("Body")
		new.from_pydata(V + S.V, [], F)
		new.update()
		new.shade_smooth()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		return ob

	def shells(self):
		S = Shells()
		a, n = np.abs(COLS), len(COLS)
		for k in range(N_PLATES):
			front, rear = plate_edges(np.full(n, k), a)
			x, z = COLS * WIDTH[k], plate_top(k, a)
			s, slope = min(1.0, PITCH[k] / 0.55), plate_slope(k, a)
			# Rows from front to rear: tucked under the plate before, then rising to a thick rounded rear lip.
			rows = []
			for v, dz, dy in ((1.0, -0.09 if k else -0.05, 0), (0.7, -0.015, 0), (0.24, 0.045, 0), (0.0, 0.05, 0.035), (0.0, 0.05 - THICK * 0.55, 0.0), (0.0, 0.05 - THICK * 1.25, 0.05)):
				room = np.minimum(1, (front - rear) / 0.3)  # thinner towards the tips
				y = rear + v * (front - rear) + dy * room
				rows.append(np.stack([x, y, z + slope * (y - Y_PLATE[k]) + dz * s * (0.35 + 0.65 * room)], 1))
			V = np.concatenate(rows)
			m = len(rows)
			across = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))])
			hid = rows[0][:, 1] - rows[1][:, 1]  # mostly under the plate before: fewer texels, but not at the tips, which show
			hid = rows[1][:, 1] + np.where(a > 0.8, np.hypot(hid, rows[0][:, 2] - rows[1][:, 2]), (0.4 if k else 1) * hid)
			down = [hid, rows[1][:, 1], rows[2][:, 1], rows[3][:, 1], rows[3][:, 1] - 0.055, rows[3][:, 1] - 0.115]
			F, UV = [], []
			for i in range(m - 1):
				for j in range(n - 1):
					F.append((i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j))
					UV.append([(across[j], down[i][j]), (across[j + 1], down[i][j + 1]), (across[j + 1], down[i + 1][j + 1]), (across[j], down[i + 1][j])])
			q = 0.18  # the underside is hardly seen
			for j in range(n - 1):
				F.append(((m - 1) * n + j, (m - 1) * n + j + 1, j + 1, j))
				UV.append([(8 + q * across[j], q * rows[-1][j, 1]), (8 + q * across[j + 1], q * rows[-1][j + 1, 1]), (8 + q * across[j + 1], q * rows[0][j + 1, 1]), (8 + q * across[j], q * rows[0][j, 1])])
			for j in (0, n - 1):
				f = tuple(i * n + j for i in range(m))
				f = f if j == 0 else f[::-1]
				F.append(f)
				UV.append([(12 + j + V[i][1], V[i][2]) for i in f])
			S.add(V, F, UV, PLATE, k, np.repeat([0, 0, 0, 0, 0.6, 1.0], n))
		for i, (name, L) in enumerate(self.feet.items()):
			if L["sx"] > 0:  # the pair is laid left, right
				S.mirror(i)
				continue
			p = self.leg_line(L["k"]) * [L["sx"], 1, 1]
			s = min(1.0, 0.62 + 0.42 * WIDTH[L["k"]] / 2.1)
			# Three visible segments, each a little wider at its far end, and a sharp claw.
			q = lambda i, t: p[i] + (p[i + 1] - p[i]) * t
			line = [p[0], q(1, 0.92), q(2, 0.1), q(2, 0.92), q(3, 0.12), q(3, 0.6), p[4]]
			rad = np.array([0.12, 0.158, 0.135, 0.143, 0.112, 0.08, 0.012]) * s
			line[-1] = line[-1] * [1, 1, 0] + [0, 0, rad[-1] * 0.4]
			S.tube(line, rad, 6, LEG, i, [0, 1.92, 2.1, 2.92, 3.12, 3.6, 4.0], up=(0, 1, 0), scale=0.8, flat=1.15)
		ys = np.linspace(Y_HEAD - 0.1, Y_PLATE[-1] + 0.12, 12)
		w = np.interp(-ys, -Y_PLATE, WIDTH) * 0.43
		top = np.interp(-ys, -Y_PLATE, TOP) - 0.2
		bottom = np.interp(ys, [-6.3, -4.5, -2, 4, 5.3], [0.68, 0.4, 0.27, 0.29, 0.5])
		mid = (top + bottom) / 2
		n0 = len(S.V)
		S.tube(np.stack([0 * ys, ys, mid], 1), w, 10, BELLY, 0, np.zeros(12), scale=0.18)
		for i in range(n0, len(S.V)):  # as high as there is room between the plates and the ground
			j = (i - n0) // 10
			x, y, z = S.V[i]
			x *= max(abs(x) / w[j], 0.05) ** -0.5  # full at the sides, so that the hips are buried in it
			S.V[i] = (x, y, mid[j] + (z - mid[j]) / w[j] * (top[j] - bottom[j]) / 2)
		for i, (s, sx) in enumerate(Z.SIDES.items()):
			p = self.feelers[s]
			line, rad, t = [], [], []
			for j in range(7):  # each segment widens a little to its far end
				r = 0.072 - 0.0045 * j
				line += [p[j] + (p[j + 1] - p[j]) * 0.08, p[j] + (p[j + 1] - p[j]) * 0.9]
				rad += [r * 0.82, r * 1.06]
				t += [j + 0.08, j + 0.9]
			rad[-1] *= 0.75
			S.tube(line, rad, 5, ANTENNA, i, t, scale=1.3)
			q = self.H0 + np.array([(0.28, 0.25, -0.28), (0.42, 0.48, -0.36), (0.44, 0.74, -0.42), (0.31, 0.96, -0.46), (0.09, 1.05, -0.48)]) * [sx, 1, 1]
			n0 = len(S.V)
			S.tube(q, [0.13, 0.135, 0.105, 0.07, 0.012], 7, JAW, i, [0, 1, 2, 3, 4], scale=1.4, flat=0.8)
			pivot = self.H0 + np.array([sx * 0.32, 0.3, -0.32])  # the root of its bone
			for k in range(n0, len(S.V)):  # big enough to see from the player's height (pincers.py did it to the finished files)
				S.V[k] = tuple(pivot + (np.array(S.V[k]) - pivot) * JAW_SIZE)
			self.pincers[s] = [tuple(v) for v in S.V[n0:]]
		return S

	def unwrap(self, ob):
		me = ob.data
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		for p in me.polygons:
			p.select = p.index < self.n_head
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		area = lambda q: abs(sum(q[i][0] * q[i - 1][1] - q[i - 1][0] * q[i][1] for i in range(len(q)))) / 2
		head = [p for p in me.polygons if p.index < self.n_head]
		size = math.sqrt(sum(p.area for p in head) / sum(area([uv[i].uv for i in p.loop_indices]) for p in head))
		for p in head:
			k = self.kind[p.vertices[0]]
			s = size * (2.6 if k == Z.EYE else 1.3 if k != Z.BODY else 1.45 if p.center.y > Y_HEAD + 0.05 else 0.4)
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s + Vector((-100 * s, 0))  # kinds of a different scale must not overlap
		for p, corners in zip(list(me.polygons)[self.n_head:], self.shell_uv):
			for i, c in zip(p.loop_indices, corners):
				uv[i].uv = (c[0] + 100, c[1] + 100)
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.003, merge_overlap=True)
		bpy.ops.object.mode_set(mode="OBJECT")
		me = ob.data
		uv = me.uv_layers.active.data
		pl = [p for p in list(me.polygons)[self.n_head:] if self.kind[p.vertices[0]] == PLATE and p.normal.z > 0.3]
		dens = math.sqrt(sum(area([uv[i].uv for i in p.loop_indices]) for p in pl) / sum(p.area for p in pl))
		print(f"texture: {dens * self.TEX_RES:.0f} texels a stud on the plates at {self.TEX_RES}", flush=True)

	def skin(self, ob, arm):
		P = np.array([v.co[:] for v in ob.data.vertices])
		W = {b: np.zeros(len(P)) for b in self.B}
		K, I, T = self.kind, self.idx, self.par
		for s in Z.SIDES:
			W["Lid" + s][(self.side == s) & (K == Z.LID_UP)] = 1
			W["LidLow" + s][(self.side == s) & (K == Z.LID_LOW)] = 1
		W["Head"][(K == Z.BODY) | (K == Z.EYE)] = 1
		m = K == PLATE  # a plate is stiff: one mix of bones for the whole plate
		for b, w in self.trunk_weights(Y_PLATE[np.where(m, I, 0)]).items():
			W[b][m] = w[m]
		m = K == BELLY
		for b, w in self.trunk_weights(P[:, 1]).items():
			W[b][m] = w[m]
		for i, name in enumerate(self.feet):
			W[name][(K == LEG) & (I == i)] = 1
		for i, s in enumerate(Z.SIDES):
			m = (K == ANTENNA) & (I == i)
			w = smoothstep(2.2, 3.8, T)
			W["Antenna" + s][m], W["Antenna" + s + "2"][m] = 1 - w[m], w[m]
			W["Mandible" + s][(K == JAW) & (I == i)] = 1
		for b in self.B:
			g = ob.vertex_groups.new(name=b)
			for i in np.nonzero(W[b] > 0.02)[0]:
				g.add([int(i)], float(W[b][i]), "REPLACE")
		ob.modifiers.new("Armature", "ARMATURE").object = arm
		ob.parent = arm
		self.foot_verts = {name: np.nonzero((K == LEG) & (I == i) & (T > 3.3))[0] for i, name in enumerate(self.feet)}
		self.leg_verts = {name: P[(K == LEG) & (I == i)] for i, name in enumerate(self.feet)}
		self.rest_verts = P

	# -- coat --
	# Dark lacquer with lighter edges, and legs that stand out against it.
	COATS = {
		"RustBrown": dict(coat=rgb(84, 36, 20), deep=rgb(42, 17, 14), pale=rgb(132, 62, 30), side=rgb(104, 44, 22), edge=rgb(186, 84, 30), worn=rgb(226, 138, 70),
			leg=rgb(200, 96, 38), leg2=rgb(44, 20, 16), head=rgb(70, 28, 18), under=rgb(88, 44, 28), iris=rgb(255, 150, 20)),
		"BlackAndGold": dict(coat=rgb(26, 24, 30), deep=rgb(12, 11, 16), pale=rgb(54, 52, 62), side=rgb(32, 29, 34), edge=rgb(232, 164, 34), worn=rgb(255, 216, 110),
			leg=rgb(222, 150, 36), leg2=rgb(34, 26, 24), head=rgb(26, 24, 30), under=rgb(50, 42, 40), iris=rgb(255, 188, 24)),
		"MossGreen": dict(coat=rgb(42, 60, 26), deep=rgb(18, 29, 16), pale=rgb(82, 102, 42), side=rgb(52, 72, 28), edge=rgb(140, 158, 48), worn=rgb(196, 206, 100),
			leg=rgb(152, 148, 58), leg2=rgb(28, 34, 18), head=rgb(36, 52, 24), under=rgb(64, 70, 40), iris=rgb(224, 236, 40)),
		"DarkRed": dict(coat=rgb(96, 12, 18), deep=rgb(42, 6, 12), pale=rgb(152, 28, 30), side=rgb(118, 16, 22), edge=rgb(192, 34, 32), worn=rgb(240, 104, 84),
			leg=rgb(66, 54, 56), leg2=rgb(20, 14, 18), head=rgb(76, 10, 16), under=rgb(80, 28, 26), iris=rgb(255, 60, 24)),
	}

	def rasterize(self, ob, res):
		"""Also keeps, for every texel, which plate or leg it is on and the shell's own parameter."""
		out = Z.Animal.rasterize(self, ob, res)
		me = ob.data
		uvd = me.uv_layers.active.data
		self.t_id, self.t_par = np.zeros((res, res), int), np.zeros((res, res))
		for tri in me.loop_triangles:
			vi = list(tri.vertices)
			if self.kind[vi[0]] < PLATE:
				continue
			uv = np.array([uvd[li].uv[:] for li in tri.loops]) * res - 0.5
			x0, y0 = np.maximum(np.floor(uv.min(0)).astype(int) - 1, 0)
			x1, y1 = np.minimum(np.ceil(uv.max(0)).astype(int) + 1, res - 1)
			px = np.stack([g.ravel() for g in np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))], 1)
			a, v0, v1 = uv[0], uv[1] - uv[0], uv[2] - uv[0]
			den = v0[0] * v1[1] - v1[0] * v0[1]
			if abs(den) < 1e-12:
				continue
			d = px - a
			l1, l2 = (d[:, 0] * v1[1] - v1[0] * d[:, 1]) / den, (v0[0] * d[:, 1] - d[:, 0] * v0[1]) / den
			L = np.stack([1 - l1 - l2, l1, l2], 1)
			ok = (L > -0.02).all(1)
			at = (px[ok][:, 1], px[ok][:, 0])
			self.t_id[at], self.t_par[at] = self.idx[vi[0]], L[ok] @ self.par[vi]
		return out

	def paint_all(self, raster, variant):
		M, K = raster[2], raster[3]
		skin = K[M] != Z.EYE
		self.now = K[M][skin], self.t_id[M][skin], self.t_par[M][skin]
		return Z.Animal.paint_all(self, raster, variant)

	def regions(self, P):
		return np.zeros(len(P))

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		K, I, T = self.now if len(self.now[0]) == len(P) else (np.zeros(len(P), int),) * 3
		col = np.tile(C["coat"], (len(P), 1))
		for kinds, brush in (((Z.BODY, Z.LID_UP, Z.LID_LOW), self.paint_head), ((PLATE,), self.paint_plates), ((LEG,), self.paint_legs),
				((ANTENNA,), self.paint_antennae), ((JAW,), self.paint_jaws), ((BELLY,), self.paint_belly)):
			m = np.isin(K, kinds)
			if m.any():
				col[m] = brush(P[m], N[m], I[m], T[m], C)
		return col

	@staticmethod
	def clouds(P, k=1.0):
		"""Soft mottling, -1..1: large clouds with finer ones in them."""
		q = P @ TURN * 1.6 * k
		q = q + 0.6 * (noise3(P @ TURN * 2.3 * k + 9)[:, None] - 0.5)
		v = 0.5 * noise3(q + 3) + 0.3 * noise3(q[:, [1, 2, 0]] * 2.3 + 17) + 0.2 * noise3(q * 5.1 + 31)
		return np.clip((v - 0.5) * 3.6, -1, 1)

	@staticmethod
	def grain(P, along):
		"""Fine fibres of the shell, -1..1: noise drawn out along the axis `along` (0, 1 or 2)."""
		out = 0
		for f, s, w in ((26, 7, 0.45), (58, 5, 0.35), (105, 9, 0.2)):
			q = np.full(3, float(f))
			q[along] = s
			out = out + w * (noise3(P * q + f) * 2 - 1)
		return np.clip(out * 1.7, -1, 1)

	@staticmethod
	def shell(P):
		"""The fine figure of polished shell, -1..1: soft flecks in two sizes under the gloss."""
		q = P @ TURN
		q = q + 0.05 * (noise3(q * 7 + 5)[:, None] - 0.5)
		return np.clip(1.5 * (noise3(q * 13 + 2) - 0.5) + 1.1 * (noise3(q[:, [2, 0, 1]] * 29) - 0.5) + 0.7 * (noise3(q * 61) - 0.5), -1, 1)

	def paint_plates(self, P, N, k, T, C):
		x, y = P[:, 0], P[:, 1]
		a, p, w = np.abs(x) / WIDTH[k], PITCH[k], WIDTH[k]
		a = np.minimum(a, 1.0)
		front, rear = plate_edges(k, a)
		d = np.maximum(y - rear, 0)
		cloud, fine = self.clouds(P), self.shell(P)
		col = mix(np.tile(C["coat"], (len(P), 1)), C["side"], smoothstep(0.38, 0.7, a))
		col = mix(col, C["deep"], 0.4 * smoothstep(0.1, 0.7, cloud + 0.15 * fine))
		col = mix(col, C["pale"], 0.16 * smoothstep(0.1, 0.7, -cloud + 0.15 * fine))
		# Every plate a shade of its own, darker along the middle of the back.
		col = col * (1 + 0.05 * np.sin(k * 2.4))[:, None]
		col = mix(col, C["deep"], 0.35 * smoothstep(0.32, 0.0, a))
		wave = 0.03 * (noise3(P @ TURN * 2.6) - 0.5) + 0.012 * (noise3(P @ TURN * 11) - 0.5)
		tip = (1 - a) * w * 1.1 + 0.02
		e = np.where(a > 0.6, np.minimum(d, np.maximum(tip, 0)), d) + wave  # distance from the free edge
		# The free edge is bright and hard, broader towards the hooked tips; right behind it the plate is darkest.
		broad = 0.07 + 0.11 * smoothstep(0.45, 1.0, a)
		col = mix(col, C["deep"], 0.7 * smoothstep(broad + 0.2, broad + 0.03, e))
		rim = smoothstep(broad + 0.03, broad - 0.02, e)
		col = mix(col, C["edge"] * (1 + 0.1 * cloud + 0.05 * fine)[:, None], 0.9 * rim)
		tone = 1 + 0.05 * fine
		# Worn rear ridge, broken up softly; the lip under it is dark.
		bare = smoothstep(0.05, 0.015, d) * (T < 0.05)
		col = mix(col, C["worn"], bare * np.clip(0.45 + 0.5 * cloud + 0.3 * fine, 0.05, 0.85))
		col = mix(col, C["deep"], 0.85 * smoothstep(0.1, 0.55, T))
		# Painted light, as on polished armour: a hard narrow glint in a soft one, along each lobe and on the ridges. The game
		# adds its own on top (see `gloss`), but not on every device.
		at = (d + 0.05 * (noise3(P @ TURN * 1.3 + 70) - 0.5)) / p
		crown = 0.8 * np.exp(-(a / 0.24) ** 2) + np.exp(-((a - 0.7) / 0.13) ** 2)
		sheen = crown * (0.4 * np.exp(-((at - 0.62) / 0.2) ** 2) + 0.9 * np.exp(-((at - 0.7) / 0.05) ** 2)) * (N[:, 2] > 0.2)
		sheen = sheen + 0.55 * np.exp(-((a - 0.42) / 0.022) ** 2) * smoothstep(0.1, 0.35, at) * smoothstep(1.0, 0.7, at)
		tone = tone * (1 - 0.3 * np.exp(-((a - 0.5) / 0.05) ** 2)) * (0.9 + 0.14 * smoothstep(0.3, 1.0, N[:, 2]))
		col = col * tone[:, None]
		col = col + (np.array([1.0, 0.97, 0.94]) * 0.22 + 0.3 * C["pale"]) * np.maximum(sheen, 0)[:, None]
		# Shade under the plate in front.
		before = np.maximum(k - 1, 0)
		aw = np.minimum(np.abs(x) / WIDTH[before], 1)
		gap = plate_edges(before, aw)[1] - y
		under = (k > 0) & (np.abs(x) < WIDTH[before])
		shade = np.where(under, smoothstep(0.16, -0.01, gap), 0)
		col = col * (1 - 0.42 * shade)[:, None]
		return mix(col, C["deep"] * 1.3, smoothstep(-0.1, -0.5, N[:, 2]))

	def paint_legs(self, P, N, i, T, C):
		P = np.abs(P)  # left and right share their texture
		cloud, fine = self.clouds(P, 2.0), self.shell(P)
		seg = T - np.floor(T)
		col = mix(np.tile(C["leg"], (len(P), 1)), C["leg2"], 0.3 * smoothstep(0.0, 0.9, cloud))
		col = mix(col, C["leg2"], 0.95 * smoothstep(3.25, 3.7, T))
		col = mix(col, C["leg2"] * 0.8, 0.85 * smoothstep(0.24, 0.06, np.minimum(np.abs(T - 2.02), np.abs(T - 3.02))))
		col = mix(col, C["worn"], 0.3 * smoothstep(0.62, 0.8, seg) * smoothstep(0.93, 0.84, seg))
		col = col * ((1 + 0.07 * fine) * (0.86 + 0.2 * smoothstep(-0.6, 0.8, N[:, 2])))[:, None]
		return mix(col, C["under"] * 1.15, smoothstep(1.75, 1.2, T))  # the thigh runs into the belly

	def paint_antennae(self, P, N, i, T, C):
		seg = T - np.floor(T)
		col = mix(np.tile(C["leg"], (len(P), 1)), C["leg2"], 0.6 * smoothstep(3, 7, T))
		col = mix(col, C["leg2"] * 0.75, 0.7 * smoothstep(0.2, 0.05, np.minimum(seg, 1 - seg)))
		return col * (0.92 + 0.16 * smoothstep(-0.7, 0.8, N[:, 2]) + 0.06 * self.grain(P, 1))[:, None]

	def paint_jaws(self, P, N, i, T, C):
		col = mix(np.tile(C["leg"], (len(P), 1)), C["leg2"] * 0.7, smoothstep(0.9, 2.4, T))
		return col * (0.85 + 0.2 * smoothstep(-0.7, 0.8, N[:, 2]) + 0.06 * self.grain(P, 1))[:, None]

	def paint_belly(self, P, N, i, T, C):
		return np.tile(C["under"], (len(P), 1)) * (1.25 - 0.4 * smoothstep(4.2, 5.2, P[:, 1]) + 0.07 * self.clouds(P) + 0.04 * self.shell(P))[:, None]

	def paint_head(self, P, N, i, T, C):
		q = P - self.H0
		x, y, z = q.T
		cloud, fine = self.clouds(P, 1.6), self.shell(P)
		col = mix(np.tile(C["head"], (len(P), 1)), C["deep"], 0.55 * smoothstep(0.0, 0.8, cloud))
		col = mix(col, C["pale"], 0.35 * smoothstep(0.1, 0.8, -cloud))
		g = z - self.rim(y) + 0.03 * (noise3(P @ TURN * 3) - 0.5)  # height over the shield's rim
		upper = np.maximum(smoothstep(-0.55, -0.2, N[:, 2]) * smoothstep(-0.03, 0.01, z - self.rim(y)), smoothstep(0.56, 0.62, np.abs(x)))  # and the eye stalks
		tone = 1 + 0.06 * fine
		col = mix(col, C["edge"] * (1 + 0.08 * cloud + 0.05 * fine)[:, None], 0.85 * upper * smoothstep(0.1, 0.05, g))
		col = mix(col, C["worn"], smoothstep(0.045, 0.01, z - self.rim(y)) * np.clip(0.4 + 0.35 * cloud + 0.2 * fine, 0.05, 0.7))
		# The face under the shield: paler, with a soft shade between the jaws.
		low = mix(C["under"], C["deep"], 0.4) * (0.88 + 0.1 * cloud + 0.05 * fine)[:, None]
		low = low * (1 - 0.6 * smoothstep(1.4, 0.6, _len((q - [0, 0.44, -0.42]) / [0.18, 0.2, 0.1])))[:, None]
		col = mix(col, low, 1 - upper)
		sheen = 0.6 * np.exp(-((x / 0.36) ** 2 + ((y - 0.46) / 0.17) ** 2)) + 0.5 * np.exp(-((x / 0.24) ** 2 + ((y - 0.5) / 0.075) ** 2))
		sheen = sheen * smoothstep(0.3, 0.8, N[:, 2])
		# Dark ring where the eye sits in its stalk.
		for e in self.eyes.values():
			t = _len(P - e["c"]) / e["r"]
			col = mix(col, C["deep"], 0.8 * smoothstep(1.7, 1.15, t))
			col = mix(col, rgb(16, 10, 12), smoothstep(1.18, 1.11, t))  # as dark as the ball's rim, so that their seam does not show
		tone = tone * (0.9 + 0.14 * smoothstep(-0.3, 0.8, N[:, 2]))
		shade = smoothstep(0.2, 0.04, y) * upper * smoothstep(0.62, 0.5, np.abs(x))
		col = col * (tone * (1 - 0.35 * shade))[:, None]
		return col + (np.array([1.0, 0.97, 0.9]) * 0.22 + 0.3 * C["pale"]) * (sheen * (0.9 + 0.15 * fine))[:, None]

	# -- shine --
	def gloss(self, raster, folder):
		"""The picture that makes it shine in the game (glTF: green roughness, blue metal), the same for all colours."""
		P, N, M, K, S = raster
		k, fine = K[M], self.shell(P[M])
		rough, metal = np.full(len(k), 0.6), np.zeros(len(k))
		for kinds, r, m in (((Z.BODY,), 0.24, 0.3), ((PLATE,), 0.2, 0.35), ((LEG, JAW, ANTENNA), 0.32, 0.1), ((Z.EYE,), 0.08, 0.0), ((Z.LID_UP, Z.LID_LOW), 0.4, 0.0)):
			on = np.isin(k, kinds)
			rough[on], metal[on] = r + (0.05 * fine[on] if r > 0.1 else 0), m
		img = np.zeros((*M.shape, 3))
		img[M] = np.stack([np.ones(len(k)), rough, metal], 1)
		img = Z.dilate(img, M)[::2, ::2]
		path = os.path.join(folder, f"{self.SPECIES}_Gloss.png")
		os.makedirs(folder, exist_ok=True)
		im = bpy.data.images.new("Gloss", len(img), len(img), alpha=False)
		im.colorspace_settings.name = "Non-Color"
		im.pixels.foreach_set(np.concatenate([img, np.ones((*img.shape[:2], 1))], -1).astype(np.float32).ravel())
		im.filepath_raw, im.file_format = path, "PNG"
		im.save()
		self.shine = im

	def make_texture(self, raster, variant, folder):
		if variant == self.VARIANTS[0] or not hasattr(self, "shine"):
			self.gloss(raster, folder)
		return super().make_texture(raster, variant, folder)

	def make_material(self, path):
		mat = super().make_material(path)
		nt = mat.node_tree
		bsdf = nt.nodes["Principled BSDF"]
		bsdf.inputs["Specular IOR Level"].default_value = 0.5
		tex, split = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeSeparateColor")
		tex.name, tex.image = "Shine", self.shine
		nt.links.new(tex.outputs["Color"], split.inputs["Color"])
		nt.links.new(split.outputs["Green"], bsdf.inputs["Roughness"])
		nt.links.new(split.outputs["Blue"], bsdf.inputs["Metallic"])
		return mat

	def eye_look(self, variant):
		"""Black glass beads without iris or pupil, as on the big model Alex sent."""
		return dict(iris=rgb(13, 9, 11), pupil=20, ring=60, slit=1.0, ball=rgb(9, 6, 8))

	# -- movement --
	def shape(self, clip, t, f):
		"""One frame. heading, pitch, roll: degrees as functions of y along the rest body; at: (x, z) of the Hips off
		their rest place; head: (yaw, pitch, roll) on top of the neck's; feel: (swing out, lift, bend) of the left and right
		antenna; jaw: how far the mandibles open (degrees); splay: how far the feet stand out."""
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		q = lambda *p: spline(f, p)
		zero = lambda y: 0 * y
		out = dict(heading=zero, pitch=zero, roll=zero, at=(0, 0), head=(0, 0, 0), feel=((0, 0, 0), (0, 0, 0)), jaw=0, splay=0, wiggle=0, taps=lambda name: ())
		tap = lambda every: lambda name: [2 + (self.own(name, 6) + i) * every for i in range(int((self.CLIPS[clip] - 11) / every))]
		if clip in self.GAITS:
			k = {"Walk": 1.0, "Run": 1.3, "Flee": 1.5}[clip]
			wv = {"Walk": 1.0, "Run": 1.0, "Flee": 1.0}[clip]
			out.update(
				heading=lambda y: 5.0 * k * np.sin(TAU * (y / 11 + wv * t)) * (0.6 + 0.4 * smoothstep(-1, -5, y) + 0.3 * smoothstep(1, 5, y)),
				pitch=lambda y: 1.3 * k * np.sin(TAU * (y / 5.5 - t)),
				at=(0.09 * k * s(1, 0.1), 0.015 * k * s(2)),
				head=(-3 * k * s(1, 0.45), 2 * k * s(1, 0.2), 0), jaw={"Walk": 8, "Run": 14, "Flee": 20}[clip] + 6 * s(1))
			if clip == "Walk":
				out["feel"] = ((7 * s(1), 9 * s(1, 0.2), 8 * s(1, 0.4)), (7 * s(1, 0.5), 9 * s(1, 0.7), 8 * s(1, 0.9)))
			else:  # laid back
				out["feel"] = tuple((28 + 4 * s(1, p), 6 * s(1, p), 14) for p in (0, 0.5))
		elif clip == "Idle":
			z = lambda n, ph=0.0: s(n, ph) - math.sin(TAU * ph)  # 0 at the start, where Startle takes over
			br = 0.5 - 0.5 * math.cos(TAU * 2 * t)
			look = q((0, 0), (14, 0), (24, 9), (38, 9), (50, -7), (62, -7), (72, 0))
			out.update(taps=tap(30), at=(0, 0.03 * br), pitch=lambda y: 0.5 * br * np.sin(TAU * y / 9), heading=lambda y: look * 0.3 * smoothstep(3, 5, y) + 2.5 * s(1) * smoothstep(-3, -5.5, y),
				head=(look * 0.75, 2.5 * s(2, 0.1), 2 * s(1, 0.2)), jaw=12 * pulse(t, 0.3, 0.05) + 12 * pulse(t, 0.4, 0.05),
				feel=((12 * z(2) + 6 * z(3, 0.2), 14 * z(3, 0.1) + 6 * z(1), 12 * z(4, 0.3)), (12 * z(1, 0.3) + 7 * z(3, 0.6), 14 * z(2, 0.45) + 7 * z(5), 12 * z(3, 0.1))))
		elif clip == "Graze":
			out["taps"] = tap(40)
			down = 1.0 - 0.18 * pulse(t, 0.62, 0.12)
			chew = 0.5 - 0.5 * math.cos(TAU * 12 * t)
			move = 7 * s(1)
			feel = lambda ph: max(0.0, s(6, ph)) ** 2
			out.update(pitch=lambda y: -6.5 * down * smoothstep(3.1, 4.6, y) + 0.5 * s(2) * np.sin(TAU * y / 9), heading=lambda y: move * smoothstep(3, 5, y), at=(0, 0.02 * s(2)),
				head=(move * 0.9, -6 * down + 1.6 * chew, 2 * s(1, 0.2)), jaw=25.6 * chew * (1 - pulse(t, 0.62, 0.1)),
				feel=((7 * s(2), 24 - 20 * feel(0), 9 * s(3)), (7 * s(2, 0.4), 24 - 20 * feel(0.5), 9 * s(3, 0.4))))
		elif clip == "Startle":
			up = q((0, 0), (3, -0.08), (9, 0.95), (12, 1), (20, 0.95), (28, 0.12), (33, 0))
			shake = up * math.sin(f * 1.5)
			out.update(pitch=lambda y: up * np.interp(y, [-0.9, 0.3, 1.4, 2.6, 3.6, 4.6, 5.4], [0, 14, 40, 66, 74, 52, 24]), heading=lambda y: 5 * shake * smoothstep(1, 4, y),
				at=(0, -0.1 * max(up, 0)), head=(6 * shake, -30 * up, 0), jaw=47.6 * max(up, 0), splay=0.12 * max(up, 0), wiggle=max(up, 0),
				feel=((-14 * up, 26 * up + 6 * shake, -12 * up), (-14 * up, 26 * up - 6 * shake, -12 * up)))
		elif clip == "Struggle":
			b = 0.5 + 0.5 * s(2)
			out.update(heading=lambda y: 17 * np.sin(TAU * (y / 9.5 + t)) * smoothstep(0.3, 3.5, np.abs(y - Y0)),
				roll=lambda y: 8 * np.sin(TAU * (y / 13 + t + 0.15)) * (0.4 + 0.6 * smoothstep(0.5, 4, np.abs(y - Y0))) * (1 - 0.65 * smoothstep(-2.5, -5, y)),
				pitch=lambda y: 24 * b * smoothstep(0.6, 3.2, y) * smoothstep(6.2, 4.2, y) - 22 * (1 - b) * smoothstep(-1.8, -4.2, y),
				at=(0.14 * s(1, 0.2), 0.1 + 0.05 * s(2, 0.2)), head=(15 * s(1, 0.6), 8 * s(2, 0.3), 9 * s(1)), jaw=21 + 15 * s(3), wiggle=1,
				feel=((14 * s(2), 18 * s(2, 0.2), 16 * s(2, 0.4)), (14 * s(2, 0.5), 18 * s(2, 0.7), 16 * s(2, 0.9))))
		elif clip == "Exhausted":
			br = 0.5 - 0.5 * math.cos(TAU * 3 * t)
			out.update(taps=tap(24), at=(0, -0.17 + 0.07 * br), pitch=lambda y: -4.5 * smoothstep(2.6, 4.6, y) - 1.6 * br * smoothstep(1.5, 4, y) + 2.2 * br * smoothstep(-2, -4.5, y) + 1.5 * smoothstep(-2, -4.5, y),
				heading=lambda y: 4 * np.sin(TAU * y / 12 + 0.6), roll=lambda y: 0.8 * s(1) + 0 * y, head=(6 + s(1), 1 + 3 * br, 4), jaw=12.8 + 12.8 * br, splay=0.24,
				feel=((14 + 2 * s(1), -8 - 3 * br, 8), (20 + 2 * s(1, 0.3), -8 - 3 * br, 10)))
		return out

	def trunk(self, S):
		"""Joints and turns of the trunk bones for a `shape`: {bone: (joint, turn)}, and those of the Head joint."""
		ds = 0.05
		start = Vector((S["at"][0], Y0, AXIS + S["at"][1]))
		out = {}

		def turn(y):
			h, p, r = (float(np.asarray(S[k](np.array(float(y))))) for k in ("heading", "pitch", "roll"))
			return Rz(-h) @ Rx(p) @ Ry(r)
		for ys, names, sign in ((Y_FWD, FWD, 1), (Y_BACK, BACK, -1)):
			p = start.copy()
			for i, (b, n) in enumerate(names):
				R = turn((ys[i] + ys[i + 1]) / 2)
				out[b] = (p.copy(), R)
				p = p + R @ Vector((0, sign * n, 0))
			if sign > 0:
				out["Head"] = (p, turn(Y_HEAD))
		return out

	def pose(self, clip, f):
		if clip == "Squint":
			return Z.Animal.pose(self, clip, f)
		n = self.CLIPS[clip]
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		S = self.shape(clip, t, t * n)
		rig, basis, P = self.rig, {}, {"Root": self.rig.rest["Root"]}

		def put(b, origin, turn):
			M = (turn @ rig.rest[b].to_3x3()).to_4x4()
			M.translation = Vector(origin)
			basis[b] = rig.frame0(P, b).inverted() @ M
			P[b] = M
		bones = self.trunk(S)
		for b in [b for b, _ in FWD] + [b for b, _ in BACK]:
			put(b, *bones[b])
		yaw, pitch, roll = S["head"]
		p, R = bones["Head"]
		put("Head", p, R @ Rz(-yaw) @ Rx(pitch) @ Ry(roll))
		for (s, sx), (swing, lift, bend) in zip(Z.SIDES.items(), S["feel"]):
			one, two = "Antenna" + s, "Antenna" + s + "2"
			for _ in range(40):  # it rests on the ground, not in it
				for b, turn in ((one, Rz(-sx * swing) @ Rx(lift)), (two, Rz(-sx * swing * 0.6) @ Rx(bend))):
					basis[b] = rig.basis(b, turn)
					P[b] = rig.frame0(P, b) @ basis[b]
				C = P[two] @ rig.rest[two].inverted()
				if min((C @ Vector(p)).z for p in self.feelers[s][3:]) > 0.05:
					break
				lift, bend = lift + 0.7, bend + 1.4
			jaw, up = "Mandible" + s, 0
			while True:  # its point stays over the ground too
				basis[jaw] = rig.basis(jaw, Rx(up) @ Rz(-sx * S["jaw"]))
				C = rig.frame0(P, jaw) @ basis[jaw] @ rig.rest[jaw].inverted()
				if up >= 15 or min((C @ Vector(p)).z for p in self.pincers[s]) > 0.02:
					break
				up += 0.5
		for name, L in self.feet.items():
			put(name, *self.leg(clip, t, S, P, name, L))
		return basis

	@staticmethod
	def own(name, n):
		"""A number of a leg's own, 0..1, always the same: n tells its habits apart."""
		return (math.sin(int(name[4:]) * 12.9898 + (37.7 if name[3] == "R" else 0) + n * 78.233) * 43758.5453) % 1.0

	def habit(self, g, name, k):
		"""(phase, duty, exc, lift) of a leg in a gait: a wave runs along each side, the two sides out of step, and every
		leg is a little early or late, with a longer or shorter step. exc / duty stays, or the foot would slide."""
		own = [2 * self.own(name, n) - 1 for n in range(3)]
		step = 1 + 0.13 * own[1]
		return -g["waves"] * k / len(LEGS_OF) + (0.42 if name[3] == "R" else 0) + 0.075 * own[0], g["duty"] * step, g["exc"] * step, g["lift"] * (1.25 + 0.5 * own[2])

	def leg(self, clip, t, S, P, name, L):
		"""Hip and turn of a leg. On the ground its foot stays where it is put."""
		C = P[L["parent"]] @ self.rig.rest[L["parent"]].inverted()
		hip, carried = C @ L["hip"], C @ L["foot"]
		F = L["foot"] + Vector((L["sx"] * S["splay"], 0, 0))
		g, air = self.GAITS.get(clip), 0.0
		if g is not None:
			phase, duty, exc, lift = self.habit(g, name, L["k"])
			u = (t - phase) % 1.0
			if u < duty:
				F.y += exc * (0.5 - u / duty)
			else:
				v = (u - duty) / (1 - duty)
				# The swing leaves and lands at the speed of the ground, so the foot does not jerk.
				c = -exc * (1 - duty) / duty
				F.y += (2 * v ** 3 - 3 * v ** 2 + 1) * -exc / 2 + (v ** 3 - 2 * v ** 2 + v) * c + (-2 * v ** 3 + 3 * v ** 2) * exc / 2 + (v ** 3 - v ** 2) * c
				F.z += lift * math.sin(math.pi * v) ** 1.2
				# Lifted, it swings out as far as the leg is long, so that the knee stays under the plate.
				d = F - hip
				far = math.sqrt(max((carried - hip).length ** 2 - d.y ** 2 - d.z ** 2, 0))
				F.x += L["sx"] * max(0.0, min(far - abs(d.x), 0.12)) * math.sin(math.pi * v)
		elif carried.z > 0:  # the body takes it off the ground, and it stays at its own hip
			# In the air every leg claws about at a pace of its own, spread out past the plates.
			w = air = ease(min(1.0, carried.z / 0.14))
			a, b, n = self.own(name, 3), self.own(name, 4), 2 + int(3 * self.own(name, 5))
			beat = Vector((L["sx"] * (0.3 + 0.16 * math.sin(TAU * (n * t + b))), 0.42 * math.sin(TAU * (n * t + a)), 0.1 + 0.12 * math.sin(TAU * (n * t + b)))) * S["wiggle"]
			F = F.lerp(carried + C.to_3x3() @ beat, w)
			F.z = max(F.z, 0)
		for at in S["taps"](name):  # it lifts, feels about and is put back where it was
			v = (t * self.CLIPS[clip] - at) / 9
			if 0 < v < 1:
				F += Vector((L["sx"] * 0.05, 0.16 * math.sin(TAU * v), 0.17)) * math.sin(math.pi * v)
		R0 = C.to_3x3()
		q = (carried - hip).rotation_difference(F - hip)
		R = q.to_matrix() @ R0
		p = F - R @ (L["foot"] - L["hip"])
		# The foot's lowest point rests on the ground, however the leg is turned.
		V = self.rest_verts[self.foot_verts[name]] - np.array(L["hip"])
		p.z += F.z - float((V @ np.array(R).T)[:, 2].min()) - p.z
		p = p.lerp(hip, air)
		# Where the knee would come up through the plates, the leg leans in and down over its foot, into the belly;
		# in the air it turns down at the hip.
		for _ in range(24 if air > 0.5 else 12):
			over = self.poke(name, L, P, p, R) + 0.045
			if over < 0.004:
				break
			lean = Matrix.Rotation((1 if air > 0.5 else -1) * L["sx"] * min(over * 1.6, 0.06), 3, C.to_3x3() @ Vector((0, 1, 0)))
			at = p + R @ (L["foot"] - L["hip"])
			R = lean @ R
			p = at + lean @ (p - at)
			p.z += F.z - float((V @ np.array(R).T)[:, 2].min()) - p.z
			p = p.lerp(hip, air)
		low = float(((self.leg_verts[name] - np.array(L["hip"])) @ np.array(R).T)[:, 2].min()) + p.z
		p.z -= min(low, 0)  # a leg that is laid flat rests on its shin
		return p, R

	# -- checks and pictures --
	def poke(self, name, L, P, p, R):
		"""How far (studs) a leg with its hip at p and turned by R sticks out on top of the plates (less than 0: covered)."""
		par = L["parent"]
		M = self.rig.rest[par] @ P[par].inverted()
		V = (self.leg_verts[name] - np.array(L["hip"])) @ np.array(R).T + np.array(p)
		V = V @ np.array(M.to_3x3()).T + np.array(M.translation)
		high = -9.0
		for k in range(max(L["k"] - 2, 0), min(L["k"] + 3, N_PLATES)):
			a = np.abs(V[:, 0]) / WIDTH[k]
			b = np.minimum(a, 1)
			front, rear = plate_edges(np.full(len(V), k), b)
			on = (a < 0.99) & (V[:, 1] < front) & (V[:, 1] > rear)
			if on.any():
				z = plate_top(k, b) + plate_slope(k, b) * (V[:, 1] - Y_PLATE[k])
				high = max(high, float((V[:, 2] - z)[on].max()))
		return high

	def through(self, clip):
		"""The worst `poke` of a clip, and where: (height, frame, leg)."""
		worst = (-9.0, 0, "")
		for f in range(self.CLIPS[clip] + 1):
			P = self.rig.fk(self.pose(clip, f))
			for name, L in self.feet.items():
				M = P[name] @ self.rig.rest[name].inverted()
				worst = max(worst, (self.poke(name, L, P, M @ L["hip"], M.to_3x3()), f, name))
		return worst

	def motion_checks(self, arm, ob, errors):
		Z.Animal.motion_checks(self, arm, ob, errors)
		# Feet: which vertices belong to which foot (an export splits vertices, so they are found by place and bone).
		rest = np.array([v.co[:] for v in ob.data.vertices])
		names = {g.index: g.name for g in ob.vertex_groups}
		own = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in ob.data.vertices])
		for clip, g in self.GAITS.items():
			assign(arm, find_action(clip))
			V = []
			for f in range(self.CLIPS[clip] + 1):
				bpy.context.scene.frame_set(f)
				V.append(Z.eval_verts(ob))
			v, slip, side, down = Z.ground_speed(g, self.CLIPS[clip]) / FPS, 0.0, 0.0, []
			for name in self.feet:
				m = (own == name) & (rest[:, 2] < 0.09)
				z = np.array([c[m][:, 2].min() for c in V])
				at = np.array([c[m].mean(0) for c in V])
				both = (z[:-1] < 0.004) & (z[1:] < 0.004)
				down.append(z[:-1] < 0.004)
				step = np.diff(at, axis=0)[both]
				slip, side = max(slip, float(np.abs(step[:, 1] + v).max())), max(side, float(np.abs(step[:, 0]).max()))
			down = np.sum(down, 0)
			print(f"{self.SPECIES} {clip}: {v * FPS:.2f} studs/s, planted feet slip {slip:.4f} along and {side:.4f} across a frame, {down.min()} to {down.max()} of {len(self.feet)} feet down", flush=True)
			if max(slip, side) > 0.03:
				errors.append(f"{clip}: feet slide ({slip:.3f}, {side:.3f})")
		assign(arm, find_action("Idle"))

	def view(self, name):
		c = np.array([0, 0.3, 0.6])
		d = Z.unit(dict(side=(1, 0.02, 0.16), q=(0.72, 0.8, 0.42), front=(0.02, 1, 0.22), top=(0.01, 0.01, 1), back=(0.6, -0.75, 0.42))[name])
		far = {"side": 19, "top": 20.5, "front": 14}.get(name, 17.5)
		return Z.camera(tuple(c + d * far), tuple(c), lens=45)

	CLOSE = (((0, 5.9, 0.85), (0.5, 1, 0.3), 5.0), ((0, 5.9, 0.8), (0.02, 1, 0.04), 4.6), ((0, 5.8, 0.8), (1, 0.15, 0.08), 4.6), ((0, 5.4, 1), (0.02, 0.15, 1), 5.5),
		((0.8, 1.4, 1.1), (0.9, 0.35, 0.75), 4.2), ((1.1, 0.5, 0.5), (1, 0.1, 0.05), 3.4), ((0, -4.8, 0.9), (0.6, -0.8, 0.6), 5.5), ((0, 0, 0.8), (0.75, 0.9, 0.5), 17))

	def previews(self):
		super().previews()
		self.lineup()

	def lineup(self):
		"""The four colours side by side: in the shared picture a body this long runs out of the frame."""
		Z.render_setup((1600, 640), 16)
		for i, v in enumerate(self.VARIANTS):
			self.load(os.path.join(Z.OUT_ANIMALS, f"{self.SPECIES}_{v}.glb"), ((i - 1.5) * 5.0 - 2.0, 0, 0), -160)
		Z.camera((0, -31, 13), (0, -0.6, 0.5), lens=46)
		Z.render(os.path.join(Z.OUT_PREV, "arthropleura_lineup.png"))

	def close_ups(self, out, w=800, h=640, shots=None):
		sc = bpy.context.scene
		sc.render.resolution_x, sc.render.resolution_y = w, h
		bpy.data.objects["Ground"].data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.38, 0.32, 1)
		tiles = []
		for i, (c, d, far) in enumerate(shots or self.CLOSE):
			Z.camera(tuple(np.array(c) + Z.unit(d) * far), tuple(c), lens=48)
			tiles.append(f"/tmp/work_arthropleura/_{os.getpid()}_{i}.png")
			Z.render(tiles[-1])
		Z.grid_tiles(tiles, w, h, 2, out)
		for p in tiles:
			os.remove(p)

	def draft(self, args):
		if "--fast" in args:
			self.TEX_RES = 1024
		super().draft(args)
		for clip in self.CLIPS:
			if clip != "Squint":
				print(f"{clip}: a leg reaches {self.through(clip)[0]:+.3f} over the plates", flush=True)
		if "--close" in args:
			variant = args[args.index("--variant") + 1].split(",")[-1] if "--variant" in args else self.VARIANTS[0]
			b = self.pose("Idle", 0)
			for pb in self.arm.pose.bones:
				pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))
			os.makedirs("/tmp/work_arthropleura", exist_ok=True)
			self.close_ups(f"/tmp/z6/Arthropleura/close_{variant}.png")


if __name__ == "__main__":
	Z.main(Arthropleura)
