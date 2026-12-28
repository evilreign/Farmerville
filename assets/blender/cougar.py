"""Farmerville cougar generator (Blender 5.x, run as a Python module).

    python assets/blender/cougar.py --preview     # options in zone6_common.py

One mesh, rig and set of clips; four coats: Tawny, Grey, Red, Dark. The lion's pipeline (lion.py: mouth, painted hair, tufts)
on the big cats' legs (cat_legs.py) with a body, a head and a long tail of its own.

Measured on photos, as shares of the shoulder height: hips 1.08, chest to rump 1.5, trunk depth 0.53, head length 0.32,
forearm 0.16 thick, tail 1.2 long and 0.09 to 0.1 thick to its end, ears 0.14 high. Of the width of the face: eyes 0.42 apart,
0.34 from the eyes down to the nose, 0.12 from the nose to the lips, 0.62 from the eyes to the chin, muzzle 0.55 wide.

3.6 studs at the shoulder, about 8.3 long with the tail and 4.4 to the ears.
Clips (24 fps): Idle 72, Walk 34 (a low stalk: the shoulder blades slide, the head stays level), Run 15 (a stretching gallop),
Graze 96, Startle 36 (flinch, spring back, hiss), Flee 12, Struggle 26 (rearing and swatting), Exhausted 72, Squint 48.
"""

from __future__ import annotations

import copy
import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_legs  # noqa: E402
import lion  # noqa: E402
import zone6_common as Z  # noqa: E402
from big_cat import torso_w  # noqa: E402
from lion import EARS, GAPE, TOOTH, Lion  # noqa: E402
from zone6_common import (SIDES, TAU, Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,  # noqa: E402
	sd_polyline, sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

# All in design units (K studs each): the withers are 3.0 high.
NECK_A, NECK_B = np.array((0, 1.25, 2.5)), np.array((0, 1.93, 2.96))
TAIL = [(-1.78, 2.92), (-2.06, 2.72), (-2.27, 2.3), (-2.41, 1.82), (-2.57, 1.32), (-2.83, 0.88), (-3.2, 0.62), (-3.62, 0.62), (-3.98, 0.82)]
TAIL_S = (0.0, 0.15, 0.31, 0.48, 0.65, 0.82, 1.0)  # where Tail1 to Tail6 start and end
# The head is drawn in its own units, HEAD_S design units each.
HEAD_S, HEAD_FROM, HEAD_TO = 1.0, np.array((0, 2.0, 2.92)), np.array((0, 2.04, 3.07))
NOSE = np.array((0, 2.83, 2.79))
HINGE = np.array((0, 2.34, 2.56))  # of the jaw, head units
EAR_R = np.array((0.15, 0.075, 0.165))
TONGUE = 6  # another vertex kind next to the lion's TOOTH and EARS
CANINES = (((0.082, 2.675, 2.665), (0.072, 2.64, 2.535), 0.028), ((0.062, 2.675, 2.555), (0.061, 2.678, 2.65), 0.025))  # upper, lower: root, tip, radius


def to_head(P):
	return (P - HEAD_TO) / HEAD_S + HEAD_FROM


def from_head(p):
	return tuple((np.asarray(p) - HEAD_FROM) * HEAD_S + HEAD_TO)


def lips_z(q):
	"""Height of the closed lips: highest under the nose, down along the pads, up again to the corners."""
	return 2.612 - 0.2 * np.clip(np.abs(q[:, 0]) - 0.02, 0, 0.12) + 0.03 * smoothstep(2.66, 2.46, q[:, 1])


def gaits():
	G = copy.deepcopy(cat_legs.LION_GAITS)
	W, R, F = G["Walk"], G["Run"], G["Flee"]
	W.update(frames=34)
	W["body"].update(z=(-0.19, (2, 0.018, 0.06)), hip=(-0.06, (2, 0.02, 0.33)), roll=4.5, yaw=6, neck=-30, head=26)
	W["front"].update(elbow=[(0, 146), (0.3, 134), (0.75, 138), (1, 134), (1.4, 112), (1.8, 142)])
	# The gallop is all stretch: the hind paws come down well behind the forepaws and swing low, so the hind legs never fold
	# up under the belly, and the hips ride high to keep them long.
	R.update(frames=15, exc=2.25, duty=0.28)
	R["back"].update(centre=-0.2, lift=0.2)
	R["front"].update(centre=0.02)
	R["body"].update(pelvis=(1, (1, 8, 0.94)), tuck=(0.02, (1, 0.06, 0.94)), hip=(0.07, (1, 0.05, 0.62)), neck=-14, head=12)
	F.update(frames=12, exc=2.4, duty=0.26)
	F["back"].update(centre=-0.22, lift=0.24)
	F["front"].update(centre=0.02)
	F["body"].update(pelvis=(1, (1, 9.5, 0.94)), tuck=(0.02, (1, 0.07, 0.94)), hip=(0.07, (1, 0.055, 0.62)), neck=-18, head=16)
	return G


# Hind legs longer than the lion's, the hips above the withers; softer, rounder flesh on finer bones.
SHAPE = dict(cat_legs.LIONESS, x=0.36,
	back=dict(top=(-1.3, 2.52), knee=(-1.0, 1.56), joint=(-1.62, 0.74), foot=(-1.52, 0.2), ground=-1.42),
	haunch=(0.29, 0.6, 0.72), haunch_x=0.3, thigh=(0.39, 0.25), ham=(0.31, 0.17), calf=(0.21, 0.115), shin=(0.18, 0.112),
	shoulder=(0.23, 0.39, 0.62), shoulder_x=0.35, triceps=(0.18, 0.33, 0.4), arm=(0.24, 0.19), forearm=(0.21, 0.24, 0.4), bone=(0.182, 0.15),
	wrist=(0.16, 0.175, 0.15), front_paw=(0.245, 0.32, 0.175), back_paw=(0.23, 0.305, 0.168), toe=0.098)


class Cougar(Lion):
	SPECIES = "Cougar"
	VARIANTS = ["Tawny", "Grey", "Red", "Dark"]
	K = 1.2
	MANE = False
	VOXEL = 0.022
	# Modelling on the face, over the parts: soft bumps (+) and hollows (-) as (middle, reach, height), head units, for x > 0.
	RELIEF = (
		((0.11, 2.575, 3.0), (0.045, 0.08, 0.075), -0.03),  # the inner corner of the eye, beside the bridge
		((0.0, 2.47, 3.19), (0.035, 0.16, 0.13), -0.014),  # the furrow of the forehead
		((0.235, 2.53, 2.8), (0.07, 0.07, 0.075), -0.03),  # under the cheek bone, behind the whisker pad
		((0.3, 2.42, 2.915), (0.07, 0.12, 0.05), 0.018),  # the cheek bone
		((0.0, 2.86, 2.64), (0.02, 0.1, 0.08), -0.022),  # the groove between the pads
		((0.0, 2.76, 2.5), (0.075, 0.06, 0.05), 0.016),  # the chin
	)
	EAR = np.array((0.3, 2.06, 3.27))  # the right ear, head units
	EAR_S = 0.98
	TRIS = 4230
	UV_ANGLE = 42
	TUFTS = 1660
	SIZE = ((1.1, 2.0), (7.9, 8.7), (4.1, 4.7))
	MAX_TRIS = 9500
	CAT, GAIT = SHAPE, gaits()
	SLIDE = 0.27
	CLIPS = cat_legs.clips(GAIT, {"Idle": 72, "Graze": 96, "Startle": 36, "Struggle": 26, "Exhausted": 72})
	GAITS0 = cat_legs.gaits(GAIT)
	WIDE = 0
	LID_KIT = dict(cover=0.36, rise=0.2, angry=3, crease=0, thick=(1.1, 1.035), lash=4, strip=0.68)
	hard = None  # while skinning: 1 lower teeth and tongue, 0 upper teeth, -1 the rest

	def __init__(self, voxel_scale=1.0):
		k = self.K
		self.GAITS = {c: dict(g, exc=g["exc"] * k, lift=g["lift"] * k) for c, g in self.GAITS0.items()}
		self.TOE, self.HEEL, self.SHIFT_MAX, self.SOLE = 0.28 * k, -0.2 * k, 0.2 * k, 0.42 * k
		self.LO, self.HI = (-1.2 * k, -4.5 * k, -0.06), (1.2 * k, 3.3 * k, 4.1 * k)
		self.SNOUT_Y, self.SNOUT_MAX = 2.7 * k, 0.45 * k
		self.EYE = dict(r=0.091 * HEAD_S * k, sink=0.72, origin=tuple(k * v for v in from_head((0.132, 2.2, 3.075))), aim=(0.12, 1, 0), gaze=(0.27, 0.96, -0.02))
		self.LID = dict(open=20, low=-35, close=15, low_close=24, angry=5)
		self.NECK = dict(at=(0, 1.62 * k, 2.76 * k), axis=(0, 0.87, 0.5), reach=1.6 * k)
		self.HEAD_LOOK = (0, -0.22 * k, -0.12 * k, 1.45 * k)
		Z.Animal.__init__(self, voxel_scale)
		self.LOCKS = []

	def make_eye(self, sx):
		"""Slanted like a cat's, but less than the lion's, which looks cross on this smooth face."""
		e = Z.Animal.make_eye(self, sx)
		a = math.radians(19) * sx
		u, s = e["u"], e["s"]
		e["u"], e["s"] = math.cos(a) * u - math.sin(a) * s, math.cos(a) * s + math.sin(a) * u
		return e

	def almond(self, q, e):
		"""(outwards, up, over) of points q round the eye, in eye radii: over is how far outside the eye's outline they lie (< 0:
		inside). A flat arch above, a fuller curve below, a point at each corner, the inner one drawn down to the nose."""
		out, up = q @ e["s"] * np.sign(e["s"][0] * e["sx"]), q @ e["u"]
		w = np.clip(np.abs(out) / 0.78, 0, 1.6)
		up = up + 0.12 * smoothstep(-0.35, -0.8, out)
		return out, up, np.maximum(up - 0.31 * (1 - w ** 2.4), -0.54 * (1 - w ** 2.2) - up)

	def paint_kit_ball(self, col, p, k, m, e, L):
		"""A real cougar's eye: a round pale iris with a small round pupil nearly fills a black-rimmed almond. The skin goes on beyond it."""
		q = p[m] - e["c"]
		q = q / _len(q)[:, None]
		out, up, over = self.almond(q, e)
		c = np.tile(L["ball"], (len(q), 1))
		x, z = out - 0.02, up + 0.06
		d = np.hypot(x, z)  # from the middle of the iris
		iris = L["iris"] * (1.0 - 0.4 * smoothstep(0.05, 0.42, up) + 0.12 * smoothstep(-0.1, -0.45, up))[:, None]  # the lid's shadow above, light below
		iris = iris * (1 + 0.035 * np.sin(17 * np.arctan2(z, x)) * smoothstep(0.2, 0.4, d))[:, None]  # fine rays
		iris = mix(iris, iris * 0.45, smoothstep(0.46, 0.6, d))
		c = mix(c, iris, smoothstep(0.6, 0.55, d))
		c = mix(c, rgb(16, 13, 14), smoothstep(0.225, 0.185, d))
		c = mix(c, rgb(250, 250, 246), smoothstep(0.08, 0.05, np.hypot(x + 0.12, z - 0.17)))
		c = mix(c, L["ball"] * 0.7, smoothstep(-0.05, 0.0, over))
		around = np.nonzero((k == Z.BODY) & (_len(p - e["c"]) < 2 * e["r"]) & (_len(p - e["c"]) > e["r"]))[0]
		skin = around[self.almond((p[around] - e["c"]) / e["r"], e)[2] > 0.3]  # clear of the black rim
		far = np.nonzero(over > 0.06)[0]
		for i in range(0, len(far), 256):
			j = far[i:i + 256]
			near = np.argpartition(_len((e["c"] + 1.05 * e["r"] * q[j])[:, None] - p[skin][None]), 24, 1)[:, :24]
			c[j] = mix(c[j], col[skin[near]].mean(1), smoothstep(0.08, 0.2, over[j]))
		col[m] = np.where((q @ e["f"] > 0)[:, None], c, L["ball"])

	def lid_colour(self, near, far):
		return mix(near, far, 0.3) * 0.96  # the skin's own colour: a shut lid is part of the face

	def paint_kit_lid(self, col, p, k, e, lid, edge, L):
		"""With the coat's fine hair on it, combed outwards."""
		c = super().paint_kit_lid(col, p, k, e, lid, edge, L)
		c = mix(c, np.median(c, 0) * 0.62, 0.9 * smoothstep(self.kit["lash"] + 1, 1, np.where(edge < -40, edge + 360, edge)))  # a soft lash line: it shows on the brow as the lid comes out
		q = p[lid] / self.K
		way = np.tile(e["s"] * np.sign(e["s"][0] * e["sx"]) + 0.5 * e["u"], (len(q), 1))
		n = unit(q - e["c"] / self.K) if len(q) == 1 else (q - e["c"] / self.K) / _len(q - e["c"] / self.K)[:, None]
		return c * (1 + 0.13 * Z.fur_strands(q, n, way, 0.012, 0.09, 9))[:, None]

	# -- anatomy --
	def tail(self):
		x = np.linspace(0, len(TAIL) - 1, 33)
		out = np.array([[0, spline(v, [(i, p[0]) for i, p in enumerate(TAIL)]), spline(v, [(i, p[1]) for i, p in enumerate(TAIL)])] for v in x])
		L = np.concatenate([[0], np.cumsum(_len(np.diff(out, axis=0)))])
		S = L / L[-1]
		return out, np.interp(S, [0, 0.12, 0.45, 0.8, 0.95, 1], [0.165, 0.142, 0.15, 0.15, 0.132, 0.085]), S

	def bones(self):
		pts, _, S = self.tail()
		at = lambda s: tuple(np.interp(s, S, pts[:, i]) for i in range(3))
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -1.32, 2.56), (0, -0.4, 2.52), "Root"),
			"Spine": ((0, -0.4, 2.52), (0, 0.5, 2.5), "Hips"),
			"Chest": ((0, 0.5, 2.5), tuple(NECK_A), "Spine"),
			"Neck": (tuple(NECK_A), tuple(NECK_B), "Chest"),
			"Head": (tuple(NECK_B), (0, 2.75, 3.0), "Neck"),
			"Jaw": (from_head(HINGE), from_head((0, 2.82, 2.56)), "Head"),
		}
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			B["Ear" + s] = (from_head(c - np.array((sx * 0.05, 0, 0.12))), from_head(c + np.array((sx * 0.06, 0, 0.2))), "Head")
		B.update(self.leg_bones())
		n = len(TAIL_S) - 1
		for i in range(n):
			B[f"Tail{i + 1}"] = (at(TAIL_S[i]), at(TAIL_S[i + 1]), "Hips" if i == 0 else f"Tail{i}")
		d = [np.subtract(B[f"Tail{i + 1}"][1], B[f"Tail{i + 1}"][0]) for i in range(n)]
		self.down0 = [math.degrees(math.atan2(-v[2], -v[1])) for v in d]  # how steeply each piece hangs at rest
		return {n: (tuple(v * self.K for v in h), tuple(v * self.K for v in t), p) for n, (h, t, p) in B.items()}

	def leg_w(self, key):
		"""The skin over the hip hardly follows the thigh, or it folds over itself when the leg swings forward."""
		base = cat_legs.CatLegs.leg_w(self, key)
		if key[0] == "F":
			return base
		top, knee = self.CAT["back"]["top"], self.CAT["back"]["knee"]

		def f(P):
			w = base(P)
			own = np.maximum(1 - w.pop("Hips"), 1e-6)
			y, z = P[:, 1], P[:, 2]
			new = 0.04 + 0.96 * smoothstep(top[1] + 0.22, knee[1] + 0.08, z - 0.12 * (y - top[0]))
			new = new * (1 - 0.92 * smoothstep(-1.3, -0.8, y) * smoothstep(1.7, 2.2, z))
			w = {b: v / own * new for b, v in w.items()}
			w["Hips"] = 1 - new
			return w
		return f

	def tail_pose(self, downs, yaws=(0,) * 6, pitch=0.0):
		"""The tail's bones, given how steeply each piece hangs (degrees below level) in the world; pitch: the hips'."""
		out, last = {}, pitch
		for i, (d, y) in enumerate(zip(downs, yaws)):
			turn = d - self.down0[i]
			out[f"Tail{i + 1}"] = (Rz(y) @ Rx(turn - last), None)
			last = turn
		return out

	# -- the mouth (see lion.py), with this head's own measures --
	def swing(self, P, deg):
		h = np.array(from_head(HINGE)) * self.K
		return (P - h) @ rot_x(deg).T + h

	def shut_sdf(self, P):
		d = super().shut_sdf(P)
		H = to_head(P / self.K)
		H[:, 0] = np.abs(H[:, 0])
		m = np.nonzero(_len(H - (0, 2.6, 2.85)) < 0.75)[0]
		up = np.zeros(len(P))
		for c, r, h in self.RELIEF:
			up[m] += h * np.exp(-1.5 * np.sum(((H[m] - c) / r) ** 2, 1))
		return d - up * HEAD_S * self.K

	def keep_detail(self, ob, mod):
		"""The face keeps about twice the triangles for its size: that is where the definition is."""
		co = to_head(np.array([v.co[:] for v in ob.data.vertices]) / self.K)
		w = smoothstep(2.2, 2.4, co[:, 1]) * smoothstep(2.3, 2.45, co[:, 2])
		g = ob.vertex_groups.new(name="keep")
		for i, q in enumerate(1 - 0.5 * w):
			g.add([i], float(q), "REPLACE")
		mod.vertex_group, mod.vertex_group_factor = "keep", 0.75

	def unwrap(self, ob):
		"""Teeth, tongue and gums take little of the texture, the face takes much."""
		C = np.array([p.center[:] for p in ob.data.polygons])
		kind = self.kind[[p.vertices[0] for p in ob.data.polygons]]
		inside = (kind == Z.BODY) & (-self.shut_sdf(self.closed(C)) > 0.035 * self.K) & (to_head(C / self.K)[:, 1] > HINGE[1])
		self.plain = {tuple(np.round(c, 4)): 0.45 if k >= TOOTH and k != EARS else 0.9 for c, k, i in zip(C, kind, inside) if i or (k >= TOOTH and k != EARS)}
		super().unwrap(ob)

	def halves(self, P, canines=False):
		k = self.K * HEAD_S
		f = self.shut_sdf
		q = to_head(P / self.K)
		smax = lambda a, b: -smin(-a, -b, 0.04 * k)  # rounded lips
		up = smax(f(P), (lips_z(q) - q[:, 2]) * k)
		C = self.swing(P, GAPE)
		c = to_head(C / self.K)
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(2.38, 2.5, c[:, 1])
		low = smax(f(C) * (1 - t) + own * t, (c[:, 2] - lips_z(c)) * k)
		up = np.maximum(up, -k * sd_ellipsoid(q, (0, 2.6, 2.595), (0.105, 0.13, 0.06)))  # a hollow palate
		if canines:
			up, low = (np.minimum(d, k * sd_roundcone(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1), a, b, r, 0.006))
				for d, p, (a, b, r) in zip((up, low), (q, c), CANINES))
		return up, low

	def sdf(self, P):
		out = self.shut_sdf(P)
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1]) & (_len(P - h) < 1.2 * self.K)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - h[1]))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		h = np.array(from_head(HINGE)) * self.K
		m = (P[:, 1] > h[1] - 0.1) & (_len(P - h) < 1.2 * self.K)
		w = np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m], canines=True)
			w[m] = smoothstep(-0.013, 0.013, up - low) * smoothstep(h[1] - 0.1, h[1] + 0.14, P[m][:, 1])
		if self.hard is not None and len(P) == len(self.hard):
			w = np.where(self.hard >= 0, self.hard, w)
		return w

	def ear_turn(self, sx):
		return rot_z(-sx * 28) @ rot_y(sx * 27) @ rot_x(6)

	def ear_mesh(self, sx, n=14):
		"""One ear as an upright cup with a rounded tip, drawn by hand. (verts, faces), design units."""
		a, b, _ = EAR_R
		q = [(0.06, -1), (0.105, -1), (0.132, -1), (0.14, 0), (0.128, 1), (0.108, 1), (0.085, 2), (0.055, 2), (0.0, 2)]  # radius; back, edge, front or hollow
		V, F = [], []
		for rho, kind in [(0.0, -1)] + q:
			for i in range(n if rho else 1):
				u, w = rho * math.cos(TAU * i / n), rho * math.sin(TAU * i / n)
				y = b * math.sqrt(max(0.0, 1 - (rho / a) ** 2))
				if kind == 2:
					y = min(y, 0.085 - 0.105 * math.sqrt(max(0.0, 1 - (rho / 0.1) ** 2)))
				tall = max(w, 0) / 0.14
				lean = -0.05 * tall ** 2  # the tip curls back a little
				V.append((u * (1.04 - 0.3 * tall ** 2), (y if kind > 0 else -y) + lean, w * (1.6 if w > 0 else 1.25)))
		at = lambda ring, i: 0 if ring == 0 else 1 + (ring - 1) * n + i % n
		last = 1 + (len(q) - 1) * n
		for i in range(n):
			F.append((0, at(1, i), at(1, i + 1)))
			for k in range(1, len(q) - 1):
				F.append((at(k, i), at(k + 1, i), at(k + 1, i + 1), at(k, i + 1)))
			F.append((at(len(q) - 1, i), last, at(len(q) - 1, i + 1)))
		V = np.array(V)
		A, B, C = V[list(F[0])]
		if np.cross(B - A, C - A)[1] > 0:  # the back's faces look backwards
			F = [f[::-1] for f in F]
		return [from_head(self.EAR * (sx, 1, 1) + self.ear_turn(sx) @ v * self.EAR_S) for v in V], F

	def mouth_pieces(self):
		"""Teeth and tongue, drawn by hand with the lips closed, head units: (vertices, faces, kind, belongs to the jaw).
		Shut, every tip stands inside the flesh of the other jaw."""
		out = []

		def peg(root, tip, r, end, sides, squash=1.0):
			"""A tooth with an open root: end is the tip's radius (0: pointed)."""
			root, tip = np.array(root), np.array(tip)
			d = unit(tip - root)
			e = unit(np.cross(d, (0, 1.0, 0)))
			g = np.cross(d, e)
			ring = lambda c, q: [c + q * (math.cos(TAU * (i + 0.5) / sides) * e + squash * math.sin(TAU * (i + 0.5) / sides) * g) for i in range(sides)]
			V = ring(root, r)
			if end:
				V += ring(tip, end)
				F = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + [tuple(range(sides, 2 * sides))]
			else:
				V += ring(root + 0.5 * (tip - root), r * 0.74) + [tip]
				F = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + [(sides + i, sides + (i + 1) % sides, 2 * sides) for i in range(sides)]
			return V, F
		for low, (a, b, r) in enumerate(CANINES):
			for sx in (-1, 1):
				out.append((*peg(np.array(a) * (sx, 1, 1), np.array(b) * (sx, 1, 1), r, 0, 6), TOOTH, low))
		z = lambda x, y: float(lips_z(np.array([[x, y, 0.0]]))[0])
		for low in (0, 1):
			s = -1 if low else 1
			for x in ((-0.036, -0.012, 0.012, 0.036) if low else (-0.042, -0.014, 0.014, 0.042)):
				y = 2.708 - 2.5 * x * x
				out.append((*peg((x, y, z(x, y) + s * 0.03), (x, y, z(x, y) - s * 0.014), 0.018, 0.0135, 4, 0.8), TOOTH, low))
			for sx in (-1, 1):
				for x, y, h in ((0.09, 2.62, 0.016), (0.104, 2.565, 0.028), (0.115, 2.515, 0.026)):
					x = x - 0.016 * low
					out.append((*peg((sx * x, y, z(x, y) + s * 0.035), (sx * (x - 0.006), y, z(x, y) - s * h), 0.04, 0, 6, 0.6), TOOTH, low))
		V, F, rows, cols = [], [], 6, 6  # the tongue: a low ridge with a groove, narrowing to its tip
		for i in range(rows):
			t = i / (rows - 1)
			y, w = 2.42 + 0.31 * t, 0.082 * (1 - 0.55 * t ** 3)
			for j in range(cols):
				u = 2 * j / (cols - 1) - 1
				V.append(np.array((u * w, y, 2.59 + 0.034 * math.sqrt(max(0, 1 - u * u)) - 0.02 * t ** 4 + 0.008 * abs(u) - (0.03 if abs(u) == 1 else 0))))
		for i in range(rows - 1):
			F += [(i * cols + j, i * cols + j + 1, (i + 1) * cols + j + 1, (i + 1) * cols + j) for j in range(cols - 1)]
		F = [f if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[2] > 0 else f[::-1] for f in F]
		n = len(V)
		V += [V[(rows - 1) * cols + j] - np.array((0, 0, 0.05)) for j in range(cols)]
		F += [((rows - 1) * cols + j + 1, (rows - 1) * cols + j, n + j, n + j + 1) for j in range(cols - 1)]
		out.append((V, F, TONGUE, 1))
		return out

	def build_mesh(self):
		"""The usual mesh, plus the ears, the teeth and the tongue: too fine for the field, so they are drawn by hand."""
		self.earless = True
		ob = Z.Animal.build_mesh(self)
		self.earless = False
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		# Decimation leaves a few needles, which catch the light: weld their short ends.
		to = list(range(len(V)))
		for f in F:
			for i, j in zip(f, f[1:] + f[:1]):
				i, j = sorted((to[i], to[j]))
				if i != j and self.kind[i] == self.kind[j] == Z.BODY and math.dist(V[i], V[j]) < 0.012:
					to = [i if x == j else x for x in to]
		F = [tuple(to[i] for i in f) for f in F]
		F = [f for f in F if len(set(f)) == len(f)]
		used = sorted({i for f in F for i in f})
		new = {i: n for n, i in enumerate(used)}
		V, F = [V[i] for i in used], [tuple(new[i] for i in f) for f in F]
		self.kind, self.side = self.kind[used], self.side[used]
		n0 = len(V)
		kind, hard = [], [-1.0] * n0
		for pv, pf, k, low in self.mouth_pieces():
			pts = np.array([from_head(p) for p in pv]) * self.K
			c = pts.mean(0)
			n = len(V)
			V += [tuple(p) for p in (self.swing(pts, -GAPE) if low else pts)]
			for f in pf:
				q = pts[list(f)]
				out = np.cross(q[1] - q[0], q[2] - q[0]) @ (q.mean(0) - c) > 0 or k == TONGUE
				F.append(tuple(n + i for i in (f if out else f[::-1])))
			kind += [k] * len(pv)
			hard += [float(low)] * len(pv)
		for sx in (-1, 1):
			ev, ef = self.ear_mesh(sx)
			n = len(V)
			V += [tuple(x * self.K for x in v) for v in ev]
			F += [tuple(n + i for i in f) for f in ef]
			kind += [EARS] * len(ev)
			hard += [0.0] * len(ev)
		self.kind = np.concatenate([self.kind, np.array(kind)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		self.hard0 = np.array(hard)
		self.lock_normals = {}
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def skin(self, ob, arm):
		self.hard = np.concatenate([self.hard0, np.full(len(ob.data.vertices) - len(self.hard0), -1.0)])
		super().skin(ob, arm)
		self.hard = None
		# A tuft that bridges two parts (rump and tail, thigh and flank) would be drawn out into a needle when they part: it goes with its root.
		me, names = ob.data, [g.name for g in ob.vertex_groups]
		first, rigid = len(me.vertices) - 4 * self.tufts, 0
		for i in range(first, len(me.vertices), 4):
			W = np.zeros((4, len(names)))
			for j in range(4):
				for g in me.vertices[i + j].groups:
					W[j, g.group] = g.weight
			if np.abs(W - W[2]).sum(1).max() > 0.9:
				rigid += 1
				for g in range(len(names)):
					if W[:, g].max() > 0:
						ob.vertex_groups[g].remove([i, i + 1, i + 2, i + 3])
						if W[2, g] > 0:
							ob.vertex_groups[g].add([i, i + 1, i + 2, i + 3], float(W[2, g]), "REPLACE")
		print(f"{self.SPECIES}: {rigid} of {self.tufts} tufts held stiff", flush=True)

	def paint_all(self, raster, variant):
		K = raster[3][raster[2]]
		self.tongue = K[K != Z.EYE] == TONGUE
		return super().paint_all(raster, variant)

	def uv_scale(self, c):
		small = self.plain.get(tuple(np.round(c, 4)))
		if small:
			return small
		c = to_head(c / self.K)
		return 3.4 if c[1] > 2.3 and c[2] > 2.3 else 1.55 if c[1] > 1.75 and c[2] > 2.4 else 1.0

	# -- the coat --
	def coat_sites(self, P, N):
		"""Where tufts stand: (chance, length, how they lie). Short and close on the back, longer at the belly, breast, throat, elbows,
		backs of the legs, cheeks and tail; none on the face, ears or paws."""
		region = self.regions(P)
		_, flow = self.fur(P, region)
		q = P / self.K
		x, y, z = q.T
		H = to_head(q)
		on = lambda *r: np.isin(region, r)
		C = self.CAT
		body, leg, head, tail = on("torso"), on("leg"), on("head"), on("tail", "tuft")
		low = body * smoothstep(2.05, 1.65, z) * smoothstep(0.2, -0.4, N[:, 2])
		front = body * smoothstep(1.2, 1.6, y) * smoothstep(2.75, 2.55, z - 0.35 * (y - 1.6))
		elbow = smoothstep(0.34, 0.16, np.hypot(y - C["front"]["joint"][0] + 0.27, 0.8 * (z - C["front"]["joint"][1] - 0.02)))
		rear = leg * smoothstep(0.2, 0.7, -N[:, 1])
		cheek = head * smoothstep(2.32, 2.2, H[:, 1]) * smoothstep(3.08, 2.92, H[:, 2]) * smoothstep(2.72, 2.8, H[:, 2])
		thigh = (leg | body) * smoothstep(-1.45, -1.75, y) * smoothstep(1.0, 1.4, z) * smoothstep(2.7, 2.3, z)
		self.soft_at = np.max([low, front, 0.8 * elbow, 0.6 * rear, thigh, 0.3 * cheek, 0.55 * tail], 0)  # where the hair is long and stands off
		long = 0.17 - 0.03 * body * smoothstep(0.4, 0.8, N[:, 2]) + 0.12 * self.soft_at - 0.05 * head
		nape = body * smoothstep(1.2, 1.6, y) * smoothstep(2.4, 2.65, z)
		chance = np.where(body, 0.3 * (1 - nape), np.where(leg, 0.25, np.where(tail, 0.75, 0)))
		chance = np.maximum(chance, np.max([low, front, elbow * leg, 0.8 * rear, thigh, cheek], 0))
		chance = chance * smoothstep(0.62, 0.9, np.where(tail, 1, z))  # the paws and the soles stay as they are
		ears = np.min([_len(H - self.EAR * (sx, 1, 1)) for sx in (-1, 1)], 0)
		chance = np.where((self.jaw_w(P) > 0) | (ears < 0.24), 0, chance)
		root = _len((q - (0, *TAIL[0])) * (0.8, 1, 1))
		chance = np.where((body & (H[:, 1] > 1.86) & (H[:, 2] > 2.3)) | (body & (elbow > 0.2)) | (head & (H[:, 2] < 2.72)) | ((root < 0.42) & ~tail & (y < -1.6)) | (tail & (root < 0.25)), 0, chance)  # none under the jaw or round the root of the tail, where they'd stick out
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 3 * e["r"], 0, chance)
		return chance, long * self.K, flow

	def make_material(self, path):
		"""The lion's way of growing tufts, with softer light: each takes its normals from the coat under it."""
		me = self.ob.data
		n0, first = len(me.vertices), sum(len(p.vertices) for p in me.polygons)
		skin = lion.BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
		me, self.root_at = lion.grow(me, self.kind == Z.BODY, self.TUFTS, self.coat_sites, width=0.25, lift=0.2, gap=0.3, stray=0.09, soft=0.97, blade=True)
		self.tuft_lit = first, [c.vector[:] for c in me.corner_normals][first:]
		self.comb(me, n0, skin)
		self.ob.data = me
		more = len(me.vertices) - n0
		self.tufts = more // 4
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		return Z.Animal.make_material(self, path)

	def comb(self, me, n0, skin):
		"""Lays the tufts along the coat (see lion.py): flat on the back, standing off softly where the hair is long."""
		at = np.array(self.root_at[n0::4])
		normals = np.array([skin.find_nearest(p)[1][:] for p in at])
		self.coat_sites(at, normals)
		rise = 0.08 + 0.12 * self.soft_at
		for i, r in zip(range(n0, len(me.vertices), 4), rise):
			v = [me.vertices[i + j] for j in range(4)]
			long = (v[3].co - Vector(self.root_at[i])).length
			for w, h in ((v[0], 0.3 * r * long), (v[1], 0.3 * r * long), (v[3], r * long)):
				p, n, _, _ = skin.find_nearest(w.co)
				n = (w.co - p).normalized() if (w.co - p).dot(n) > 0.02 else n
				w.co = p + n * h
		for i in range(n0, len(me.vertices)):  # each point of a tuft moves with the skin under it, so none stand up where the back bends
			self.root_at[i] = skin.find_nearest(me.vertices[i].co)[0]

	def fur(self, P, region=None):
		"""The length of the hair (studs) and the way it lies (unit vectors) at P (studs, rest pose)."""
		region = self.regions(P) if region is None else region
		P = P / self.K
		H = to_head(P)
		x, y, z = P.T
		is_ = lambda *n: np.isin(region, n)
		down = smoothstep(2.8, 1.7, z)
		flow = np.stack([np.zeros(len(P)), -1 + 0.55 * down, -0.12 - 0.75 * down], 1)
		front = smoothstep(1.05, 1.5, y) * smoothstep(2.75, 2.45, z)
		flow = mix(flow, np.array((0, -0.15, -1.0)), front)
		under = is_("torso") * smoothstep(1.95, 1.75, z) * smoothstep(1.2, 0.9, y)
		flow = mix(flow, np.array((0, -1.0, -0.35)), under)
		flow = mix(flow, np.array((0, -0.3, -1.0)), is_("leg") * smoothstep(2.1, 1.4, z))
		flow = np.where(is_("paw")[:, None], (0, 0.7, -0.7), flow)
		long = np.where(is_("leg", "paw"), 0.06, 0.1)
		face = is_("head", "muzzle", "nose", "ear")
		rays = H - np.array((0, 3.05, 2.82))
		rays[:, 2] -= 0.35 * smoothstep(2.4, 2.0, H[:, 1]) * smoothstep(3.0, 2.7, H[:, 2])  # down the cheeks
		rays = mix(rays / np.maximum(_len(rays), 1e-6)[:, None], flow / np.maximum(_len(flow), 1e-6)[:, None], 0.7 * smoothstep(2.25, 1.9, H[:, 1]))  # into the neck's
		hang = smoothstep(2.32, 2.15, H[:, 1]) * smoothstep(3.0, 2.85, H[:, 2]) * smoothstep(1.95, 2.05, H[:, 1])  # the ruff hangs from the cheeks
		rays = mix(rays, np.stack([0.35 * np.sign(x), np.full(len(x), -0.5), np.full(len(x), -0.75)], 1), 0.85 * hang)
		flow = np.where(face[:, None], rays, flow)
		long = np.where(face, 0.045, long)
		pts, rad, _ = self.tail()
		_, seg, _ = sd_polyline(P, pts, rad)
		tail = is_("tail", "tuft")
		flow = np.where(tail[:, None], np.gradient(pts, axis=0)[seg], flow)
		return long * self.K, flow / np.maximum(_len(flow), 1e-6)[:, None]

	def parts(self):
		K, out = self.K, []

		def add(name, sdf, k, bones, region, tau=0.03):
			out.append(Part(name, lambda P: sdf(P / K) * K, k * K, lambda P: bones(P / K), region, tau=tau))

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)

		# A long supple trunk, a little higher at the hips, with a full belly.
		add("back", cone((0, 1.0, 2.58), (0, -1.3, 2.79), 0.37, 0.37), 0, torso_w, "torso")
		add("ribs", ell((0, 0.5, 2.23), (0.45, 1.2, 0.765), rot_x(-3)), 0.2, torso_w, "torso")
		add("loin", ell((0, -0.62, 2.31), (0.435, 1.15, 0.7), rot_x(-3)), 0.25, torso_w, "torso")
		add("rump", ell((0, -1.4, 2.67), (0.41, 0.6, 0.48), rot_x(14)), 0.25, torso_w, "torso")
		add("breast", ell((0, 1.18, 2.2), (0.375, 0.43, 0.57), rot_x(-6)), 0.25, const_w(Chest=1), "torso")

		def neck_w(P):
			t = seg_t(P, NECK_A, NECK_B)
			wc = np.clip(1 - t / 0.5, 0, 1)
			wh = np.clip((t - 0.7) / 0.3, 0, 1) * 0.6
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone(NECK_A - np.array((0, 0.2, 0)), NECK_B, 0.5, 0.37), 0.3, neck_w, "torso")
		add("throat", cone((0, 1.34, 2.2), (0, 1.93, 2.74), 0.38, 0.26), 0.18, neck_w, "torso")

		# The head, in head units: small and round, a full forehead, a broad straight bridge, a short square muzzle set low.
		def head(name, sdf, k, region, bones=None):
			add(name, lambda P: sdf(to_head(P)) * HEAD_S, k * HEAD_S, bones or const_w(Head=1), region)
		head("skull", ell((0, 2.08, 3.0), (0.385, 0.42, 0.355)), 0.12, "head")
		head("forehead", ell((0, 2.29, 3.1), (0.3, 0.29, 0.25), rot_x(-14)), 0.12, "head")
		head("bridge", lambda P: sd_roundbox((P - np.array((0, 2.575, 2.905))) @ rot_x(-25), (0, 0, 0), (0.105, 0.25, 0.11), 0.06), 0.08, "head")
		def snout(P):  # the lower lip is narrower and rounder in front than the upper one
			d = sd_roundbox(P, (0, 2.56, 2.65), (0.2, 0.235, 0.21), 0.14)
			return np.where(P[:, 2] < lips_z(P), np.maximum(d, sd_ellipsoid(P, (0, 2.4, 2.65), (0.175, 0.385, 0.215))), d)

		def upper(f):
			return lambda P: np.maximum(f(P), lips_z(P) - P[:, 2])
		head("snout", snout, 0.065, "head")
		for s, sx in SIDES.items():
			head("cheek" + s, ell((sx * 0.25, 2.17, 2.885), (0.17, 0.27, 0.21)), 0.12, "head")
			head("jowl" + s, cone((sx * 0.165, 2.18, 2.69), (sx * 0.055, 2.54, 2.545), 0.145, 0.085), 0.09, "head")
			head("bone" + s, ell((sx * 0.25, 2.41, 2.95), (0.12, 0.15, 0.1)), 0.09, "head")  # the cheek bone, under the eye
			head("brow" + s, cone((sx * 0.1, 2.515, 3.125), (sx * 0.25, 2.445, 3.135), 0.064, 0.05), 0.075, "head")
			head("pad" + s, upper(ell((sx * 0.11, 2.705, 2.685), (0.13, 0.165, 0.126), rot_x(-4))), 0.03, "muzzle")
		head("nose", ell(tuple(NOSE + (0, 0, 0.005)), (0.125, 0.065, 0.075), rot_x(-14)), 0.035, "nose")
		head("chin", ell((0, 2.625, 2.535), (0.1, 0.145, 0.09)), 0.035, "muzzle")
		for s, sx in SIDES.items():
			c = self.EAR * (sx, 1, 1)
			a, b = c - np.array((sx * 0.04, 0, 0.1)), c + np.array((sx * 0.06, 0, 0.12))
			ear_w = (lambda a, b, n: lambda P: (lambda v: {n: v, "Head": 1 - v})(smoothstep(0.0, 0.4, seg_t(to_head(P), a, b))))(a, b, "Ear" + s)
			turn = self.ear_turn(sx)
			head("ear" + s, ell(tuple(c + turn @ np.array((0, 0, 0.05)) * self.EAR_S), EAR_R * self.EAR_S * (1, 1, 1.25), turn), 0.05, "ear", ear_w)

		pts, rad, S = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad)
			s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t
			c = [smoothstep(b - 0.06, b + 0.06, s) for b in TAIL_S[1:-1]]
			wh = 0.6 * np.clip(1 - s / 0.08, 0, 1)
			w = {"Hips": wh, "Tail1": 1 - c[0] - wh}
			for i in range(1, len(c)):
				w[f"Tail{i + 1}"] = c[i - 1] - c[i]
			w[f"Tail{len(c) + 1}"] = c[-1]
			return w
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.1, tail_w, "tail")
		self.leg_parts(add)
		for p in out:
			if p.name[:-1] in ("haunch", "thigh"):  # a wide soft border with the flank, in shape and in weights
				p.tau, p.k = 0.08, 0.28 * K
		return out

	# -- paint --
	COMMON = dict(nose=rgb(176, 104, 92), mouth=rgb(48, 32, 32), gum=rgb(140, 66, 66), tongue=rgb(204, 112, 112), tooth=rgb(242, 234, 212), liner=rgb(30, 22, 22),
		inner=rgb(214, 170, 142), deep=rgb(204, 156, 132), pale=rgb(244, 233, 214), iris=rgb(176, 160, 112), dark=rgb(40, 30, 28), ear=rgb(52, 40, 37))
	COATS = {
		"Tawny": dict(COMMON, coat=rgb(196, 142, 92), back=rgb(158, 100, 60), face=rgb(150, 116, 88), paw=rgb(214, 176, 134)),
		"Grey": dict(COMMON, coat=rgb(160, 146, 130), back=rgb(116, 102, 92), face=rgb(118, 106, 98), paw=rgb(188, 176, 160), pale=rgb(240, 236, 228), nose=rgb(160, 104, 98)),
		"Red": dict(COMMON, coat=rgb(188, 106, 62), back=rgb(146, 72, 40), face=rgb(150, 92, 66), paw=rgb(212, 146, 102), pale=rgb(246, 226, 204)),
		"Dark": dict(COMMON, coat=rgb(98, 68, 50), back=rgb(62, 43, 36), face=rgb(70, 50, 43), paw=rgb(112, 80, 60), pale=rgb(178, 148, 120), dark=rgb(24, 18, 18), ear=rgb(32, 25, 25),
			nose=rgb(120, 76, 70), inner=rgb(142, 108, 92), deep=rgb(66, 44, 38), iris=rgb(178, 154, 98)),
	}

	def paint(self, P, N, region, variant):
		P, D, region, strands, tuft, crease, long, along = self.shapes(P, N)
		inside_mouth = D.min(1)
		P = P / self.K
		H = to_head(P)
		C = self.COATS[variant]
		x, y, z = P.T
		hx, hy, hz = np.abs(H[:, 0]), H[:, 1], H[:, 2]
		HS = np.stack([hx, hy, hz], 1)
		ax, nz = np.abs(x), N[:, 2]
		is_leg = np.isin(region, ["leg", "paw"])
		head = np.isin(region, ["head", "muzzle", "nose"])
		ear, tail = region == "ear", region == "tail"
		body = region == "torso"
		rag = 0.055 * strands + 0.03 * tuft  # colours meet in ragged hair, not in lines

		def soft(c, r, e=0.3):
			"""A patch on both sides of the face."""
			return smoothstep(1 + e, 1 - e, _len((HS - np.array(c)) / np.array(r)) + 1.5 * rag)

		def stroke(a, b, r1, r2, ragged=0.6, lo=0.55, hi=1.35):
			a, b = np.array(a), np.array(b)
			t = seg_t(HS, a, b)
			r = r1 + (r2 - r1) * t
			return smoothstep(hi, lo, _len(HS - (a + t[:, None] * (b - a))) / r + ragged * 6 * rag)
		col = np.tile(C["coat"], (len(P), 1))
		slow = Z.noise3(P * 1.7) - 0.5
		# A darker saddle from the crown to the tail, running out down the sides.
		col = mix(col, C["back"], np.clip(0.8 * smoothstep(2.25, 3.0, z + 0.5 * slow + rag) * smoothstep(-0.1, 0.8, nz) * np.maximum(body, head * smoothstep(2.5, 1.95, hy)), 0, 1))
		col = mix(col, C["back"], 0.22 * smoothstep(0.0, 0.35, slow) * (body | is_leg))
		# Pale belly, breast, throat and insides of the legs.
		pale = 0.92 * smoothstep(2.0, 1.62, z + 1.6 * rag) * smoothstep(0.25, -0.45, nz) * body
		pale = np.maximum(pale, 0.92 * smoothstep(2.95, 2.5, z + rag) * smoothstep(1.15, 1.5, y) * smoothstep(0.42, 0.2, ax + 1.4 * rag) * smoothstep(0.1, -0.3, nz - 0.6 * np.clip(N[:, 1], 0, 1)) * body)
		pale = np.maximum(pale, 0.8 * is_leg * smoothstep(0.1, 0.7, -N[:, 0] * np.sign(x) + 2 * rag) * smoothstep(0.25, 0.6, z))
		pale = np.maximum(pale, 0.4 * (region == "leg") * smoothstep(0.5, 0.95, -N[:, 1] + 2 * rag) * smoothstep(1.0, 1.4, z) * smoothstep(2.3, 1.85, z) * (y < 0))  # the backs of the thighs
		pale = np.maximum(pale, 0.3 * (region == "leg") * smoothstep(1.0, 0.4, z))
		# The face: greyer down the forehead and the bridge, white on muzzle, chin, cheeks and under the eyes.
		mask = head * smoothstep(2.2, 2.42, hy) * smoothstep(1.25, 0.85, (hx + 0.7 * rag) / np.interp(hy, (2.3, 2.46, 2.62), (0.25, 0.2, 0.15))) * smoothstep(2.7, 2.8, hz)
		side = head * smoothstep(0.045, 0.015, np.abs(hx - np.interp(hy, (2.5, 2.62, 2.8), (0.155, 0.145, 0.12))) + 0.5 * rag) * smoothstep(2.5, 2.58, hy) * smoothstep(2.82, 2.76, hy) * (hz > 2.76)  # the edge of the bridge
		col = mix(col, C["back"], 0.5 * head * smoothstep(3.12, 3.3, hz + rag) * smoothstep(2.55, 2.3, hy) * smoothstep(1.95, 2.3, hy))
		col = mix(col, C["face"], 0.78 * mask)
		col = mix(col, C["back"], 0.4 * head * smoothstep(0.05, 0.015, hx + 0.4 * rag) * smoothstep(3.0, 3.12, hz))
		pale = np.maximum(pale, 0.75 * head * smoothstep(2.77, 2.66, hz + rag) * smoothstep(2.6, 2.4, hy) * smoothstep(1.85, 2.2, hy + rag))
		pale = np.maximum(pale, head * smoothstep(0.02, -0.05, hz - lips_z(H)) * smoothstep(2.35, 2.5, hy) * (0.45 + 0.55 * smoothstep(0.2, 0.15, hx + rag)))
		pale = np.maximum(pale, 0.7 * soft((0.22, 2.5, 2.925), (0.115, 0.2, 0.05), 0.55) * head)
		pale = np.maximum(pale, 0.7 * soft((0.16, 2.51, 3.13), (0.05, 0.2, 0.03), 0.6) * head)
		col = mix(col, C["pale"], np.clip(pale, 0, 1))
		# The dark bar from the nose down to the corner of the mouth, behind the white pad.
		pad = head * smoothstep(2.55, 2.59, hy + 0.3 * rag) * smoothstep(2.775, 2.75, hz - 0.12 * (hy - 2.7) + 0.3 * rag) * (hz > lips_z(H))
		col = mix(col, C["pale"], pad)
		col = mix(col, C["face"] * 0.6, 0.55 * side)
		bar = np.maximum(stroke((0.12, 2.8, 2.83), (0.2, 2.735, 2.765), 0.012, 0.045, 0.3, 0.85, 1.15), stroke((0.205, 2.725, 2.76), (0.222, 2.6, 2.64), 0.052, 0.068, 0.35, 0.85, 1.15))
		bar = bar * head * smoothstep(-0.03, 0.0, hz - lips_z(H))
		col = mix(col, C["dark"], 0.95 * bar)
		col = mix(col, C["dark"], 0.55 * stroke((0.085, 2.53, 3.14), (0.1, 2.39, 3.25), 0.017, 0.022, 0.3) * head)  # over the eyes
		# The tail: dark along the top, a dark tip.
		pts, rad, S = self.tail()
		_, seg, t = sd_polyline(P, pts, rad)
		s = S[seg] + (S[np.minimum(seg + 1, len(S) - 1)] - S[seg]) * t + 0.035 * strands + 0.02 * tuft
		way = np.gradient(pts, axis=0)[seg]
		over = np.sum(N * np.cross((1.0, 0, 0), way / _len(way)[:, None]), 1)
		over = over if TAIL else over
		col = mix(col, C["back"], 0.55 * tail * smoothstep(0.0, 0.8, -over + 2 * rag))
		col = mix(col, C["pale"], 0.35 * tail * smoothstep(0.2, 0.9, over + 2 * rag) * smoothstep(0.75, 0.6, s))
		col = mix(col, C["dark"], 0.94 * tail * smoothstep(0.83, 0.9, s))
		# Ears: dark backs, pale hair inside.
		at = (H - self.EAR * np.stack([np.sign(x), np.ones(len(x)), np.ones(len(x))], 1))
		q, faces = np.zeros_like(at), np.zeros(len(at))  # in the ear's own axes
		for sx in (-1, 1):
			m = x * sx > 0
			q[m] = at[m] @ self.ear_turn(sx) / self.EAR_S
			faces[m] = (N[m] @ self.ear_turn(sx))[:, 1]
		rho = np.hypot(q[:, 0] / (1.04 - 0.3 * np.clip(q[:, 2] / 0.224, 0, 1) ** 2), q[:, 2] / np.where(q[:, 2] > 0, 1.6, 1.25))
		inward = smoothstep(-0.1, 0.25, faces)
		back = mix(np.tile(C["coat"], (len(P), 1)), C["ear"], 0.85 * smoothstep(0.118, 0.095, rho + 0.2 * rag) * smoothstep(-0.12, 0.0, q[:, 2] + rag))
		inside = mix(np.tile(C["inner"], (len(P), 1)), C["deep"], 0.6 * smoothstep(0.08, 0.02, rho + 0.5 * rag))
		fringe = smoothstep(0.045, 0.1, rho + 1.2 * rag) * smoothstep(0.03, -0.05, q[:, 0] * np.sign(x) + rag)  # long pale hair from the inner edge
		inside = mix(inside, C["pale"], np.clip(0.75 * fringe + 0.25 * smoothstep(0.1, 0.9, strands), 0, 1))
		ec = mix(back, inside, inward)
		ec = mix(ec, C["coat"], np.maximum(smoothstep(0.106, 0.12, rho), 0.8 * smoothstep(-0.03, -0.12, q[:, 2] + rag)))  # an even rim
		col = np.where(ear[:, None], ec, col)
		# The nose: broad at the top, narrow below, with a dark rim and two soft nostrils; the split under it and the lips.
		n = hz - NOSE[2]
		half = 0.034 + 0.07 * smoothstep(-0.075, 0.035, n)
		edge = np.minimum(np.minimum(half - hx, n + 0.078), 0.05 - n - 0.12 * hx)
		front = smoothstep(2.74, 2.78, hy) * head
		col = mix(col, C["dark"], 0.6 * smoothstep(-0.022, -0.002, edge) * front)
		skin = smoothstep(-0.004, 0.012, edge) * front
		col = mix(col, C["nose"], skin)
		nostril = smoothstep(1.3, 0.7, _len((HS - (0.077, 2.86, NOSE[2] - 0.012)) / (0.026, 0.12, 0.017)))
		col = mix(col, C["dark"] * 0.6, nostril * front)
		line = smoothstep(0.012, 0.004, hx) * front * (n < -0.06) * (hz > lips_z(H))
		line = np.maximum(line, smoothstep(0.018, 0.005, np.abs(hz - lips_z(H))) * smoothstep(2.42, 2.5, hy))
		col = mix(col, C["mouth"], 0.88 * line * head)
		# Eyes: a black rim that runs on to the nose at the inner corner.
		for e in self.eyes.values():
			c = to_head(e["c"] / self.K)
			near = _len(H - c) < 2 * self.EYE["r"] / self.K / HEAD_S
			over = np.where(near, self.almond((H - c) * HEAD_S * self.K / e["r"], e)[2], 9)
			col = mix(col, C["liner"], 0.94 * smoothstep(0.2, 0.1, over + 0.5 * rag) * head)
			a, b = c + np.array([-e["sx"] * 0.055, 0.05, -0.035]), c + np.array([-e["sx"] * 0.082, 0.11, -0.078])
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.9 * smoothstep(0.026, 0.015, _len(H - (a + t[:, None] * (b - a))) + 0.016 * t) * head)
			a, b = c + np.array([e["sx"] * 0.06, 0.02, 0.01]), c + np.array([e["sx"] * 0.1, -0.03, 0.02])  # and a short one at the outer corner
			t = seg_t(H, a, b)
			col = mix(col, C["liner"], 0.88 * smoothstep(0.026, 0.016, _len(H - (a + t[:, None] * (b - a))) + 0.012 * t) * head)
		# Toes.
		col = mix(col, C["paw"], 0.7 * (region == "paw") * smoothstep(0.35, 0.15, z))
		A = self.CAT
		for g, r in ((A["front"]["ground"], A["front_paw"]), (A["back"]["ground"], A["back_paw"])):
			for i in (-1, 0, 1):
				gap = smoothstep(0.016, 0.005, np.abs(ax - A["x"] - i * A["toe"] * r[0] / A["front_paw"][0])) * smoothstep(g + 0.18, g + 0.26, y) * smoothstep(g + 0.52, g + 0.47, y)
				col = mix(col, col * 0.5, gap * (region == "paw") * (z < 0.26))
		# The hair itself.
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		bare = np.maximum(skin, self.on["lid"] * 1.0)
		fine = np.where(head | ear, 0.13, 0.13) * (1 - bare)
		big = np.where(head | ear, 0.035, 0.06) * (1 - bare) * (region != "paw")
		col = col * (light * (1 + fine * strands + big * tuft) * (1 + 0.1 * slow) * (1 - np.where(ear, 0.12, 0.4) * crease))[:, None]
		tips = np.clip(0.4 * tuft + 0.6 * strands, 0, 1) * (1 - bare) * ~ear
		col = mix(col, np.minimum(col * 1.1 + 0.05, 1), 0.5 * tips)
		# Inside the mouth: whatever the closed lips hide.
		deep = smoothstep(-0.012, -0.03, inside_mouth) * (hy > 2.26) * head
		m = mix(np.tile(C["gum"], (len(P), 1)), C["mouth"] * 0.6, smoothstep(2.66, 2.42, hy))
		deep = deep * (1 - smoothstep(0.17, 0.22, hx) * smoothstep(2.48, 2.4, hy))
		col = mix(col, m, deep)
		col = np.where(self.tongue[:, None], C["tongue"] * (0.55 + 0.45 * smoothstep(2.4, 2.62, hy))[:, None] * (1 - 0.18 * smoothstep(0.014, 0.0, hx))[:, None], col)
		return np.where(self.on[TOOTH][:, None], C["tooth"], col)

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=14, ring=38, ball=rgb(26, 19, 18), lid=0.88)

	# -- clips --
	def gait_body(self, clip, t):
		out = super().gait_body(clip, t)
		G = self.GAIT[clip]
		B = G["body"]
		pitch = cat_legs.wave(t, *B["pelvis"])
		lag = lambda at, n=1: math.cos(TAU * n * (t - at))
		if clip == "Walk":  # it hangs, swings softly and carries its end off the ground
			a = G["phase"]["BR"] + 0.22
			out.update(self.tail_pose([52 + lag(0.1, 2), 66 + 1.5 * lag(0.2, 2), 62, 44 + 2 * lag(0.3, 2), 10 + 3 * lag(0.4, 2), -14 + 4 * lag(0.5, 2)],
				[2.5 * lag(a), 3 * lag(a + 0.08), 5 * lag(a + 0.17), 8 * lag(a + 0.26), 11 * lag(a + 0.35), 13 * lag(a + 0.44)], pitch))
		else:  # it streams out behind in a long wave
			w = 1.0 if clip == "Flee" else 0.75
			base = [26, 34, 26, 12, -2, -14] if clip == "Run" else [16, 22, 18, 8, -2, -10]
			out.update(self.tail_pose([b + w * (7 + 2 * i) * lag(0.12 + 0.1 * i) for i, b in enumerate(base)],
				[w * (2 + 1.6 * i) * math.sin(TAU * (t - 0.08 * i)) for i in range(6)], pitch))
		return out

	def body(self, clip, t, f):
		b = {}
		k = self.K
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph: math.cos(TAU * (t - ph))
		v = lambda x, y, z: Vector((x, y, z)) * k
		R0 = self.down0

		def tail(downs, yaws, pitch=0.0):
			b.update(self.tail_pose(downs, yaws, pitch))

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)
		if clip in self.GAIT:
			return self.gait_body(clip, t)
		if clip == "Idle":
			# Still and watchful: a slow look to each side, one ear at a time, the end of the tail curling. Every channel is 0 at frame 0.
			br = s(2)
			lag = lambda ph: s(1, -ph) + math.sin(TAU * ph) * math.cos(TAU * t)
			look = spline(f, [(0, 0), (16, 5), (32, 5), (53, -15), (62, -13)], 72)
			late = spline(f, [(0, 0), (19, 4), (35, 5), (56, -13), (65, -9)], 72)
			b["Spine"] = (Rx(0.7 * br), None)
			b["Chest"] = (Rx(0.7 * br), v(0, 0, 0.013 * br))
			b["Neck"] = (Rz(0.8 * late) @ Rx(1.2 * br + 2 * (0.5 - 0.5 * c(0))), None)
			b["Head"] = (Rz(1.1 * look) @ Ry(-0.2 * late) @ Rx(1.2 * lag(0.1)), None)
			ears(Rz(16 * pulse(t, 0.3, 0.05)) @ Rx(8 * pulse(t, 0.3, 0.05)), Rz(-16 * pulse(t, 0.74, 0.05)) @ Rx(8 * pulse(t, 0.74, 0.05)))
			curl = pulse(t, 0.5, 0.16) - 0.6 * pulse(t, 0.68, 0.14)
			tail([d + a * curl for d, a in zip(R0, (0, 0, -1, -3, -8, -22))], [2 * s(1), 3 * lag(0.06), 5 * lag(0.12), 7 * lag(0.18), 9 * lag(0.25) + 7 * curl, 10 * lag(0.32) + 14 * curl])
		elif clip == "Graze":
			# Crouched on the forelegs: three slow sniffs along the ground, then steady lapping.
			lap = s(8) * (0.35 + 0.65 * smoothstep(0.3, 0.4, t) * smoothstep(1.0, 0.92, t))
			sniff = pulse(t, 0.08, 0.05) + pulse(t, 0.18, 0.05) + pulse(t, 0.28, 0.05)
			b["Hips"] = (Rx(-5), v(0, 0, -0.05))
			b["Spine"] = (Rx(-7 + 0.6 * s(2)), None)
			b["Chest"] = (Rx(-12 + 0.6 * s(2)), v(0, 0, -0.27))
			b["Neck"] = (Rz(9 * s(1)) @ Rx(-43 + 1.5 * s(2)), v(0, 0.08, -0.04))
			b["Head"] = (Rz(5 * s(1, 0.12)) @ Rx(24 + 3 * lap + 5 * sniff), v(0, 0.04, 0))
			b["Jaw"] = (Rx(-4 - 6 * max(0.0, lap)), None)
			ears(Rx(-4 - 14 * pulse(t, 0.42, 0.05)), Rx(-4 - 14 * pulse(t, 0.8, 0.05)))
			tail([50, 64, 60, 40, 8, -12 + 4 * s(2, -0.2)], [2 * s(1), 3 * s(1, -0.06), 5 * s(1, -0.12), 7 * s(1, -0.2), 9 * s(1, -0.28), 12 * s(1, -0.36)], -5)
		elif clip == "Startle":
			# A flinch down, a spring backwards, then low and drawn back with flat ears: a long hiss.
			q = lambda *p: spline(f, p)
			rise = q((0, 0), (3, -0.2), (5, -0.24), (7, -0.02), (9.5, 0.4), (11, 0.42), (13, 0.18), (15, -0.12), (17, -0.26), (22, -0.24), (29, -0.2), (36, 0))
			hiss = q((0, 0), (13, 0), (18, 0.9), (21, 1), (28, 0.95), (32, 0.35), (36, 0))
			shake = hiss * math.sin(TAU * f / 4)
			hips = q((0, 0), (4, 3), (8, 10), (12, 3), (17, 0), (24, 1), (30, 1), (36, 0))
			b["Hips"] = (Rx(hips), v(0, q((0, 0), (5, -0.1), (12, -0.16), (18, -0.2), (29, -0.18), (36, 0)), rise))
			b["Spine"] = (Rx(q((0, 0), (5, 5), (10, 2), (14, -7), (18, -10), (29, -9), (36, 0))), None)
			b["Chest"] = (Ry(0.8 * shake) @ Rx(q((0, 0), (5, 4), (10, 2), (14, -2), (18, 2), (29, 2), (36, 0))), None)
			b["Neck"] = (Rz(0.8 * shake) @ Rx(q((0, 0), (4, 16), (9, 10), (14, 4), (19, 5), (29, 4), (36, 0))), v(0, -0.12 * hiss, -0.02 * hiss))
			b["Head"] = (Rz(1.4 * shake) @ Ry(3 * hiss * math.sin(TAU * f / 12)) @ Rx(q((0, 0), (4, -14), (9, -8), (14, -4), (19, 7), (29, 6), (36, 0))), None)
			b["Jaw"] = (Rx(q((0, 0), (4, -3), (10, -5), (15, -5), (20, -23), (28, -22), (32, -8), (36, 0))), None)
			ears(Rx(q((0, 0), (3, 34), (8, 44), (15, 40), (20, 58), (29, 54), (36, 0))))
			puff = q((0, 0), (5, 0.4), (10, 1), (18, 0.8), (29, 0.8), (36, 0))
			lash = hiss * math.sin(TAU * f / 10)
			tail([d + puff * (g - d) for d, g in zip(R0, (24, 30, 40, 40, 14, -16))], [3 * lash, 5 * lash, 7 * lash, 9 * lash, 12 * lash, 16 * lash], hips)
		elif clip == "Struggle":
			# Rears and swats with each paw, throwing its weight back against the rope twice a loop.
			pull = 0.5 + 0.5 * s(2, 0.05)
			up = 20 + 11 * pull
			tw = 8 * s(1)
			b["Hips"] = (Rz(0.7 * tw) @ Rx(up * 0.62), v(0.04 * s(1), -0.04 - 0.18 * pull, -0.12 + 0.07 * pull))
			b["Spine"] = (Rz(-tw) @ Ry(5 * s(1, 0.1)) @ Rx(up * 0.28), None)
			b["Chest"] = (Rz(-0.9 * tw) @ Ry(8 * s(1, 0.15)) @ Rx(up * 0.14), None)
			b["Neck"] = (Rz(15 * s(1, 0.35)) @ Rx(-20 + 14 * pull), None)
			b["Head"] = (Rz(14 * s(1, 0.25)) @ Ry(-12 * s(1, 0.25)) @ Rx(-8 + 13 * s(2, -0.07)), None)
			b["Jaw"] = (Rx(-11 - 8 * pull), None)
			ears(Rx(46 + 8 * s(2)))
			tail([32, 40, 40, 30, 8, -12], [9 * s(2), 9 * s(2, -0.08), 12 * s(2, -0.16), 14 * s(2, -0.24), 17 * s(2, -0.32), 20 * s(2, -0.4)], up * 0.62)
		elif clip == "Exhausted":
			# Open-mouthed panting that lifts the whole ribcage; the head and tail just hang.
			br = s(4) + 0.2 * s(8)
			sway = s(1)
			b["Hips"] = (Ry(2.2 * sway) @ Rx(1), v(0.03 * sway, 0, -0.12 + 0.016 * br))
			b["Spine"] = (Rx(-3 + 1.8 * br), v(0, 0, 0.028 * br))
			b["Chest"] = (Ry(-1 * sway) @ Rx(-4 + 1.6 * br), v(0, 0, -0.1 + 0.034 * br))
			b["Neck"] = (Rz(4 * s(1, -0.07)) @ Rx(-38 + 3.5 * s(4, -0.12)), None)
			b["Head"] = (Rz(3 * s(1, -0.16)) @ Ry(3 * sway) @ Rx(20 + 3.5 * s(4, -0.2)), None)
			b["Jaw"] = (Rx(-10 - 3 * s(4, -0.1)), None)
			ears(Rx(20 + 3 * br) @ Ry(-14), Rx(20 + 3 * br) @ Ry(14))
			tail([60, 70, 68, 48, 12, 0], [sway, 2 * s(1, -0.05), 3 * s(1, -0.1), 4 * s(1, -0.15), 5 * s(1, -0.2), 6 * s(1, -0.25)], 1)
		return b


main = Z.main

if __name__ == "__main__":
	main(Cougar)
