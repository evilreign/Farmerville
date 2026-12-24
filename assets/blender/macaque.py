"""Farmerville macaque generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/macaque.py --draft      # quick model, checks and previews in /tmp/lagoon/Macaque
    /tmp/bvenv/bin/python assets/blender/macaque.py --preview    # textures + models + clips + checks + previews

Follows assets/blender/ANIMAL_SPEC.md, built with lagoon_kit.py (eyes, eyelids, Squint, neck, export, previews) on
the quadruped engine in rabbit.py.

Size: 2.9 studs at the shoulder, 3.6 to the crown, about 3.4 nose to rump (4.2 with the arched tail).

Mesh: soft SDF parts: a deep chest, a tucked belly and a round rump on four long limbs of nearly equal length, hands
and feet with three chunky fingers and a thumb, a round head with a fluffy cheek ruff and a little tuft on the crown,
a bare heart-shaped face with a brow, a gentle muzzle and forward-facing eyes, round ears, an arched tail.

Rig: the shared quadruped bones plus Jaw and the four eyelid bones. Elbows and knees turn with the limb
(`MonkeyAnimator`), so an arm can also be raised over the head.

Variants: Brown (rhesus, pink face), Snow (pale grey-cream coat, red face), Black (crested, dark face, amber eyes),
Golden (golden orange, tan face).

Clips (24 fps): Idle 72 looks round, tilts its head; Walk 24 four-beat; Run 14 and Flee 12 bounding gallops;
Graze 96 sits back, picks food up with its right hand and eats it, twice; Startle 32 (once) crouches, then hops up on
its hind legs with its arms in the air, mouth open; Struggle 24 leans back and tugs, hands snatching, head thrashing;
Exhausted 72 slumped, panting; Squint 48 (once) eyelids only.
Ground speeds (studs/s): Walk 1.9, Run 9.5, Flee 15.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402  (bpy first)
import numpy as np  # noqa: E402
import rabbit as kit  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, Part, Rx, Ry, Rz, V, chain_w, const_w, loop_keys, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid,
	sd_roundcone, seg_t, smoothstep, soft_ell, spline, union_parts)

TAU = 2 * math.pi


def near(fn, lo, hi, margin=0.22):
	"""A part's distance, worked out only near its box (the rest is simply far away)."""
	lo, hi = np.asarray(lo, float) - margin, np.asarray(hi, float) + margin

	def f(P):
		m = np.all((P >= lo) & (P <= hi), axis=1)
		d = np.maximum(np.max(np.maximum(lo - P, P - hi), axis=1), 0.0) + margin
		if m.any():
			d[m] = fn(P[m])
		return d
	return f


def ell(c, r, rot=None):
	big = np.full(3, max(r)) if rot is not None else np.asarray(r)
	c = np.asarray(c, float)
	return near(lambda P: sd_ellipsoid(P, c, r, rot), c - big, c + big)


def cone(a, b, ra, rb):
	a, b = np.asarray(a, float), np.asarray(b, float)
	r = max(ra, rb)
	return near(lambda P: sd_roundcone(P, a, b, ra, rb), np.minimum(a, b) - r, np.maximum(a, b) + r)


class MonkeyAnimator(kit.Animator):
	"""The elbow / knee side turns with the limb, so a raised arm bends the way an arm does."""

	def solve_leg(self, basis, P, leg, F, theta, planted, clip):
		par = leg.parent
		Rp = P[par].to_3x3() @ self.rig.rest[par].to_3x3().inverted()
		S = self.rig.frame0(P, leg.up).translation
		u = (Rp.inverted() @ (F - S)).normalized()
		u0 = (leg.A0 - leg.S0).normalized()
		keep = leg.pole0
		leg.pole0 = u0.rotation_difference(u) @ keep
		super().solve_leg(basis, P, leg, F, theta, planted, clip)
		leg.pole0 = keep


FUR = {  # coat, light (top), under (belly, inner limbs), dark (hands' fur, tail tip), skin (face), hand
	"Brown": dict(coat=(150, 116, 80), light=(184, 148, 104), under=(222, 204, 176), dark=(112, 84, 60), skin=(238, 178, 160), blush=(232, 134, 126), hand=(196, 146, 128), ruff=(206, 178, 138)),
	"Snow": dict(coat=(200, 192, 180), light=(236, 230, 218), under=(244, 240, 232), dark=(162, 152, 142), skin=(234, 146, 134), blush=(220, 108, 104), hand=(150, 116, 110), ruff=(246, 242, 234)),
	"Black": dict(coat=(58, 53, 60), light=(88, 82, 94), under=(84, 76, 82), dark=(42, 38, 44), skin=(116, 96, 98), blush=(140, 108, 108), hand=(82, 70, 74), ruff=(74, 68, 78)),
	"Golden": dict(coat=(222, 140, 56), light=(248, 184, 88), under=(252, 226, 178), dark=(176, 98, 40), skin=(230, 188, 150), blush=(230, 146, 116), hand=(150, 104, 80), ruff=(254, 212, 130)),
}


class Macaque(L.Quad):
	SPECIES = "Macaque"
	VARIANTS = ["Brown", "Snow", "Black", "Golden"]
	VOXEL = 0.026
	TARGET_TRIS = 3780
	PROTECT_FACTOR = 1.0
	GRID_LO = (-0.8, -2.75, -0.05)
	GRID_HI = (0.8, 2.1, 3.85)
	SIZE_RANGE = ((1.0, 1.5), (3.6, 4.7), (3.45, 3.85))
	CONTACT = {"F": (-0.06, 0.42), "B": (-0.1, 0.5)}
	MAXANG = {"F": 45, "B": 50}
	SHIFT_MAX = 0.12
	AIR_BLEND = 0.25
	STARTLE_AIR = 0.2
	AIR_CLIPS = {"Startle", "Struggle", "Graze"}
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR"] + L.Quad.LEG_BONES + ["Tail1", "Tail2", "Tail3"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 32, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=1.9, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.63, "B": 0.63},
			center={"F": -0.02, "B": 0.05}, lift={"F": 0.3, "B": 0.26}, flex={"F": 45, "B": 35}),
		"Run": dict(v=9.5, phase={"BL": 0.0, "BR": 0.07, "FL": 0.5, "FR": 0.58}, duty={"F": 0.24, "B": 0.26},
			center={"F": 0.1, "B": 0.25}, lift={"F": 0.5, "B": 0.45}, flex={"F": 70, "B": 55}, trail={"B": 0.2}),
		"Flee": dict(v=15.0, phase={"BL": 0.0, "BR": 0.05, "FL": 0.52, "FR": 0.58}, duty={"F": 0.19, "B": 0.22},
			center={"F": 0.18, "B": 0.35}, lift={"F": 0.6, "B": 0.55}, flex={"F": 85, "B": 65}, trail={"B": 0.35}),
	}
	VIEW = dict(size=4.9, mid=2.1, gap=0.95, eye_at=(0, 1.5, 2.95), eye_size=1.5,
		action=dict(Startle=(5, 11, 15, 18, 24), Struggle=(2, 6, 11, 15, 20), Exhausted=(0, 6, 18, 36, 54)))
	NECK = dict(at=(0, 0.93, 2.62), axis=(0, 0.72, 0.7), reach=0.62)
	LOOK = {
		"Brown": dict(iris=(150, 92, 44), pupil_r=0.44, iris_r=0.84),
		"Snow": dict(iris=(176, 116, 52), pupil_r=0.42, iris_r=0.84),
		"Black": dict(iris=(236, 158, 44), pupil_r=0.4, iris_r=0.84),
		"Golden": dict(iris=(120, 76, 42), pupil_r=0.46, iris_r=0.84),
	}
	LID = {"Brown": (226, 160, 144), "Snow": (222, 126, 116), "Black": (100, 82, 86), "Golden": (216, 168, 130)}

	# -- anatomy --
	TAIL = [(0, -1.38, 2.5), (0, -1.72, 2.82), (0, -2.12, 2.84), (0, -2.42, 2.52)]
	FL_ = dict(sh=(0.33, 0.7, 2.34), kn=(0.40, 0.42, 1.27), an=(0.37, 0.70, 0.2), tip=(0.38, 1.1, 0.07))
	BL_ = dict(sh=(0.27, -0.92, 2.2), kn=(0.40, -0.6, 1.28), an=(0.36, -1.12, 0.22), tip=(0.38, -0.65, 0.07))

	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.95, 2.3), (0, -0.32, 2.34), "Root"),
			"Spine": ((0, -0.32, 2.34), (0, 0.28, 2.36), "Hips"),
			"Chest": ((0, 0.28, 2.36), (0, 0.76, 2.46), "Spine"),
			"Neck": ((0, 0.76, 2.46), (0, 1.08, 2.78), "Chest"),
			"Head": ((0, 1.08, 2.78), (0, 1.66, 2.92), "Neck"),
			"Jaw": ((0, 1.4, 2.7), (0, 1.78, 2.64), "Head"),
		}
		for i in range(3):
			B[f"Tail{i + 1}"] = (self.TAIL[i], self.TAIL[i + 1], f"Tail{i}" if i else "Hips")
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.4, 1.2, 3.0), (sx * 0.62, 1.14, 3.08), "Head")
			for fb, L_, par in (("F", self.FL_, "Chest"), ("B", self.BL_, "Hips")):
				q = {k: (sx * v[0], v[1], v[2]) for k, v in L_.items()}
				n = f"Leg{fb}{s}_"
				B[n + "Upper"] = (q["sh"], q["kn"], par)
				B[n + "Lower"] = (q["kn"], q["an"], n + "Upper")
				B[n + "Hoof"] = (q["an"], q["tip"], n + "Lower")
		return B

	def build_parts(self):
		B = self.bones()
		parts = []

		def add(name, sdf, k, w, region, tau=0.025):
			parts.append(Part(name, sdf, k, w, region, tau))

		def torso_w(P):
			y = P[:, 1]
			wh = smoothstep(0.0, -0.75, y)
			wc = smoothstep(0.0, 0.6, y)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}

		def head_w(P):
			y, z = P[:, 1], P[:, 2]
			jaw = smoothstep(2.735, 2.685, z) * smoothstep(1.42, 1.58, y)
			nk = 0.6 * smoothstep(1.2, 1.0, y) * smoothstep(2.95, 2.7, z)
			return {"Head": np.maximum(1 - jaw - nk, 0), "Jaw": jaw, "Neck": nk}
		# Torso
		add("chest", ell((0, 0.42, 2.3), (0.48, 0.74, 0.61)), 0, torso_w, "torso")
		add("belly", ell((0, -0.3, 2.23), (0.46, 0.87, 0.55)), 0.25, torso_w, "torso")
		add("rump", ell((0, -0.97, 2.26), (0.48, 0.58, 0.56)), 0.25, torso_w, "torso")
		add("scruff", ell((0, 0.66, 2.62), (0.36, 0.42, 0.3)), 0.2, torso_w, "torso")
		# Neck
		na, nb = (0, 0.6, 2.46), (0, 1.1, 2.82)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.55, 0, 1)
			wh = 0.7 * np.clip((t - 0.65) / 0.35, 0, 1)
			return {"Chest": wc, "Neck": np.maximum(1 - wc - wh, 0), "Head": wh}
		add("neck", cone(na, nb, 0.42, 0.36), 0.18, neck_w, "torso")
		# Head: round skull, fluffy ruff, a flat face, a soft brow and a small muzzle.
		add("skull", ell((0, 1.26, 3.03), (0.47, 0.46, 0.49)), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			for i, (a, b, r0, r1) in enumerate((
				((0.33, 1.3, 2.9), (0.45, 1.17, 2.74), 0.17, 0.105), ((0.26, 1.34, 2.78), (0.32, 1.22, 2.6), 0.17, 0.11))):
				add(f"ruff{s}{i}", cone((sx * a[0],) + a[1:], (sx * b[0],) + b[1:], r0, r1), 0.09, head_w, "ruff")
			add("eara" + s, ell((sx * 0.52, 1.17, 3.09), (0.155, 0.05, 0.17), rot_z(-sx * 22) @ rot_y(sx * 10)), 0.04,
				(lambda s, sx: lambda P: (lambda t: {"Ear" + s: t, "Head": 1 - t})(smoothstep(0.42, 0.52, sx * P[:, 0])))(s, sx), "ear", 0.012)
		add("face", ell((0, 1.5, 2.97), (0.33, 0.24, 0.34)), 0.08, head_w, "head")
		add("brow", cone((-0.17, 1.67, 3.185), (0.17, 1.67, 3.185), 0.062, 0.062), 0.08, head_w, "head")
		add("muzzle", ell((0, 1.7, 2.8), (0.2, 0.235, 0.145)), 0.1, head_w, "head")
		add("nose", ell((0, 1.82, 2.905), (0.068, 0.075, 0.055)), 0.06, head_w, "head")
		add("chin", ell((0, 1.67, 2.655), (0.145, 0.2, 0.07)), 0.03, head_w, "head")
		add("crown", ell((0, 1.22, 3.27), (0.44, 0.42, 0.27)), 0.06, head_w, "head")
		# Tail
		T = self.TAIL
		pts = [T[0], (0, -1.56, 2.72), T[1], (0, -1.92, 2.88), T[2], (0, -2.3, 2.72), T[3]]

		def tail_w(P):
			best, S = np.full(len(P), 9.0), np.zeros(len(P))
			for i in range(6):
				t = seg_t(P, pts[i], pts[i + 1])
				a, b = np.array(pts[i]), np.array(pts[i + 1])
				d = np.linalg.norm(P - (a + t[:, None] * (b - a)), axis=1)
				m = d < best
				best[m], S[m] = d[m], (i + t)[m]
			w1, w2, w3 = smoothstep(0.0, 0.6, S), smoothstep(1.6, 2.4, S), smoothstep(3.6, 4.4, S)
			return {"Hips": 1 - w1, "Tail1": w1 - w2 * w1, "Tail2": w2 - w3 * w2, "Tail3": w3 * w2}
		rad = (0.14, 0.13, 0.12, 0.12, 0.12, 0.12, 0.1)
		for i in range(6):
			add(f"tail{i}", cone(pts[i], pts[i + 1], rad[i], rad[i + 1]), 0.1 if i == 0 else 0.07, tail_w, "tail")
		# Limbs
		for s, sx in SIDES.items():
			for fb, par in (("F", "Chest"), ("B", "Hips")):
				n = f"Leg{fb}{s}_"
				sh, kn, an, tip = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]
				up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"

				def upper_w(P, sh=sh, kn=kn, par=par, up=up, lo=lo):
					t = seg_t(P, sh, kn)
					wp = 0.85 * np.clip(1 - t / 0.42, 0, 1)
					wl = 0.5 * np.clip((t - 0.84) / 0.16, 0, 1)
					return {par: wp, up: 1 - wp - wl, lo: wl}
				if fb == "F":
					add("shoulder" + s, ell((sx * 0.33, 0.62, 2.28), (0.21, 0.32, 0.38)), 0.14, const_w(Chest=0.75, **{up: 0.25}), "torso")
					r = (0.21, 0.15, 0.148, 0.098)
				else:
					add("thigh" + s, ell((sx * 0.3, -0.86, 2.02), (0.21, 0.36, 0.42), rot_x(12)), 0.16, const_w(Hips=0.55, **{up: 0.45}), "torso")
					r = (0.25, 0.165, 0.158, 0.098)
				add("up" + fb + s, cone(sh, kn, r[0], r[1]), 0.1, upper_w, "leg")
				add("lo" + fb + s, cone(kn, an, r[2], r[3]), 0.13, chain_w(kn, an, lo, parent=up, child=ho, top=0.16, bottom=0.1), "leg")
				# Hand or foot: a palm, three fingers and a thumb on the inside.
				hw = (lambda an, lo, ho: lambda P: (lambda t: {ho: t, lo: 1 - t})(smoothstep(an[2] + 0.06, an[2] - 0.06, P[:, 2])))(an, lo, ho)
				k = 1.0 if fb == "F" else 1.25
				pa, pb = (an[0], an[1] - 0.0, 0.1), (an[0] + sx * 0.005, an[1] + 0.17 * k, 0.075)
				add("palm" + fb + s, cone(pa, pb, 0.095, 0.088), 0.05, hw, "hand")
				for j, (dx, ln) in enumerate(((-0.085, 0.185), (0.0, 0.215), (0.085, 0.18))):
					a = (pb[0] + dx * 0.75, pb[1] + 0.03, 0.068)
					b = (pb[0] + dx * 1.35, pb[1] + 0.03 + ln, 0.05)
					add(f"finger{fb}{s}{j}", cone(a, b, 0.05, 0.046), 0.012, hw, "hand", 0.012)
				a = (an[0] - sx * 0.06, an[1] + 0.05, 0.065)
				b = (an[0] - sx * 0.19, an[1] + 0.05 + 0.13 * k, 0.05)
				add("thumb" + fb + s, cone(a, b, 0.05, 0.044), 0.015, hw, "hand", 0.012)
		return parts

	def protect(self, P):
		"""Fingers and the face keep more of their triangles."""
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		w = 0.55 * smoothstep(0.24, 0.12, z)
		w = np.maximum(w, 0.6 * smoothstep(1.45, 1.6, y) * smoothstep(2.5, 2.6, z))
		return np.maximum(w, 0.4 * smoothstep(0.44, 0.52, np.abs(x)) * smoothstep(2.9, 2.96, z))

	def uv_boost(self, c):
		if c[1] > 1.45 and c[2] > 2.5:
			return 2.2
		if c[1] > 1.0 and c[2] > 2.4:
			return 1.4
		if c[2] < 0.25:
			return 1.2
		return None

	def eye(self, sdf):
		g = (0.18, 1.0, 0.02)
		return L.seat_eye(sdf, (0.165, 1.2, 3.03), (0.0, 1.0, 0.0), 0.108, 0.3, g), 0.108, g, 44.0, 40.0

	# -- paint --
	def paint(self, parts, P, N, variant):
		c = {k: rgb(*v) for k, v in FUR[variant].items()}
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		up = union_parts(parts)
		region = np.array([p.region for p in up])[np.argmin(np.stack([p.sdf(P) for p in up], 1), 1)]
		se = lambda q, r, e=0.25: soft_ell(P, q, r, e)
		head = np.isin(region, ["head", "ruff", "ear"])
		limb = np.isin(region, ["leg", "hand"])
		# Coat: lighter along the top, pale underneath, soft brushed locks.
		col = np.tile(c["coat"], (len(P), 1))
		f = (z * 3.4 + 1.5 * y + 0.25 * np.sin(9 * ax + 5 * y) + 0.15 * np.sin(14 * y - 7 * ax)) % 1.0
		lock = smoothstep(0.0, 0.5, f) * (1 - f)
		thick = 1.5 if variant == "Snow" else 1.0
		col = mix(col, c["light"], 0.65 * smoothstep(0.1, 0.9, nz) * ~limb)
		col = mix(col, c["dark"], 0.17 * thick * (1 - lock) * smoothstep(-0.6, 0.2, nz) * ~head)
		col = mix(col, c["light"], 0.22 * thick * lock * ~limb)
		under = smoothstep(-0.15, -0.75, nz) * (~limb) * (~head) * (z > 1.5)
		inner = smoothstep(0.35, 0.8, -N[:, 0] * np.sign(x)) * limb * smoothstep(0.35, 0.8, z) * smoothstep(0.42, 0.34, ax)
		col = mix(col, c["under"], np.maximum(0.85 * under, 0.5 * inner))
		col = mix(col, c["dark"], 0.55 * limb * smoothstep(1.3, 0.35, z))
		col = mix(col, c["dark"], 0.6 * (region == "tail") * smoothstep(-2.1, -2.4, y))
		# Head: pale ruff round the face, darker cap.
		front = smoothstep(1.02, 1.3, y)
		col = mix(col, c["ruff"], 0.85 * head * front * smoothstep(3.12, 2.88, z))
		col = mix(col, c["dark"], 0.35 * head * smoothstep(3.3, 3.5, z))
		# The bare face: a heart of two lobes over the eyes narrowing to the chin.
		q = np.minimum(np.hypot((ax - 0.135) / 0.185, (z - 3.02) / 0.185), np.hypot(x / 0.215, (z - 2.8) / 0.215))
		fwd = smoothstep(1.4, 1.5, y)
		face = smoothstep(1.06, 0.94, q) * fwd * (region != "ear")
		rim = smoothstep(1.35, 1.0, q) * fwd * head
		col = mix(col, c["ruff"], 0.6 * rim)
		skin = np.tile(c["skin"], (len(P), 1)) * (0.95 + 0.07 * smoothstep(-0.5, 0.8, nz))[:, None]
		for sx in (-1, 1):
			skin = mix(skin, c["blush"], 0.6 * se((sx * 0.235, 1.62, 2.87), (0.1, 0.2, 0.085), 0.6))
		skin = mix(skin, np.minimum(c["skin"] * 1.09, 1), 0.7 * se((0, 1.84, 2.78), (0.17, 0.16, 0.12), 0.5))
		skin = mix(skin, c["skin"] * 0.8, 0.35 * smoothstep(0.07, 0.0, np.abs(z - 3.125 - 0.02 * np.cos(ax * 12))) * (ax < 0.26))
		col = mix(col, skin, face)
		ink = c["skin"] * (0.42 if variant != "Black" else 0.35)
		for sx in (-1, 1):  # nostrils
			col = mix(col, ink, 0.9 * se((sx * 0.032, 1.888, 2.888), (0.017, 0.04, 0.013), 0.4))
		mz = 2.722 + 0.55 * ax ** 2  # a small smile
		line = smoothstep(0.013, 0.004, np.abs(z - mz)) * smoothstep(0.165, 0.14, ax) * smoothstep(1.62, 1.7, y)
		col = mix(col, ink, 0.85 * line)
		col = mix(col, ink, 0.4 * se((0, 1.9, 2.835), (0.007, 0.05, 0.035), 0.5))
		# Ears: skin inside
		inn = (region == "ear") * smoothstep(0.1, 0.5, N[:, 1]) * smoothstep(1.1, 0.8, np.hypot((ax - 0.54) / 0.095, (z - 3.09) / 0.12))
		col = mix(col, mix(c["skin"], c["blush"], 0.4), inn)
		# Hands and feet
		hand = smoothstep(0.27, 0.19, z) * limb
		col = mix(col, c["hand"] * 1.0, hand)
		nail = np.zeros(len(P))
		for p in up:
			if p.name.startswith(("finger", "thumb")):
				b = self.tips[p.name]
				nail = np.maximum(nail, soft_ell(P, (b[0], b[1] + 0.025, b[2] + 0.04), (0.03, 0.032, 0.03), 0.3))
		col = mix(col, np.minimum(c["hand"] * 1.25 + 0.05, 1), 0.7 * nail * (nz > 0.1))
		shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		return np.clip(col * shade[:, None], 0, 1)

	@property
	def tips(self):
		"""Finger tips by part name (as laid out in build_parts)."""
		out = {}
		for s, sx in SIDES.items():
			for fb, L_, k in (("F", self.FL_, 1.0), ("B", self.BL_, 1.25)):
				ax, ay = sx * L_["an"][0], L_["an"][1]
				py = ay + 0.17 * k + 0.03
				for j, (dx, ln) in enumerate(((-0.085, 0.185), (0.0, 0.215), (0.085, 0.18))):
					out[f"finger{fb}{s}{j}"] = (ax + sx * 0.005 + dx * 1.35, py + ln, 0.05)
				out[f"thumb{fb}{s}"] = (ax - sx * 0.19, ay + 0.05 + 0.13 * k, 0.05)
		return out

	# -- motion --
	def posed(self, clip, t, bone, point):
		"""Where a rest-pose point carried by `bone` is at t (world)."""
		B, M = self.bones(), self.motion(clip, t)
		chain = []
		while bone:
			chain.append(bone)
			bone = B[bone][2]
		p = Vector(point)
		for b in chain:
			R, tr = M.get(b, (None, None))
			h = Vector(B[b][0])
			p = (R or Matrix.Identity(3)) @ (p - h) + h + (Vector(tr) if tr else Vector())
		return p

	def air(self, clip, f, key):
		fb, sx = key[0], SIDES[key[1]]
		n = self.CLIPS[clip]
		if clip == "Graze":
			if key != "FR":
				return 0.0, 0.0, -3.0, 0.0  # planted
			# Twice a loop: reach out, pick, bring it to the mouth, nibble, down again.
			u = (f % 48) / 48
			k = lambda pts: loop_keys(u, pts)
			lift = k([(0.0, 0), (0.08, 0.5), (0.2, 0), (0.29, 0), (0.42, 1), (0.8, 1), (0.93, 0.35), (0.98, 0.0)])
			t = f / n
			A0 = Vector((sx * self.FL_["an"][0],) + self.FL_["an"][1:])
			carried = self.posed(clip, t, "Chest", A0)
			mouth = self.posed(clip, t, "Head", (0.05, 1.95, 2.66))
			reach = k([(0.0, 0.0), (0.1, 0.16), (0.2, 0.34), (0.29, 0.34), (0.45, 0), (0.95, 0)])
			nib = 0.03 * math.sin(TAU * u * 8) * pulse(u, 0.62, 0.17)
			ground = A0 + Vector((-0.05 * reach, reach, 0.35 * lift if u < 0.25 else 0.0))
			up = L.smoothstep(0, 1, np.array(lift)).item() if u >= 0.25 else 0.0
			want = ground.lerp(mouth + Vector((0.03, 0.0 + nib, -0.4 + nib)), up)
			d = want - carried
			return d.x, d.y, d.z + (0.0 if lift > 0.01 or reach > 0.01 else -1.0), 128 * up - 35 * lift * (1 - up)
		if clip == "Startle":
			k = lambda pts: spline(f, pts)
			if fb == "F":  # arms thrown up
				up = k([(0, 0), (6, 0), (9, 0.35), (13, 1), (18, 0.95), (22, 0.25), (25, 0), (32, 0)])
				wave = up * math.sin(f * 1.5 + (0 if sx > 0 else 1.6))
				return sx * (0.42 * up + 0.05 * wave), 0.35 * up, 2.0 * up + 0.1 * wave - 0.05 * (1 - up), 95 * up
			a = k([(0, 0), (11, 0), (15, 1), (18, 0.6), (20, 0), (32, 0)])
			return sx * 0.06 * a, 0.18 * a, 0.12 * a, -28 * a
		# Struggle: the hind feet dig in, the hands snatch at the rope and slap down again in turn.
		if fb == "B":
			hop = spline(f, [(0, 0), (3, 0), (5, 1), (7, 0), (12, 0), (15, 0), (17, 1), (19, 0)], n)
			on = (key == "BL") == (f % n < 12)
			return 0.0, 0.05 * hop, (0.22 * hop if on and hop > 0.01 else -3.0), -25 * hop
		w = spline((f + (0 if sx > 0 else 12)) % n, [(0, 0), (4, 0.9), (8, 1), (11, 0.35), (13, 0), (20, 0)], n)
		w = max(w, 0.0)
		return -sx * 0.1 * w, 0.35 * w + 0.12 * math.sin(f * TAU / 6) * w, 1.25 * w - (0.0 if w > 0.02 else 3.0), 60 * w

	def motion(self, clip, t):
		b = {}
		s = lambda k, p=0.0: math.sin(TAU * t * k + p)
		if clip == "Idle":
			br = s(3)
			look = loop_keys(t, [(0, 0), (0.1, 0), (0.18, 26), (0.34, 26), (0.44, -4), (0.6, -28), (0.76, -26), (0.86, 0)])
			tilt = loop_keys(t, [(0, 0), (0.22, 0), (0.27, 13), (0.35, 13), (0.41, 0), (0.62, 0), (0.67, -14), (0.75, -14), (0.82, 0)])
			b["Hips"] = (Ry(1.2 * s(1)), V(0.02 * s(1), 0, 0.006 * br - 0.02))
			b["Spine"] = (Rx(0.8 * br), None)
			b["Chest"] = (Rz(0.1 * look) @ Rx(0.7 * br), V(0, 0, 0.012 * br))
			b["Neck"] = (Rz(0.4 * look) @ Rx(2 * s(2)), None)
			b["Head"] = (Rz(0.5 * look) @ Ry(tilt) @ Rx(2.5 * s(2, 1.0) - 0.15 * abs(tilt)), None)
			b["Jaw"] = (Rx(-5 * (0.5 + 0.5 * s(10)) * pulse(t, 0.5, 0.08)), None)
			fl = 14 * (pulse(t, 0.3, 0.03) + pulse(t, 0.36, 0.03))
			b["EarL"], b["EarR"] = (Rz(fl), None), (Rz(-14 * pulse(t, 0.7, 0.04)), None)
			b["Tail1"] = (Rz(9 * s(1)) @ Rx(3 * s(2)), None)
			b["Tail2"] = (Rz(11 * s(1, -0.7)) @ Rx(4 * s(2, -0.6)), None)
			b["Tail3"] = (Rz(14 * s(1, -1.4)) @ Rx(8 * s(2, -1.2)), None)
		elif clip == "Walk":
			b["Hips"] = (Rz(3 * s(1)) @ Ry(3.5 * s(1, 0.4)) @ Rx(1.2 * s(2)), V(0, 0, -0.06 - 0.025 * math.cos(TAU * 2 * t)))
			b["Spine"] = (Rz(-2 * s(1)) @ Ry(-2.5 * s(1, 0.4)), None)
			b["Chest"] = (Rz(-3.5 * s(1)) @ Ry(-2.5 * s(1, -0.3)), None)
			b["Neck"] = (Rz(1.5 * s(1)) @ Rx(-3 + 3 * s(2, 0.6)), None)
			b["Head"] = (Rz(1.5 * s(1)) @ Rx(2 - 2.6 * s(2, 0.4)), None)
			b["Tail1"] = (Rz(8 * s(1)) @ Rx(-4 + 2 * s(2)), None)
			b["Tail2"] = (Rz(9 * s(1, -0.8)) @ Rx(3 * s(2, -0.8)), None)
			b["Tail3"] = (Rz(11 * s(1, -1.6)) @ Rx(6 * s(2, -1.5)), None)
		elif clip in ("Run", "Flee"):
			self.bound(b, clip, t)
		elif clip == "Graze":
			u = (t * 2) % 1.0
			eat = loop_keys(u, [(0.0, 0.2), (0.12, 0), (0.29, 0), (0.42, 1), (0.8, 1), (0.95, 0.3)])
			chew = s(24) * max(eat, 0.35)
			b["Hips"] = (Rx(17 + 1.5 * eat), V(0, -0.14, -0.52))
			b["Spine"] = (Rx(-9 + 0.6 * s(4)), None)
			b["Chest"] = (Rx(-13 + 5 * eat) @ Ry(-3 + 3 * eat), None)
			b["Neck"] = (Rz(3 * s(2)) @ Rx(-26 + 16 * eat), None)
			b["Head"] = (Rz(4 * s(2, 0.8) - 5 * (1 - eat)) @ Ry(4 * s(1) * eat) @ Rx(-20 + 12 * eat + 1.6 * chew), None)
			b["Jaw"] = (Rx(-5 - 5 * chew), None)
			b["EarL"], b["EarR"] = (Rz(4 * chew), None), (Rz(-4 * chew), None)
			b["Tail1"] = (Rz(12 * s(1)) @ Rx(22), None)
			b["Tail2"] = (Rz(12 * s(1, -0.8)) @ Rx(6), None)
			b["Tail3"] = (Rz(14 * s(1, -1.6)) @ Rx(-10), None)
		elif clip == "Startle":
			f = t * self.CLIPS[clip]
			k = lambda *p: spline(f, p)
			pitch = k((0, 0), (3, 5), (7, -5), (10, 18), (13, 40), (17, 38), (21, 12), (24, -4), (28, 1), (32, 0))
			rise = k((0, 0), (2, 0.03), (7, -0.42), (10, -0.2), (13, 0.32), (15.5, 0.52), (18, 0.3), (20, -0.12), (22, -0.3), (26, -0.03), (32, 0))
			b["Hips"] = (Rx(pitch), V(0, k((0, 0), (7, -0.1), (14, 0.12), (22, 0.02), (32, 0)), rise))
			arch = k((0, 0), (7, -7), (13, 9), (18, 6), (22, -7), (27, 1), (32, 0))
			b["Spine"], b["Chest"] = (Rx(arch), None), (Rx(arch), None)
			shake = k((0, 0), (12, 0), (14, 9), (16, -9), (18, 6), (21, 0), (32, 0))
			b["Neck"] = (Rx(k((0, 0), (2, 9), (7, 9), (13, -14), (18, -14), (22, 6), (32, 0))), None)
			b["Head"] = (Rz(shake) @ Rx(k((0, 0), (2, 8), (7, 4), (13, -20), (18, -18), (22, 5), (32, 0))), None)
			b["Jaw"] = (Rx(k((0, 0), (3, -12), (7, -10), (12, -26), (18, -26), (22, -8), (27, 0), (32, 0))), None)
			e = k((0, 0), (3, 18), (12, 22), (20, 8), (32, 0))
			b["EarL"], b["EarR"] = (Rz(e), None), (Rz(-e), None)
			tl = k((0, 0), (4, -16), (13, -22), (20, 14), (26, -4), (32, 0))
			b["Tail1"], b["Tail2"], b["Tail3"] = (Rx(tl), None), (Rx(tl), None), (Rx(1.4 * tl), None)
		elif clip == "Struggle":
			yank = s(2, -0.6)
			side = s(1)
			b["Hips"] = (Rz(5 * side) @ Ry(4 * side) @ Rx(15 + 7 * yank), V(0.04 * side, -0.14 - 0.12 * yank, -0.38 - 0.05 * yank))
			b["Spine"] = (Rz(-6 * side) @ Rx(-3 - 4 * yank), None)
			b["Chest"] = (Rz(-7 * s(1, 0.5)) @ Ry(-6 * side) @ Rx(-4 + 4 * yank), None)
			b["Neck"] = (Rz(18 * s(2, 0.9)) @ Rx(-8 + 9 * s(4, 0.3)), None)
			b["Head"] = (Rz(18 * s(2, 0.3)) @ Ry(-12 * s(2, 0.7)) @ Rx(-3 + 9 * s(4, -0.5)), None)
			b["Jaw"] = (Rx(-15 - 8 * s(4)), None)
			b["EarL"], b["EarR"] = (Rz(12 + 8 * s(4)), None), (Rz(-12 - 8 * s(4, 1)), None)
			b["Tail1"] = (Rz(20 * s(2)) @ Rx(-8), None)
			b["Tail2"] = (Rz(22 * s(2, -0.8)), None)
			b["Tail3"] = (Rz(26 * s(2, -1.6)), None)
		elif clip == "Exhausted":
			br = s(4) + 0.25 * s(8)
			b["Hips"] = (Ry(2 * s(1)) @ Rx(7 + 0.8 * br), V(0.03 * s(1), -0.12, -0.82 + 0.02 * br))
			b["Spine"] = (Rx(-10 + 2 * br), V(0, 0, 0.03 * br))
			b["Chest"] = (Rx(-9 + 2.2 * br), V(0, 0, 0.035 * br))
			b["Neck"] = (Rz(4 * s(1, -0.4)) @ Rx(-14 + 3 * s(4, -0.7)), None)
			b["Head"] = (Rz(3 * s(1, -1)) @ Ry(5 * s(1, 0.4)) @ Rx(-8 + 3 * s(4, -1.2)), None)
			b["Jaw"] = (Rx(-12 - 4 * s(8)), None)
			b["EarL"], b["EarR"] = (Rz(10) @ Ry(-10), None), (Rz(-10) @ Ry(10), None)
			b["Tail1"] = (Rx(48 + 2 * s(1)), None)
			b["Tail2"] = (Rz(5 * s(1, -0.6)) @ Rx(28), None)
			b["Tail3"] = (Rz(6 * s(1, -1.2)) @ Rx(-6), None)
		return b

	def bound(self, b, clip, t):
		"""Bounding gallop: the hind feet push, a stretched flight, the hands land, the body gathers."""
		big = 1.0 if clip == "Flee" else 0.0
		g = self.GAITS[clip]
		dB, tf = g["duty"]["B"], g["phase"]["FL"]
		K = lambda *p: loop_keys(t, p)
		mid = (dB + tf) / 2
		hz = 0.2 + 0.08 * big
		rise = K((0.0, -0.22), (dB * 0.6, -0.16), (dB, -0.02), (mid, hz), (tf, -0.02), (tf + 0.13, -0.18), (0.86, -0.06))
		pa = 9 + 3 * big
		pitch = K((0.0, -0.2 * pa), (dB * 0.7, 0.7 * pa), (dB + 0.06, 0.7 * pa), (mid, 0.1 * pa), (tf + 0.02, -0.7 * pa), (tf + 0.16, -1.0 * pa), (0.88, -0.7 * pa))
		surge = K((0.0, 0.0), (dB, -0.06), (mid, 0.06), (tf + 0.05, 0.1), (0.86, 0.05))
		b["Hips"] = (Rx(pitch), V(0, surge, rise))
		flex = 11 + 5 * big
		curl = K((0.0, 0.9 * flex), (dB, -0.6 * flex), (mid, -flex), (tf + 0.05, -0.3 * flex), (0.84, flex))
		b["Spine"] = (Rx(-0.7 * curl), V(0, -0.004 * curl, 0))
		b["Chest"] = (Rx(-0.5 * curl), V(0, -0.004 * curl, 0))
		nod = K((0.0, 2), (dB, -2), (tf, 4), (tf + 0.12, -3), (0.9, 1))
		b["Neck"] = (Rx(-9 - 6 * big + nod - 0.4 * pitch + 0.5 * curl), None)
		b["Head"] = (Rx(8 + 5 * big - 0.5 * pitch + 0.5 * curl), None)
		b["Jaw"] = (Rx(-7 * big + 2 * big * nod * 0.5), None)
		e = 8 + 14 * big + 1.5 * nod
		b["EarL"], b["EarR"] = (Rz(e), None), (Rz(-e), None)
		wave = lambda d: math.sin(TAU * (t - d))
		b["Tail1"] = (Rx(6 + 8 * big + 9 * wave(0.1)), None)
		b["Tail2"] = (Rx(-10 * big + 11 * wave(0.28)), None)
		b["Tail3"] = (Rx(-16 - 12 * big + 13 * wave(0.45)), None)


if __name__ == "__main__":
	kit.Animator = MonkeyAnimator
	L.run_quad(Macaque())
