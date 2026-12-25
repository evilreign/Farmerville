"""Farmerville macaque generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/macaque.py --draft      # quick model, checks and previews in /tmp/lagoon/Macaque
    /tmp/bvenv/bin/python assets/blender/macaque.py --preview    # textures + models + clips + checks + previews

Follows assets/blender/ANIMAL_SPEC.md, built with lagoon_kit.py (eyes, eyelids, Squint, neck, export, previews) and
lagoon_skin.py (fur strokes shaded into the texture) on the quadruped engine in rabbit.py.

Shaped after a rhesus macaque. Size: 2.9 studs at the shoulder, 3.4 to the crown, about 3.5 nose to rump.

Mesh: soft SDF parts: a stocky, furry body with a deep chest and heavy shoulders, thick upper arms and thighs, slim
forearms, long hands with four fingers and a thumb. The head sits low and forward on a thick ruff. The face is an
adult macaque's: a low forehead, a brow ridge shading small close-set eyes, a long flat nose and a deep square muzzle
with a wide mouth (a real slit, dark pink inside), cheek fur swept back, small ears half hidden in it. The tail is
half as long as the body, arching out and hanging.

Rig: the shared quadruped bones plus Jaw and the four eyelid bones. Elbows and knees turn with the limb
(`MonkeyAnimator`), so an arm can also be raised over the head.

Variants: Brown (rhesus: grey-brown, golden over the rump, pink face), Snow (Japanese: thick pale coat, red face),
Black (crested: near black, a crest on its crown, dark face, amber eyes), Golden (tawny gold, tan face).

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
import lagoon_skin as K  # noqa: E402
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


FUR = {  # coat, light (top), under (belly, inner limbs), dark, rump, skin (face), blush, hand, ruff
	"Brown": dict(coat=(132, 110, 84), light=(164, 142, 110), under=(206, 192, 168), dark=(84, 68, 52), rump=(176, 122, 66), skin=(222, 164, 142), blush=(206, 118, 104), hand=(122, 92, 80), ruff=(178, 158, 126)),
	"Snow": dict(coat=(178, 168, 152), light=(212, 204, 190), under=(228, 222, 210), dark=(122, 112, 100), rump=(168, 152, 130), skin=(214, 118, 104), blush=(190, 76, 72), hand=(108, 84, 78), ruff=(224, 218, 206)),
	"Black": dict(coat=(50, 46, 48), light=(78, 72, 74), under=(76, 68, 68), dark=(26, 24, 27), rump=(58, 50, 48), skin=(84, 70, 70), blush=(104, 80, 78), hand=(54, 47, 49), ruff=(66, 60, 63)),
	"Golden": dict(coat=(190, 128, 62), light=(222, 168, 94), under=(236, 210, 164), dark=(124, 74, 36), rump=(202, 116, 46), skin=(206, 160, 126), blush=(196, 118, 92), hand=(110, 78, 60), ruff=(230, 190, 122)),
}
FINGERS = ((-0.099, 0.175), (-0.034, 0.215), (0.034, 0.21), (0.099, 0.165))  # x and length
SLIT_Y = 1.62  # corner of the mouth
SHUT = 4.0  # degrees that close the modelled gap between the lips


def mouth_z(x, y):
	"""The long lip line of a macaque, dropping a little toward the corners."""
	return 2.7 - 0.35 * np.abs(x) ** 1.6 + 0.03 * smoothstep(1.7, 1.95, y)


def slit(P):
	x, y, z = P.T
	room = smoothstep(0.15, 0.05, np.abs(x)) * smoothstep(1.95, 1.85, y) * smoothstep(1.62, 1.7, y)
	return np.maximum(np.abs(z - mouth_z(x, y)) - (0.014 + 0.006 * room), SLIT_Y - y)


class Macaque(L.Quad):
	SPECIES = "Macaque"
	VARIANTS = ["Brown", "Snow", "Black", "Golden"]
	VOXEL = 0.026
	TARGET_TRIS = 3740
	TRIS_RANGE = (6000, 14000)  # about 4,400 of body, the rest is fur
	MAX_KB = 3072
	TEX = 1024
	PROTECT_FACTOR = 1.0
	GRID_LO = (-0.8, -2.75, -0.05)
	GRID_HI = (0.8, 2.1, 3.85)
	SIZE_RANGE = ((1.0, 1.5), (3.8, 4.6), (3.2, 3.6))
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
	NECK = dict(at=(0, 0.93, 2.6), axis=(0, 0.8, 0.6), reach=0.72)
	WHITES = dict(sclera=(236, 230, 220), iris_r=0.74, iris_w=0.72, pupil_r=0.38)  # whites at the corners, also in the staredown squint
	LOOK = {
		"Brown": dict(WHITES, iris=(156, 96, 44), white=(92, 60, 42)),
		"Snow": dict(WHITES, iris=(178, 116, 50), white=(100, 58, 44)),
		"Black": dict(WHITES, iris=(190, 116, 42), white=(52, 38, 34), pupil_r=0.36),
		"Golden": dict(WHITES, iris=(140, 84, 40), white=(90, 56, 38), pupil_r=0.4),
	}
	LID = {"Brown": (206, 146, 126), "Snow": (196, 100, 90), "Black": (76, 63, 63), "Golden": (190, 142, 110)}
	SQUINT_COVER = (0.6, 0.17, 18.0)  # lagoon_kit.squint_amounts: upper lid down 60 % of the eye, lower up 17 %, tilted
	LID_TOP = {"Brown": (240, 222, 208), "Snow": (246, 228, 220), "Black": (176, 160, 156), "Golden": (244, 224, 196)}  # the upper lid where it is under the skin at rest: lighter, it shows as the lid comes down
	LID_BLEND = (21.0, 33.0)  # tucked under the brow: by angle from the edge, not by depth under the skin
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}  # smooth lids: 336 triangles (was 360)
	LID_LIP_K = False  # no dark streaks across the lids

	# -- anatomy --
	TAIL = [(0, -1.4, 2.5), (0, -1.82, 2.6), (0, -2.16, 2.32), (0, -2.32, 1.86)]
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
			"Jaw": ((0, 1.38, 2.72), (0, 1.88, 2.62), "Head"),
		}
		for i in range(3):
			B[f"Tail{i + 1}"] = (self.TAIL[i], self.TAIL[i + 1], f"Tail{i}" if i else "Hips")
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.37, 1.16, 2.98), (sx * 0.55, 1.08, 3.04), "Head")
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
			dz = z - mouth_z(P[:, 0], y)
			jaw = np.where(y > SLIT_Y, smoothstep(0.006, -0.006, dz), 0.7 * smoothstep(0.05, -0.08, dz) * smoothstep(1.46, SLIT_Y, y))
			nk = 0.7 * smoothstep(1.25, 0.95, y) * smoothstep(3.1, 2.75, z) * (1 - jaw)
			return {"Head": np.maximum(1 - jaw - nk, 0), "Jaw": jaw, "Neck": nk}
		# Torso: thick fur over a deep chest; the back runs almost level to a rounded rump.
		add("chest", ell((0, 0.44, 2.24), (0.53, 0.72, 0.7)), 0, torso_w, "torso")
		add("belly", ell((0, -0.3, 2.2), (0.51, 0.9, 0.62)), 0.25, torso_w, "torso")
		add("rump", ell((0, -0.98, 2.24), (0.52, 0.58, 0.6)), 0.25, torso_w, "torso")
		add("scruff", ell((0, 0.7, 2.62), (0.43, 0.5, 0.36)), 0.2, torso_w, "torso")
		# Neck
		na, nb = (0, 0.6, 2.42), (0, 1.08, 2.74)

		def neck_w(P):
			t = seg_t(P, na, nb)
			wc = np.clip(1 - t / 0.55, 0, 1)
			wh = 0.7 * np.clip((t - 0.65) / 0.35, 0, 1)
			return {"Chest": wc, "Neck": np.maximum(1 - wc - wh, 0), "Head": wh}
		add("neck", cone(na, nb, 0.5, 0.42), 0.18, neck_w, "torso")
		# Head: a low cranium, cheek fur swept back, brow ridge, long flat nose, deep muzzle.
		add("skull", ell((0, 1.17, 2.98), (0.385, 0.45, 0.38)), 0.12, head_w, "head")
		for s, sx in SIDES.items():
			for i, (a, b, r0, r1) in enumerate((
				((0.25, 1.36, 2.9), (0.41, 1.0, 2.82), 0.15, 0.075), ((0.23, 1.38, 2.77), (0.39, 1.04, 2.6), 0.15, 0.07),
				((0.16, 1.4, 2.66), (0.26, 1.12, 2.45), 0.13, 0.08))):
				add(f"ruff{s}{i}", cone((sx * a[0],) + a[1:], (sx * b[0],) + b[1:], r0, r1), 0.07, head_w, "ruff")
			add("eara" + s, ell((sx * 0.445, 1.12, 3.03), (0.115, 0.045, 0.135), rot_z(-sx * 32) @ rot_y(sx * 12)), 0.035,
				(lambda s, sx: lambda P: (lambda t: {"Ear" + s: t, "Head": 1 - t})(smoothstep(0.38, 0.46, sx * P[:, 0])))(s, sx), "ear", 0.012)
			add("browl" + s, cone((sx * 0.04, 1.6, 3.085), (sx * 0.205, 1.52, 3.075), 0.055, 0.05), 0.05, head_w, "head")
			add("cheek" + s, ell((sx * 0.15, 1.52, 2.86), (0.1, 0.14, 0.13)), 0.07, head_w, "head")
		add("face", ell((0, 1.42, 2.93), (0.27, 0.2, 0.3)), 0.08, head_w, "head")
		add("nose", cone((0, 1.56, 3.0), (0, 1.87, 2.84), 0.052, 0.05), 0.06, head_w, "head")
		add("nosetip", ell((0, 1.9, 2.835), (0.075, 0.05, 0.045)), 0.03, head_w, "head")
		add("muzzle", cone((0, 1.55, 2.8), (0, 1.81, 2.765), 0.185, 0.155), 0.06, head_w, "head")
		add("chin", cone((0, 1.5, 2.67), (0, 1.76, 2.655), 0.15, 0.12), 0.04, head_w, "head")
		if self.crest:
			add("crown", cone((0, 1.3, 3.3), (0, 0.92, 3.4), 0.1, 0.05), 0.09, head_w, "head")
		parts.append(Part("mouth", slit, 0.01, None, "mouth", 0.025, "sub"))
		# Tail
		T = self.TAIL
		pts = [T[0], (0, -1.62, 2.6), T[1], (0, -2.02, 2.5), T[2], (0, -2.26, 2.1), T[3]]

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
		rad = (0.16, 0.135, 0.125, 0.125, 0.125, 0.115, 0.075)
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
					add("shoulder" + s, ell((sx * 0.33, 0.62, 2.28), (0.25, 0.36, 0.46)), 0.14, const_w(Chest=0.75, **{up: 0.25}), "torso")
					r = (0.25, 0.165, 0.165, 0.1)
				else:
					add("thigh" + s, ell((sx * 0.31, -0.84, 1.98), (0.25, 0.42, 0.5), rot_x(12)), 0.16, const_w(Hips=0.55, **{up: 0.45}), "torso")
					r = (0.31, 0.19, 0.18, 0.1)
				add("up" + fb + s, cone(sh, kn, r[0], r[1]), 0.1, upper_w, "leg")
				add("lo" + fb + s, cone(kn, an, r[2], r[3]), 0.13, chain_w(kn, an, lo, parent=up, child=ho, top=0.16, bottom=0.1), "leg")
				# Hand or foot: a palm, three fingers and a thumb on the inside.
				hw = (lambda an, lo, ho: lambda P: (lambda t: {ho: t, lo: 1 - t})(smoothstep(an[2] + 0.06, an[2] - 0.06, P[:, 2])))(an, lo, ho)
				k = 1.0 if fb == "F" else 1.25
				pa, pb = (an[0], an[1] - 0.0, 0.1), (an[0] + sx * 0.005, an[1] + 0.17 * k, 0.075)
				add("palm" + fb + s, cone(pa, pb, 0.095, 0.088), 0.05, hw, "hand")
				for j, (dx, ln) in enumerate(FINGERS):
					a = (pb[0] + dx * 0.8, pb[1] + 0.03, 0.068)
					b = (pb[0] + dx * 1.35, pb[1] + 0.03 + ln, 0.05)
					add(f"finger{fb}{s}{j}", cone(a, b, 0.041, 0.034), 0.01, hw, "hand", 0.012)
				a = (an[0] - sx * 0.06, an[1] + 0.05, 0.065)
				b = (an[0] - sx * 0.19, an[1] + 0.05 + 0.13 * k, 0.05)
				add("thumb" + fb + s, cone(a, b, 0.045, 0.036), 0.015, hw, "hand", 0.012)
		return parts

	crest = False

	def protect(self, P):
		"""Fingers and the face keep more of their triangles."""
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		w = 0.5 * smoothstep(0.24, 0.12, z)
		w = np.maximum(w, 0.65 * smoothstep(1.42, 1.55, y) * smoothstep(2.5, 2.6, z))
		w = np.maximum(w, 0.9 * smoothstep(0.04, 0.0, np.abs(slit(P))) * (y > SLIT_Y - 0.05) * (z > 2.4))
		return np.maximum(w, 0.4 * smoothstep(0.4, 0.46, np.abs(x)) * smoothstep(2.88, 2.94, z))

	def uv_boost(self, c):
		if c[1] > 1.45 and c[2] > 2.5:
			return 2.2
		if c[1] > 1.0 and c[2] > 2.4:
			return 1.4
		if c[2] < 0.25:
			return 1.2
		return None

	def eye(self, sdf):
		g = (0.14, 1.0, 0.0)
		return L.seat_eye(sdf, (0.118, 1.2, 2.985), (0.0, 1.0, 0.0), 0.078, 0.36, g), 0.078, g, 44.0, 40.0

	# -- coat --
	def coat(self, parts, P, N):
		"""Locks of fur (fur_locks.py): long on the cheeks, shoulders and flanks, short on the brow and hands."""
		x, y, z = P.T
		ax = np.abs(x)
		region = self.regions(parts, P)
		limb, tail, head = region == "leg", region == "tail", np.isin(region, ["head", "ruff"])
		ln = 0.28 + 0.06 * smoothstep(0.2, 0.7, y) * smoothstep(2.0, 2.5, z)  # the mantle over the shoulders
		ln = np.where(limb, 0.2 * smoothstep(0.1, 0.8, z) + 0.07, ln)
		ln = np.where(tail, 0.2, ln)
		ln = np.where(head, 0.11 + 0.14 * smoothstep(1.5, 1.05, y), ln)
		ln = np.where((region == "ruff"), 0.17 + 0.14 * smoothstep(1.45, 1.1, y), ln)
		off = (self.bare(P) > 0.05) | (region == "ear") | (region == "hand") | (z < 0.3) | (y > 1.6) | ((y > 1.52) & (np.abs(z - 2.99) < 0.09))
		ln = np.where(off, 0.0, ln)
		body = np.stack([0.15 * np.sign(x) * smoothstep(0, 0.2, ax), np.full(len(P), -0.85), -0.25 - 0.55 * smoothstep(0.15, 0.45, ax)], 1)
		down = np.stack([0.0 * x, np.full(len(P), -0.35), np.full(len(P), -1.0)], 1)
		back = np.stack([1.1 * x, np.full(len(P), -1.0), 0.9 * (z - 2.95) - 0.25], 1)
		T = np.array(self.TAIL, float)
		seg = np.argmin(np.stack([np.linalg.norm(P - (T[i] + T[i + 1]) / 2, axis=1) for i in range(3)], 1), 1)
		flow = np.where(head[:, None], back, np.where(limb[:, None], down, np.where(tail[:, None], (T[1:] - T[:-1])[seg], body)))
		return dict(length=ln, width=0.5 * ln, lift=np.where(head | tail, 0.26, 0.22), flow=flow)

	# -- paint --
	def regions(self, parts, P):
		up = union_parts(parts)
		return np.array([p.region for p in up])[np.argmin(np.stack([p.sdf(P) for p in up], 1), 1)]

	@staticmethod
	def bare(P):
		"""0..1: the bare skin of the face, narrow between the eyes and wide on the muzzle."""
		x, y, z = P.T
		eyes = np.hypot((np.abs(x) - 0.105) / 0.125, (z - 2.99) / 0.1)
		cheek = np.hypot(x / 0.215, (z - 2.86) / 0.13)
		muz = np.where(y > 1.6, np.hypot(x / 0.3, (z - 2.74) / 0.25), 9)
		return smoothstep(1.08, 0.92, np.min([eyes, cheek, muz], 0)) * smoothstep(1.4, 1.47, y)

	def fur(self, P):
		"""-1..1 brushed strokes that follow the coat: back and down over the body, down the limbs, back over the head."""
		x, y, z = P.T
		out = np.zeros(len(P))
		head = smoothstep(1.0, 1.25, y)
		limb = smoothstep(1.75, 1.45, z)
		q = P + 0.05 * np.stack([K.noise(P, 3, i) for i in (1, 2, 3)], 1)
		for w, d in ((head, (0, -0.93, -0.37)), ((1 - head) * (1 - limb), (0, -0.8, -0.6)), ((1 - head) * limb, (0, -0.12, -0.99))):
			d = np.array(d)
			side = np.array([0, d[2], -d[1]])
			c = np.stack([q[:, 0] * 11, q @ side * 11, q @ d * 2.4], 1)
			out += w * (0.65 * K.noise(c, 1, 61) + 0.35 * K.noise(c, 2, 62))
		return out

	def relief(self, parts, P, N):
		x, y, z = P.T
		bare = np.maximum(self.bare(P), smoothstep(0.27, 0.19, z))
		h = 0.011 * self.fur(P) * (1 - bare)
		# Creases of the face: under the eyes, from the nose to the corners of the mouth, over the brow.
		ax = np.abs(x)
		f = self.bare(P)
		h -= 0.008 * f * K.groove(np.hypot((ax - 0.12) / 1.25, z - 2.99) - 0.105, 0.012) * (z < 2.96)
		h -= 0.010 * f * K.groove(ax - 0.085 - 0.55 * (2.86 - z), 0.013) * smoothstep(2.88, 2.84, z) * smoothstep(2.7, 2.76, z)
		h -= 0.007 * f * K.lines(z, 0.045, 0.008) * smoothstep(3.02, 3.06, z)
		return h

	def paint(self, parts, P, N, variant):
		c = {k: rgb(*v) for k, v in FUR[variant].items()}
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax, nz = np.abs(x), N[:, 2]
		region = self.regions(parts, P)
		se = lambda q, r, e=0.25: soft_ell(P, q, r, e)
		head = np.isin(region, ["head", "ruff", "ear"])
		limb = np.isin(region, ["leg", "hand"])
		fur, wob = self.fur(P), K.fbm(P, 1.6, 3, 8)
		# Coat: grizzled, lighter along the top, warm over the rump and thighs, pale underneath.
		col = np.tile(c["coat"], (len(P), 1))
		col = mix(col, c["light"], 0.6 * smoothstep(0.1, 0.9, nz + 0.4 * wob) * ~limb)
		col = mix(col, c["rump"], 0.55 * smoothstep(-0.15, -0.95, y + 0.3 * wob) * smoothstep(0.9, 1.7, z) * (region != "tail"))
		under = smoothstep(-0.1, -0.75, nz + 0.2 * wob) * ~limb * ~head * (z > 1.4)
		inner = smoothstep(0.3, 0.8, -N[:, 0] * np.sign(x)) * limb * smoothstep(0.35, 0.8, z)
		col = mix(col, c["under"], np.maximum(0.85 * under, 0.45 * inner))
		col = mix(col, c["dark"], 0.5 * limb * smoothstep(1.2, 0.35, z))
		col = mix(col, c["dark"], 0.55 * (region == "tail") * smoothstep(2.4, 1.9, z))
		# Head: the cap darkens toward the brow, the cheek fur is pale.
		cheek = smoothstep(2.98, 2.82, z + 0.05 * fur) * smoothstep(1.0, 1.2, y) * head
		col = mix(col, c["ruff"], 0.85 * cheek)
		col = mix(col, c["dark"], (0.45 if variant != "Snow" else 0.25) * head * smoothstep(3.05, 3.25, z) * smoothstep(1.0, 1.5, y))
		col = mix(col, c["dark"], 0.3 * smoothstep(0.1, 0.8, -fur))
		col = mix(col, c["light"], 0.35 * smoothstep(0.1, 0.8, fur))
		# The bare face.
		skin = np.tile(c["skin"], (len(P), 1))
		for sx in (-1, 1):
			skin = mix(skin, c["blush"], 0.55 * se((sx * 0.18, 1.55, 2.9), (0.1, 0.2, 0.1), 0.7))
			skin = mix(skin, c["skin"] * 0.72, 0.5 * se((sx * 0.118, 1.58, 2.985), (0.105, 0.2, 0.085), 0.6))
		skin = mix(skin, c["blush"] * 0.95, 0.4 * se((0, 1.8, 2.95), (0.05, 0.3, 0.12), 0.6))
		skin = mix(skin, c["skin"] * 0.86, 0.5 * smoothstep(0.45, 0.6, K.noise(P, 9, 14) * 0.5 + 0.5))
		skin = mix(skin, c["dark"], 0.22 * smoothstep(2.72, 2.6, z))  # thin beard on the chin
		face = self.bare(P) * (region != "ear") * smoothstep(-0.15, 0.25, 0.4 * fur + 2.2 * (self.bare(P) - 0.5) + 0.2)
		col = mix(col, skin, face)
		col = K.shade(self, col, None, 0.4)
		ink = c["skin"] * (0.3 if variant != "Black" else 0.25)
		for sx in (-1, 1):  # nostrils, slanted
			q = P - np.array([sx * 0.034, 1.93, 2.822])
			q = np.stack([q[:, 0] * 0.8 + sx * q[:, 2] * 0.6, q[:, 1], q[:, 2] * 0.8 - sx * q[:, 0] * 0.6], 1)
			col = mix(col, ink, 0.95 * soft_ell(q, (0, 0, 0), (0.026, 0.05, 0.012), 0.4))
		# Mouth: a dark lip line, flesh inside.
		dz = z - mouth_z(x, y)
		inside = (np.abs(slit(P)) < 0.02) & (np.abs(dz) < 0.05) & (np.abs(nz) > 0.6) & (np.sign(nz) == -np.sign(dz)) & (y > SLIT_Y) & (kit.full_sdf([p for p in parts if p.op != "sub"], P) < -0.025)
		col = np.where(inside[:, None], mix(rgb(180, 92, 92), rgb(96, 36, 42), smoothstep(1.85, 1.65, y)), col)
		line = smoothstep(0.034, 0.02, np.abs(dz)) * smoothstep(SLIT_Y - 0.06, SLIT_Y, y) * ~inside * (y > 1.5)
		col = mix(col, ink, 0.8 * line)
		# Ears: bare inside
		inn = (region == "ear") * smoothstep(0.1, 0.5, N[:, 1]) * smoothstep(1.1, 0.8, np.hypot((ax - 0.46) / 0.075, (z - 3.035) / 0.1))
		col = mix(col, c["skin"] * 0.85, inn)
		# Hands and feet: bare dark skin, creased knuckles, paler nails.
		hand = smoothstep(0.27, 0.19, z + 0.04 * fur) * limb
		col = mix(col, c["hand"], hand)
		nail = np.zeros(len(P))
		for name, b in self.tips.items():
			nail = np.maximum(nail, soft_ell(P, (b[0], b[1] + 0.015, b[2] + 0.03), (0.024, 0.03, 0.024), 0.3))
		col = mix(col, np.minimum(c["hand"] * 1.4 + 0.05, 1), 0.7 * nail * (nz > 0.1))
		return np.clip(col, 0, 1)

	@property
	def tips(self):
		"""Finger tips by part name (as laid out in build_parts)."""
		out = {}
		for s, sx in SIDES.items():
			for fb, L_, k in (("F", self.FL_, 1.0), ("B", self.BL_, 1.25)):
				ax, ay = sx * L_["an"][0], L_["an"][1]
				py = ay + 0.17 * k + 0.03
				for j, (dx, ln) in enumerate(FINGERS):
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
		R, tr = b.get("Jaw", (Rx(0), None))
		b["Jaw"] = (R @ Rx(SHUT), tr)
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
