"""Farmerville Procoptodon goliah generator, the giant short-faced kangaroo (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/procoptodon.py --preview     # options in zone6_common.py and gem_common.py
    /tmp/bvenv/bin/python assets/blender/procoptodon.py --blink       # then: the Blink clip (not with blink.py, see make_blink)

An adult, about 7 studs to the ear tips, drawn over a museum reconstruction (side view), all in its proportions. Not a big red
kangaroo: a short, very deep, blunt head on a thick neck, a humped shoulder and a back that slopes to a heavy rump; long, strong
arms that hang down, with the hands curled back under the wrists and two long clawed middle fingers on each; a massive furry thigh
over a slim, upright shin with a heel tendon; very long, narrow feet that lie flat from the heel to the claw of the one big toe;
a tail that hangs from the rump to the ground and lies along it. As shares of the height to the crown (6.7 studs): hip joint 0.49,
shoulder 0.7, head 0.19 long and 0.17 deep, arm with its claws 0.5, shin 0.28, foot 0.37.

Bones: the shared four-legged names. LegF* are the arms (LegF*_Hoof the palm, LegF*_Fingers the two long fingers), LegB* the legs
with an extra LegB*_Hock for the long foot (LegB*_Hoof is the big toe), Tail1 to Tail5. The jaw is cut free by a real slit and
modelled open, then folded shut (as in jungle_cats.py); the incisors sit inside. The coat is short lying blades (fur_tufts.py).

It walks on two legs, one foot after the other; it doesn't hop. The heel lands first, the sole lies flat, and the foot rolls off over
the big toe. Clips (24 fps): Idle 72, Walk 32, Run 18, Graze 96
(squats, leans on one hand and eats from the other), Startle 38 (rears up with its arms thrown high, one hop back), Flee 14,
Struggle 28 (leans back and strikes), Exhausted 72, Squint 48. Ground speeds in studs per second: Walk 2.7, Run 9.3, Flee 16.2.
"""

from __future__ import annotations

import math
import os
import sys

import bpy  # noqa: F401  (first: it brings mathutils)
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fur_locks  # noqa: E402
import skin_detail as S  # noqa: E402
import zone6_common as Z  # noqa: E402
from fur_tufts import grow  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from jungle_cats import loop  # noqa: E402
from zone6_common import (Part, Rx, Ry, Rz, _len, const_w, mix, pulse, rgb, rot_x, rot_y, rot_z, sd_ellipsoid, sd_polyline,  # noqa: E402
	sd_roundbox, sd_roundcone, seg_t, smin, smoothstep, spline, unit)

# The skeleton: joints of the right side (x, y, z), and the middle of the tail.
AXIS, LEAN = np.array((-0.7, 2.5)), 50  # the trunk's own axis: a point (y, z) low in the pelvis, and its slope
HEAD0 = np.array((0, 1.72, 6.08))  # the joint of head and neck; the head is drawn from here
ARM = dict(top=(0.7, 1.55, 4.7), joint=(1.0, 1.28, 3.7), foot=(0.88, 2.02, 2.52), knuckle=(0.85, 1.88, 2.18), tip=(0.8, 1.2, 2.16))
LEG = dict(top=(0.6, -1.0, 3.3), knee=(0.88, 0.2, 2.25), hock=(0.79, -0.08, 0.36), ball=(0.75, 1.25, 0.17), ground=(0.74, 1.5))
TAIL = [(0, -1.4, 2.65), (0, -1.68, 2.05), (0, -1.76, 1.4), (0, -1.82, 0.86), (0, -2.1, 0.4), (0, -2.75, 0.18), (0, -3.5, 0.08)]
TAIL_R = [0.62, 0.48, 0.38, 0.33, 0.28, 0.18, 0.07]
TAIL_BONES = 5
TOE, HEEL = 0.6, -1.85  # from the middle of the big toe to its claw's tip and to the heel: the foot rolls over these
BEND = 36  # degrees the heel is raised before the toe follows it off the ground
# The trunk along its axis: how far up, how far its back and its front stand off the axis, half width.
TRUNK = np.array([
	(-1.35, -0.5, 0.1, 0.3), (-0.95, -0.95, 0.65, 0.8), (-0.3, -1.4, 1.12, 1.03), (0.4, -1.57, 1.26, 1.1), (1.0, -1.57, 1.16, 1.06),
	(1.8, -1.32, 1.03, 0.98), (2.6, -0.98, 1.0, 0.9), (3.2, -0.82, 0.94, 0.78), (3.55, -0.62, 0.74, 0.6), (4.0, -0.1, 0.35, 0.3)])
# The head, from HEAD0.
HINGE = np.array((0, 0.98, -0.294))  # the corners of the mouth: the jaw turns here
GAPE = 24  # degrees the mouth is modelled open
EAR = np.array((0.33, 0.06, 0.74))  # middle of the right ear
# Incisors: upper or lower, root, tip, half width, thickness.
TEETH = [(True, (0.034, 1.15, -0.18), (0.03, 1.155, -0.29), 0.028), (True, (0.085, 1.12, -0.18), (0.08, 1.125, -0.285), 0.022),
	(False, (0.032, 1.08, -0.34), (0.028, 1.115, -0.17), 0.028)]


def lips_z(q):
	"""Height of the closed lips on the head: nearly straight, and turned down a little at the corners."""
	return -0.24 - 0.01 * smoothstep(0.01, 0.15, np.abs(q[:, 0])) - 0.2 * np.clip(1.2 - q[:, 1], 0, 0.3)


def mirror(P):
	return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)


def curve(pts, n):
	x = np.linspace(0, len(pts) - 1, n)
	return np.array([[spline(v, [(i, p[a]) for i, p in enumerate(pts)]) for a in range(len(pts[0]))] for v in x])


def ell(c, r, rot=None):
	f = lambda P: sd_ellipsoid(P, c, r, rot)
	f.box = np.array(c) - max(r), np.array(c) + max(r)
	return f


def cone(a, b, r1, r2):
	f = lambda P: sd_roundcone(P, a, b, r1, r2)
	f.box = np.minimum(a, b) - max(r1, r2), np.maximum(a, b) + max(r1, r2)
	return f


def box(c, half, rad):
	f = lambda P: sd_roundbox(P, c, half, rad)
	f.box = np.array(c) - half, np.array(c) + half
	return f


def near(f):
	"""The same distance, but only worked out near the part; further off it is the distance to its box."""
	if not hasattr(f, "box"):
		return f
	lo, hi = f.box

	def g(P):
		out = _len(np.maximum(np.maximum(lo - P, P - hi), 0))
		m = out < 0.45
		out[m] = f(P[m])
		return out
	return g


class Procoptodon(GemAnimal):
	SPECIES = "Procoptodon"
	VARIANTS = ["Tawny", "Grey", "Rust", "Cream"]
	CLIPS = {"Idle": 72, "Walk": 32, "Run": 18, "Graze": 96, "Startle": 38, "Flee": 14, "Struggle": 28, "Exhausted": 72}
	# duty, exc: as in zone6_common.py. ahead: share of the sweep in front of the foot's rest spot; lift, top: height of the
	# swing and when it is reached; off, land: how fast the foot moves back as it leaves and lands (1 = like the ground).
	GAITS = {
		"Walk": dict(duty=0.62, exc=2.2, ahead=0.45, lift=0.2, top=0.4, off=0.9, land=0.7, phase={"BL": 0.0, "BR": 0.5}),
		"Run": dict(duty=0.43, exc=3.0, ahead=0.42, lift=0.26, top=0.42, off=0.5, land=0.4, phase={"BL": 0.0, "BR": 0.5}),
		"Flee": dict(duty=0.36, exc=3.4, ahead=0.42, lift=0.32, top=0.42, off=0.4, land=0.3, phase={"BL": 0.0, "BR": 0.5}),
	}
	VOXEL = 0.028
	TRIS = 5200
	TUFTS = 1400
	MAX_TRIS = 9000  # with the fur
	TEX_RES = 1024
	MAX_KB = 3072
	LO, HI = (-1.8, -3.8, -0.06), (1.8, 3.3, 7.4)
	SIZE = ((2.4, 3.4), (5.8, 7.0), (6.7, 7.4))
	SOLE = 0.55
	EYE_SEGS, LID_SEGS, EYE_UV = 16, 12, (3.4, 2.0)
	IRIS = 35
	EYE = dict(r=0.122, sink=0.8, origin=tuple(HEAD0 + (0.1, 0.7, 0.23)), aim=(0.9, 0.42, 0.04), gaze=(0.84, 0.54, 0.0))
	LID = dict(open=33, low=-36, close=43, low_close=14, angry=14)
	LID_KIT = dict(cover=0.43, rise=0.23, angry=14, thick=(1.075, 1.035), strip=0.5, lash=5, crease=0)
	SQUINT_COVER = (0.28, 0.7)
	NECK = dict(at=(0, 1.45, 5.5), axis=(0, 0.5, 0.86), reach=1.5)
	SNOUT_Y, SNOUT_MAX = None, 1.0
	HEAD_LOOK = (0, -0.3, -0.1, 2.5)
	ACTION = (("Startle", (5, 11, 16, 20, 28), "side"), ("Flee", (0, 3, 6, 9, 12), "side"), ("Struggle", (3, 8, 14, 19, 24), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))

	# -- skeleton --
	def tail(self):
		n = 28
		pts = curve(TAIL, n)
		L = np.concatenate([[0], np.cumsum(_len(np.diff(pts, axis=0)))])
		return pts, curve([(r,) for r in TAIL_R], n)[:, 0], L / L[-1]

	def bones(self):
		pts, _, S_ = self.tail()
		at = lambda v: tuple(float(np.interp(v, S_, pts[:, i])) for i in range(3))
		h = lambda *p: tuple(float(v) for v in HEAD0 + p)
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.95, 3.15), (0, -0.55, 3.65), "Root"),
			"Spine": ((0, -0.55, 3.65), (0, 0.35, 4.35), "Hips"),
			"Chest": ((0, 0.35, 4.35), (0, 1.2, 5.05), "Spine"),
			"Neck": ((0, 1.2, 5.05), tuple(HEAD0), "Chest"),
			"Head": (tuple(HEAD0), h(0, 1.0, 0), "Neck"),
			"Jaw": (h(*HINGE), h(0, 1.2, -0.42), "Head"),
		}
		for s, sx in SIDES.items():
			m = lambda p: (sx * p[0], *p[1:])
			B["Ear" + s] = (h(sx * 0.24, 0.1, 0.46), h(sx * 0.42, 0.04, 1.04), "Head")
			k = m(ARM["knuckle"])
			n = f"LegF{s}_"
			B[n + "Upper"] = (m(ARM["top"]), m(ARM["joint"]), "Chest")
			B[n + "Lower"] = (m(ARM["joint"]), m(ARM["foot"]), n + "Upper")
			B[n + "Hoof"] = (m(ARM["foot"]), k, n + "Lower")
			B[n + "Fingers"] = (k, m(ARM["tip"]), n + "Hoof")
			n = f"LegB{s}_"
			B[n + "Upper"] = (m(LEG["top"]), m(LEG["knee"]), "Hips")
			B[n + "Lower"] = (m(LEG["knee"]), m(LEG["hock"]), n + "Upper")
			B[n + "Hock"] = (m(LEG["hock"]), m(LEG["ball"]), n + "Lower")
			B[n + "Hoof"] = (m(LEG["ball"]), (*m(LEG["ground"]), 0.0), n + "Hock")
		for i in range(TAIL_BONES):
			B[f"Tail{i + 1}"] = (at(i / TAIL_BONES), at((i + 1) / TAIL_BONES), "Hips" if i == 0 else f"Tail{i}")
		return B

	@staticmethod
	def hand(sx):
		"""A point on the right or left hand: along it from the wrist round the bend of the knuckles (studs), out to the thumb's far
		side, to its back."""
		a, k, b = (np.array(ARM[n]) for n in ("foot", "knuckle", "tip"))
		L = float(np.linalg.norm(k - a))

		def at(l, x=0.0, up=0.0):
			d = unit(unit(k - a) * (1 - smoothstep(L - 0.12, L + 0.12, l)) + unit(b - k) * smoothstep(L - 0.12, L + 0.12, l))
			side = unit(np.array([1.0, 0, 0]) - d[0] * d)
			back = np.cross(side, d)
			back = back if back[1] > 0 else -back
			p = (a + unit(k - a) * l if l < L else k + unit(b - k) * (l - L)) + side * x + back * up
			return tuple(float(v) for v in p * (sx, 1, 1))
		return at

	# -- anatomy --
	@staticmethod
	def along(P):
		"""How far up the trunk's axis, and how far in front of it."""
		a = math.radians(LEAN)
		y, z = P[:, 1] - AXIS[0], P[:, 2] - AXIS[1]
		return y * math.cos(a) + z * math.sin(a), y * math.sin(a) - z * math.cos(a)

	def trunk_sdf(self, P):
		"""Cross-sections blended along the trunk."""
		s0, f = self.along(P)
		s = np.clip(s0, TRUNK[0, 0], TRUNK[-1, 0])
		i = np.clip(np.searchsorted(TRUNK[:, 0], s) - 1, 0, len(TRUNK) - 2)
		m = np.gradient(TRUNK[:, 1:], TRUNK[:, 0], axis=0)
		dx = (TRUNK[i + 1, 0] - TRUNK[i, 0])[:, None]
		u = (s[:, None] - TRUNK[i, 0][:, None]) / dx
		back, front, w = ((2 * u**3 - 3 * u**2 + 1) * TRUNK[i, 1:] + (u**3 - 2 * u**2 + u) * m[i] * dx + (3 * u**2 - 2 * u**3) * TRUNK[i + 1, 1:] + (u**3 - u**2) * m[i + 1] * dx).T
		r, d = (front - back) / 2, f - (front + back) / 2
		q = ((np.abs(P[:, 0]) / w) ** 2.2 + (np.abs(d) / r) ** 2.2) ** (1 / 2.2)
		out = (q - 1) * np.minimum(w, r)
		return np.where(s0 == s, out, np.hypot(np.maximum(out, 0), s0 - s))

	def parts(self):
		out = []

		def add(name, sdf, k, bones, region):
			out.append(Part(name, near(sdf), k, bones, region, tau=0.03))

		def on_head(name, sdf, k, region="head", bones=const_w(Head=1)):
			f = lambda P: sdf(P - HEAD0)
			if hasattr(sdf, "box"):
				f.box = sdf.box[0] + HEAD0, sdf.box[1] + HEAD0
			add(name, f, k, bones, region)

		def trunk_w(P):
			t, _ = self.along(P)
			wh, wc = smoothstep(1.6, 0.4, t), smoothstep(1.5, 2.7, t)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add("trunk", self.trunk_sdf, 0, trunk_w, "torso")

		def neck_w(P):
			t = seg_t(P, (0, 1.2, 5.05), tuple(HEAD0))
			wc, wh = smoothstep(0.55, -0.1, t), smoothstep(0.6, 1.15, t)
			return {"Chest": wc, "Neck": 1 - wc - wh, "Head": wh}
		add("neck", cone((0, 1.52, 5.05), (0, 1.8, 6.1), 0.68, 0.45), 0.13, neck_w, "neck")
		pts, rad, S_ = self.tail()

		def tail_w(P):
			_, seg, t = sd_polyline(P, pts, rad, margin=9)
			s = (S_[seg] + (S_[np.minimum(seg + 1, len(S_) - 1)] - S_[seg]) * t) * TAIL_BONES
			c = [np.ones(len(P))] + [smoothstep(i - 0.45, i + 0.45, s) for i in range(1, TAIL_BONES)] + [np.zeros(len(P))]
			w = {f"Tail{i + 1}": c[i] - c[i + 1] for i in range(TAIL_BONES)}
			w["Hips"] = 0.85 * np.clip(1 - s / 0.8, 0, 1)
			w["Tail1"] = w["Tail1"] - np.minimum(w["Hips"], w["Tail1"])
			return w
		add("tail", lambda P: sd_polyline(P, pts, rad)[0], 0.3, tail_w, "tail")
		for s, sx in SIDES.items():
			m = lambda *p: (sx * p[0], *p[1:])
			self.arm_parts(add, m, s, sx)
			self.leg_parts(add, m, s, sx)
		# The head: big, short and very deep. The rounded forehead slopes to a blunt, square muzzle with the bare nose on its top
		# corner, a long upper lip under it, a strong chin, and full cheeks over a deep jaw.
		on_head("skull", ell((0, 0.2, 0.2), (0.39, 0.5, 0.42)), 0.2)
		on_head("forehead", ell((0, 0.6, 0.25), (0.33, 0.38, 0.29)), 0.16)
		on_head("bridge", cone((0, 0.7, 0.24), (0, 1.08, 0.12), 0.27, 0.175), 0.14)
		on_head("snout", cone((0, 0.55, -0.06), (0, 0.98, -0.06), 0.42, 0.27), 0.14)
		on_head("muzzle", box((0, 0.97, -0.07), (0.255, 0.275, 0.29), 0.2), 0.12)
		on_head("jaw", box((0, 0.72, -0.36), (0.24, 0.42, 0.2), 0.19), 0.2)
		for s, sx in SIDES.items():
			on_head("masseter" + s, ell((sx * 0.27, 0.36, -0.18), (0.2, 0.4, 0.42), rot_x(-10)), 0.18)
			on_head("cheekbone" + s, cone((sx * 0.27, 0.8, 0.02), (sx * 0.37, 0.4, 0.06), 0.1, 0.13), 0.15)
			on_head("brow" + s, cone((sx * 0.22, 0.88, 0.37), (sx * 0.33, 0.55, 0.38), 0.05, 0.08), 0.12)
			on_head("pad" + s, ell((sx * 0.12, 1.12, -0.11), (0.14, 0.15, 0.17)), 0.08, "muzzle")
		on_head("nose", ell((0, 1.17, 0.14), (0.175, 0.105, 0.13), rot_x(25)), 0.06, "nose")
		on_head("chin", ell((0, 1.05, -0.4), (0.18, 0.14, 0.13)), 0.1, "muzzle")
		for s, sx in SIDES.items():
			on_head("ear" + s, self.ear_sdf(sx), 0.08, "ear",
				(lambda n: lambda P: (lambda w: {n: w, "Head": 1 - w})(smoothstep(0.42, 0.62, P[:, 2] - HEAD0[2])))("Ear" + s))
		return out

	@staticmethod
	def ear_turn(sx):
		"""Upright, leaning out, open to the front and a little to the side."""
		return rot_z(-sx * 38) @ rot_y(sx * 16) @ rot_x(6)

	def ear_sdf(self, sx):
		"""A short cup with a round tip."""
		c, T = EAR * (sx, 1, 1), self.ear_turn(sx)

		def f(P):
			q = (P - c) @ T
			d = sd_ellipsoid(q, (0, 0, 0.0), (0.175, 0.1, 0.31))
			d = smin(d, sd_roundcone(q, np.array((0, -0.01, -0.4)), np.array((0, 0, -0.14)), 0.12, 0.12), 0.06)
			return np.maximum(d, -sd_ellipsoid(q, (0, 0.1, 0.02), (0.13, 0.105, 0.27)))
		f.box = c - 0.56, c + 0.56
		return f

	def arm_parts(self, add, m, s, sx):
		"""Long, strong arms, and hands with two very long clawed middle fingers between short side ones."""
		n = f"LegF{s}_"
		a, b, c = m(*ARM["top"]), m(*ARM["joint"]), m(*ARM["foot"])
		a0, b0, c0 = (np.array(v) for v in (a, b, c))
		mid = lambda p, q, t, d=(0, 0, 0): tuple(p + (q - p) * t + np.array(m(*d)))

		def upper_w(P):
			t = seg_t(P, a, b)
			wp = 0.75 * smoothstep(0.42, -0.02, t)
			wl = 0.5 * smoothstep(0.78, 1.0, t)
			return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}

		def low_w(P):
			t = seg_t(P, b, c)
			wu, wh = 0.5 * smoothstep(0.2, 0.0, t), 0.5 * smoothstep(0.84, 1.0, t)
			return {n + "Upper": wu, n + "Lower": 1 - wu - wh, n + "Hoof": wh}
		add("shoulder" + s, ell(m(0.64, 1.45, 4.62), (0.44, 0.62, 0.78), rot_x(-10)), 0.3, upper_w, "arm")
		add("upperF" + s, cone(a, b, 0.45, 0.33), 0.12, upper_w, "arm")
		add("elbow" + s, ell(mid(b0, c0, 0.0, (0, -0.13, 0.0)), (0.2, 0.2, 0.26)), 0.12, low_w, "arm")
		add("forearm" + s, cone(mid(b0, c0, 0.08), mid(b0, c0, 0.45), 0.33, 0.28), 0.12, low_w, "arm")
		add("lowerF" + s, cone(b, c, 0.29, 0.2), 0.1, low_w, "arm")
		at = self.hand(sx)
		k0 = np.array(m(*ARM["knuckle"]))
		d1, d2 = unit(k0 - c0), unit(np.array(m(*ARM["tip"])) - k0)

		def hand_w(P):
			wl, wf = 0.5 * smoothstep(0.1, -0.12, (P - c0) @ d1), smoothstep(-0.05, 0.12, (P - k0) @ unit(d1 + d2))
			wl = wl * (1 - wf)
			return {n + "Lower": wl, n + "Hoof": 1 - wl - wf, n + "Fingers": wf}
		add("palm" + s, cone(at(0.0), at(0.33), 0.195, 0.17), 0.08, hand_w, "hand")
		for x in (-0.08, 0.08):
			add(f"finger{s}{x}", cone(at(0.35, x), at(0.66, x * 1.1, 0.02), 0.1, 0.078), 0.04, hand_w, "hand")
			add(f"claw{s}{x}", cone(at(0.65, x * 1.1, 0.025), at(0.82, x * 1.1, 0.0), 0.062, 0.046), 0.012, hand_w, "claw")
			add(f"clawtip{s}{x}", cone(at(0.82, x * 1.1, 0.0), at(1.0, x * 1.1, -0.11), 0.046, 0.015), 0.012, hand_w, "claw")
		for x in (-0.16, 0.16):
			add(f"side{s}{x}", cone(at(0.24, x * 0.75), at(0.46, x * 1.1, -0.02), 0.06, 0.045), 0.03, hand_w, "hand")
			add(f"sideclaw{s}{x}", cone(at(0.47, x * 1.1, -0.02), at(0.6, x * 1.15, -0.07), 0.034, 0.013), 0.01, hand_w, "claw")

	def leg_parts(self, add, m, s, sx):
		"""A broad, heavy thigh, a long shin with its calf and tendon, and a long narrow foot with one big hoofed toe."""
		n = f"LegB{s}_"
		hip, knee, hock, ball = (np.array(m(*LEG[k])) for k in ("top", "knee", "hock", "ball"))
		g = m(*LEG["ground"])
		mid = lambda p, q, t, d=(0, 0, 0): tuple(p + (q - p) * t + np.array(m(*d)))

		def thigh_w(P):
			w = 0.08 + 0.92 * smoothstep(-1.45, -0.35, 0.75 * (P[:, 1] - hip[1]) - 0.65 * (P[:, 2] - hip[2]) + 1.2 * (np.abs(P[:, 0]) - 0.95))
			t = seg_t(P, hip, knee)
			wl = 0.5 * smoothstep(0.8, 1.0, t)
			return {"Hips": (1 - w) * (1 - wl), n + "Upper": w * (1 - wl), n + "Lower": wl}

		def shin_w(P):
			t = seg_t(P, knee, hock)
			wu, wh = 0.5 * smoothstep(0.24, 0.0, t), 0.5 * smoothstep(0.86, 1.0, t)
			return {n + "Upper": wu, n + "Lower": 1 - wu - wh, n + "Hock": wh}

		def foot_w(P):
			t = seg_t(P, hock, ball)
			wu, wh = 0.5 * smoothstep(0.13, 0.0, t) * smoothstep(0.1, 0.45, P[:, 2]), 0.5 * smoothstep(0.9, 1.0, t)
			return {n + "Lower": wu, n + "Hock": 1 - wu - wh, n + "Hoof": wh}

		def toe_w(P):
			w = smoothstep(ball[1] - 0.12, ball[1] + 0.14, P[:, 1])
			return {n + "Hock": 1 - w, n + "Hoof": w}
		add("thigh" + s, ell(m(0.74, -0.42, 2.78), (0.6, 1.02, 1.1), rot_x(12)), 0.1, thigh_w, "leg")
		add("ham" + s, cone(m(0.7, -0.75, 2.4), m(0.78, -0.12, 1.85), 0.56, 0.4), 0.2, thigh_w, "leg")
		add("knee" + s, ell(mid(knee, knee, 0, (-0.04, 0.0, -0.05)), (0.36, 0.42, 0.5)), 0.16, shin_w, "leg")
		add("calf" + s, cone(mid(knee, hock, 0.2, (-0.02, -0.12, 0)), mid(knee, hock, 0.56, (0, -0.08, 0)), 0.36, 0.2), 0.14, shin_w, "leg")
		add("shin" + s, cone(mid(knee, hock, 0.2), mid(hock, hock, 0, (0, 0.02, 0.05)), 0.3, 0.185), 0.1, shin_w, "leg")
		add("tendon" + s, cone(mid(knee, hock, 0.5, (0, -0.21, 0)), mid(hock, hock, 0, (0, -0.21, 0)), 0.1, 0.085), 0.07, shin_w, "leg")
		add("heel" + s, ell(mid(hock, hock, 0, (0, -0.17, -0.18)), (0.145, 0.17, 0.19)), 0.08, foot_w, "foot")
		add("instep" + s, cone(mid(hock, hock, 0, (0, 0.0, -0.1)), mid(hock, ball, 0.45, (0, 0, -0.05)), 0.215, 0.17), 0.1, foot_w, "foot")
		add("foot" + s, cone(mid(hock, ball, 0.4, (0, 0, -0.05)), tuple(ball), 0.17, 0.165), 0.08, foot_w, "foot")
		add("toe" + s, ell((g[0], ball[1] + 0.2, 0.19), (0.205, 0.36, 0.2)), 0.07, toe_w, "foot")
		add("splint" + s, cone((ball[0] + sx * 0.13, ball[1] - 0.3, 0.15), (ball[0] + sx * 0.18, ball[1] + 0.12, 0.09), 0.06, 0.06), 0.04, foot_w, "foot")  # what is left of the side toes
		only = const_w(**{n + "Hoof": 1})
		add("hoof" + s, cone((g[0], g[1] + 0.22, 0.17), (g[0], g[1] + 0.4, 0.12), 0.115, 0.08), 0.015, only, "hoof")
		add("hooftip" + s, cone((g[0], g[1] + 0.4, 0.12), (g[0], g[1] + 0.59, 0.045), 0.08, 0.03), 0.02, only, "hoof")

	# -- the mouth. Everything is drawn with the lips closed; sdf() drops the lower jaw by GAPE, so that the mesh gets real lips
	# and an inside, and skin() folds it shut again (as in jungle_cats.py) --
	def form(self, P):
		return Z.Animal.sdf(self, P)

	@staticmethod
	def swing(P, deg):
		h = HEAD0 + HINGE
		return (P - h) @ rot_x(deg).T + h

	def halves(self, P):
		"""Distances to the head above the lips and to the lowered jaw."""
		q = P - HEAD0
		up = np.maximum(self.form(P), lips_z(q) - q[:, 2])
		C = self.swing(P, GAPE)
		c = C - HEAD0
		own = None  # the head alone: the throat doesn't swing with the jaw
		for p in self.PARTS:
			if p.region in ("head", "muzzle", "nose"):
				d = p.sdf(C)
				own = d if own is None else smin(own, d, p.k)
		t = smoothstep(HINGE[1] + 0.02, HINGE[1] + 0.14, c[:, 1])
		low = np.maximum(self.form(C) * (1 - t) + own * t, c[:, 2] - lips_z(c))
		up = np.maximum(up, -sd_ellipsoid(q, (0, 1.08, -0.235), (0.115, 0.1, 0.05)))  # a hollow palate
		return up, low

	@staticmethod
	def near_mouth(P, back):
		h = HEAD0 + HINGE
		return (P[:, 1] > h[1] - back) & (_len(P - h) < 1.2) & (P[:, 2] > 5.0)

	def sdf(self, P):
		out = self.form(P)
		m = self.near_mouth(P, 0)
		if m.any():
			up, low = self.halves(P[m])
			out[m] = np.minimum(np.minimum(up, low), np.maximum(out[m], P[m][:, 1] - HEAD0[1] - HINGE[1]))
		return np.maximum(out, -P[:, 2])

	def jaw_w(self, P):
		"""How much of each point of the open model belongs to the lower jaw."""
		y = HEAD0[1] + HINGE[1]
		m, w = self.near_mouth(P, 0.12), np.zeros(len(P))
		if m.any():
			up, low = self.halves(P[m])
			w[m] = smoothstep(-0.012, 0.012, up - low) * smoothstep(y - 0.12, y + 0.05, P[m][:, 1])
		return w

	def closed(self, P):
		w = self.jaw_w(P)
		return P + w[:, None] * (self.swing(P, GAPE) - P)

	def build_mesh(self):
		"""The usual mesh, plus the incisors: too fine for the field, so they are small wedges set into the gums."""
		ob = super().build_mesh()
		V, F = [tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]
		n0 = len(V)
		self.tooth = []
		for up, a, b, w in TEETH:
			for sx in (-1, 1):
				a1, b1 = (np.array(v) * (sx, 1, 1) for v in (a, b))
				ring = lambda c, wx, wy: [c + (dx * wx, dy * wy, 0) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
				pts = np.array(ring(a1, w * 0.85, 0.032) + ring(b1, w, 0.012)) + HEAD0
				if not up:
					pts = self.swing(pts, -GAPE)
				n = len(V)
				V += [tuple(p) for p in pts]
				c = pts.mean(0)
				for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 1, 2, 3)):
					q = pts[list(f)]
					out = np.cross(q[2] - q[0], q[3] - q[1]) @ (q.mean(0) - c) > 0
					F.append(tuple(n + i for i in (f if out else f[::-1])))
				self.tooth += [1 if up else -1] * 8
		self.tooth = np.concatenate([np.zeros(n0, int), self.tooth])
		self.kind = np.concatenate([self.kind, np.full(len(V) - n0, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(len(V) - n0, "")])
		me = ob.data
		me.clear_geometry()
		me.from_pydata(V, [], F)
		me.shade_smooth()
		return ob

	def rasterize(self, ob, res):
		"""Also remembers which texels are teeth."""
		out = super().rasterize(ob, res)
		keep, self.kind = self.kind, (self.tooth != 0).astype(int)
		self.tooth_texels = super().rasterize(ob, res)[3] == 1
		self.kind = keep
		return out

	def regions(self, P):
		return super().regions(self.closed(P))

	def skin(self, ob, arm):
		me = ob.data
		at = np.array([v.co[:] for v in me.vertices])
		P = self.root_at  # a tuft moves with the skin it is rooted in
		w = np.where(self.kind == Z.BODY, self.jaw_w(P), 0)
		w[:len(self.tooth)] = np.where(self.tooth != 0, self.tooth < 0, w[:len(self.tooth)])
		fold = lambda P: P + w[:, None] * (self.swing(P, GAPE + 5) - P)
		me.vertices.foreach_set("co", fold(P).astype(np.float32).ravel())
		super().skin(ob, arm)
		me.vertices.foreach_set("co", fold(at).astype(np.float32).ravel())
		me.update()
		head, jaw = ob.vertex_groups["Head"], ob.vertex_groups["Jaw"]
		for i in np.nonzero(w > 0.02)[0]:  # the parts give the jaw to the head: share it out
			v = me.vertices[int(i)]
			g = next((g.weight for g in v.groups if g.group == head.index), 0)
			if g > 0:
				jaw.add([int(i)], g * float(w[i]), "REPLACE")
				head.add([int(i)], g * float(1 - w[i]), "REPLACE")

	def unwrap(self, ob):
		"""Part by part: arms hang in front of the body and the left leg beside the right, so unwrapped in one go they would share
		texels. Then every part gets the same share of the texture for its size."""
		me = ob.data
		C = np.array([p.center[:] for p in me.polygons])
		N = np.array([p.normal[:] for p in me.polygons])
		kind, tooth = (a[[p.vertices[0] for p in me.polygons]] for a in (self.kind, self.tooth))
		R = self.regions(C)
		H = self.closed(C) - HEAD0
		body = (kind == Z.BODY) & (tooth == 0)
		part = np.where(np.isin(R, ["arm", "hand", "claw"]), 1, np.where(np.isin(R, ["leg", "foot", "hoof"]), 3, 0))
		part = np.where(part > 0, part + (C[:, 0] > 0), np.where(R == "tail", 5, np.where(R == "ear", 6, 0)))
		mouth = np.isin(R, ["head", "muzzle"]) & (H[:, 1] > HINGE[1] - 0.05) & (np.abs(H[:, 2] - lips_z(H)) < 0.06) & (np.abs(N[:, 2]) > 0.5)
		part = np.where(mouth, 7 + (self.jaw_w(C) > 0.5), part)
		part = np.where(body, part, 9 + (tooth != 0) + 2 * (C[:, 0] > 0) + 4 * (kind == Z.LID_UP) + 8 * (kind == Z.LID_LOW))
		bpy.context.view_layer.objects.active = ob
		ob.select_set(True)
		groups = sorted(set(part.tolist()))
		for g in groups:
			me.polygons.foreach_set("select", part == g)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01, area_weight=0.0, scale_to_bounds=False)
			bpy.ops.object.mode_set(mode="OBJECT")
		uv = me.uv_layers.active.data
		area = np.array([p.area for p in me.polygons])

		def flat(p):
			q = [uv[i].uv for i in p.loop_indices]
			return sum(abs((b - q[0]).cross(c - q[0])) for b, c in zip(q[1:], q[2:])) / 2
		F = np.array([flat(p) for p in me.polygons])
		scale = {g: math.sqrt(area[part == g].sum() / max(F[part == g].sum(), 1e-9)) for g in groups}
		for p, g, k, c, t in zip(me.polygons, part, kind, C, tooth):
			s = scale[int(g)] * (self.EYE_UV[0] if k == Z.EYE else self.EYE_UV[1] if k != Z.BODY else 1.5 if t else self.uv_scale(c)) * 0.1
			for i in p.loop_indices:
				uv[i].uv = uv[i].uv * s
		bpy.ops.object.mode_set(mode="EDIT")
		bpy.ops.mesh.select_all(action="SELECT")
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004)
		bpy.ops.object.mode_set(mode="OBJECT")

	def uv_scale(self, c):
		return 2.0 if c[1] > 2.1 and c[2] > 5.3 else 1.4 if c[1] > 1.4 and c[2] > 5.4 else 1.0

	# -- coat --
	COATS = {
		"Tawny": dict(coat=rgb(160, 115, 79), back=rgb(110, 74, 49), pale=rgb(212, 176, 134), dark=rgb(74, 52, 40), nose=rgb(46, 36, 36), claw=rgb(52, 44, 42),
			inner=rgb(176, 128, 104), iris=rgb(74, 48, 34), lid=rgb(102, 72, 50)),
		"Grey": dict(coat=rgb(148, 142, 138), back=rgb(112, 106, 104), pale=rgb(212, 210, 208), dark=rgb(62, 60, 66), nose=rgb(36, 33, 37), claw=rgb(42, 40, 44),
			inner=rgb(188, 160, 156), iris=rgb(82, 54, 38), lid=rgb(101, 97, 97)),
		"Rust": dict(coat=rgb(170, 84, 50), back=rgb(130, 56, 36), pale=rgb(226, 170, 124), dark=rgb(74, 38, 32), nose=rgb(42, 30, 32), claw=rgb(46, 38, 38),
			inner=rgb(212, 150, 128), iris=rgb(82, 54, 38), lid=rgb(115, 56, 36)),
		"Cream": dict(coat=rgb(234, 209, 168), back=rgb(214, 180, 134), pale=rgb(250, 236, 210), dark=rgb(196, 160, 126), nose=rgb(204, 132, 122), claw=rgb(170, 144, 122),
			inner=rgb(240, 192, 178), iris=rgb(82, 54, 38), lid=rgb(182, 151, 122)),
	}

	def flow(self, q, region):
		"""Which way the hair lies (mouth shut): from the nose over the head, down the neck and trunk, along the limbs and the tail."""
		out = np.tile([0.0, -0.45, -0.9], (len(q), 1))
		out[:, 1] -= 0.5 * smoothstep(0.1, 0.6, self.along(q)[1]) * -1.0  # the belly's hair lies straight down
		out[:, 0] = 0.12 * np.sign(q[:, 0])
		Q = mirror(q)

		def follow(names, pts):
			m = np.isin(region, names)
			if m.any():
				p = [np.array(v, float) for v in pts]
				d = np.stack([_len(Q[m] - a - seg_t(Q[m], a, b)[:, None] * (b - a)) for a, b in zip(p, p[1:])], 1)
				w = np.exp(-d / 0.08)
				f = (w[..., None] * np.array([unit(b - a) for a, b in zip(p, p[1:])])).sum(1)
				f[:, 0] *= np.sign(q[m][:, 0])
				out[m] = f
		follow(("arm", "hand", "claw"), [ARM[k] for k in ("top", "joint", "foot", "knuckle", "tip")])
		follow(("foot", "hoof"), [LEG["hock"], LEG["ball"], (*LEG["ground"], 0.1)])
		leg = region == "leg"
		out[leg] = np.stack([0 * q[:, 0], -0.35 * smoothstep(1.2, 1.9, q[:, 2]), np.full(len(q), -1.0)], 1)[leg]
		t = region == "tail"
		if t.any():
			pts, rad, _ = self.tail()
			d = np.diff(pts, axis=0)
			out[t] = unit(d[0]) if len(d) == 1 else d[np.minimum(sd_polyline(q[t], pts, rad)[1], len(d) - 1)]
		face = np.isin(region, ["head", "muzzle", "nose"])
		H = q - HEAD0
		f = H - np.array([0, 1.35, 0.1])
		f[:, 2] -= 0.7 * smoothstep(0.3, 0.0, H[:, 1])
		f = f / np.maximum(_len(f), 1e-6)[:, None]
		w = smoothstep(0.35, -0.15, H[:, 1])[:, None]  # it runs on into the neck
		f = f * (1 - w) + w * np.array([0, -0.45, -0.9])
		out[face] = f[face]
		out[region == "ear"] = (0, -0.1, 1)
		return out / np.maximum(_len(out), 1e-6)[:, None]

	def coat_detail(self, P, N, region):
		"""Hairs and locks (0 dark root to 1 light tip), crease shading, and how far along the hair a colour's edge is pushed, so
		that it ends in hairs. The same for every colour."""
		cache = self.__dict__.setdefault("_detail", {})
		if len(P) not in cache:
			q = self.closed(P)
			T = S.along(self.flow(q, region), N)
			bend = S.noise(q, 2.0, 5)[:, None] - 0.5  # locks don't all lie the same way
			T = S.along(T + 0.6 * bend * np.cross(N, T), N)
			face = np.isin(region, ["head", "muzzle", "nose", "ear", "hand", "foot"])
			face = np.where(np.isin(region, ["head"]), smoothstep(0.0, 0.4, q[:, 1] - HEAD0[1]), face * 1.0)  # no seam at the neck
			hairs = face * S.strands(q, T, 70, 0.1, 1) + (1 - face) * S.strands(q, T, 48, 0.2, 1)
			locks = face * S.strands(q, T, 30, 0.18, 3) + (1 - face) * S.strands(q, T, 16, 0.38, 3)
			rag = (0.09 - 0.05 * face) * (S.strands(q, T, 28, 0.13, 8) - 0.5)
			cache[len(P)] = hairs, locks, self.occlusion(P, N), T * rag[:, None]
		return cache[len(P)]

	on_lid = False

	def paint_all(self, raster, variant):
		"""Then the teeth: warm ivory, a little darker at the gum."""
		mask, kind = raster[2], raster[3][raster[2]]
		self.on_lid = kind[kind != Z.EYE] != Z.BODY
		img = super().paint_all(raster, variant)
		img[self.tooth_texels] = rgb(238, 226, 196)
		return img if mask.all() else Z.dilate(np.where((mask | self.tooth_texels)[..., None], img, 0), mask | self.tooth_texels)

	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		hairs, locks, crease, rag = self.coat_detail(P, N, region)
		opened, jaw = P - HEAD0, self.jaw_w(P)
		P = P + jaw[:, None] * (self.swing(P, GAPE) - P)  # painted with the mouth shut
		R = P + rag  # where the colours are looked up
		nz = N[:, 2]
		is_ = lambda *r: np.isin(region, r)
		H, HR = mirror(P - HEAD0), mirror(R - HEAD0)
		soft = lambda c, r, e=0.3, H=H: smoothstep(1 + e, 1 - e, _len((H - np.array(c)) / np.array(r)))
		head = is_("head", "muzzle", "nose", "ear")
		col = np.tile(C["coat"], (len(P), 1))
		up, front = self.along(R)
		ax = np.abs(R[:, 0])
		body = is_("torso", "neck", "leg", "arm")
		# A darker back from the nape to the tail, a pale belly, chest and throat, paler insides of the limbs.
		col = mix(col, C["back"], 0.85 * smoothstep(-0.45, -1.15, front + 0.3 * ax) * is_("torso", "neck", "leg") * smoothstep(1.2, 2.4, R[:, 2]))
		col = mix(col, C["back"], 0.2 * is_("leg") * smoothstep(1.4, 2.2, R[:, 2]))
		pale = 0.5 * smoothstep(0.35, 0.95, front - 0.3 * ax) * is_("torso", "neck") * smoothstep(0.75, 0.35, ax)
		pale = np.maximum(pale, 0.4 * is_("leg", "arm") * smoothstep(0.1, 0.75, -N[:, 0] * np.sign(P[:, 0])) * smoothstep(0.95, 1.7, R[:, 2]))
		pale = np.maximum(pale, 0.3 * is_("tail") * smoothstep(-0.05, -0.7, nz))
		# The face: plain, a little lighter on the cheeks, the lip and the chin.
		y, z = HR[:, 1], HR[:, 2]
		pale = np.maximum(pale, 0.34 * smoothstep(0.12, -0.2, z) * smoothstep(0.1, 0.5, y) * head)
		mask = smoothstep(0.6, 1.1, y) * smoothstep(-0.02, 0.2, z) * smoothstep(0.3, 0.12, HR[:, 0]) * head
		col = mix(col, C["back"], 0.6 * smoothstep(0.25, 0.5, z) * head)
		col = mix(col, C["dark"], 0.35 * mask)
		col = mix(col, C["pale"], pale)
		# Dark hands, feet and tail tip, shading in from the coat.
		pts, rad, S_ = self.tail()
		t = np.zeros(len(P))
		tl = region == "tail"
		if tl.any():
			_, seg, u = sd_polyline(R[tl], pts, rad, margin=9)
			t[tl] = S_[seg] + (S_[np.minimum(seg + 1, len(S_) - 1)] - S_[seg]) * u
		col = mix(col, C["back"], 0.8 * tl * np.maximum(smoothstep(0.1, 0.8, nz), smoothstep(-0.1, 0.6, -N[:, 1])))
		col = mix(col, C["dark"], 0.55 * smoothstep(0.6, 0.98, t))
		fore = seg_t(mirror(R), ARM["joint"], ARM["foot"])
		col = mix(col, C["dark"], 0.5 * np.maximum(is_("hand", "claw"), is_("arm") * smoothstep(0.55, 1.0, fore)))
		col = mix(col, C["dark"], 0.65 * is_("foot", "hoof") * (0.25 + 0.75 * smoothstep(0.5, 1.5, R[:, 1])) + 0.16 * is_("leg") * smoothstep(1.5, 0.7, R[:, 2]))
		# Ears: the coat's back colour outside, soft skin inside.
		ear = region == "ear"
		inside = np.zeros(len(P))
		for sx in (-1, 1):
			q = (P - HEAD0 - EAR * (sx, 1, 1)) @ self.ear_turn(sx)
			on = (P[:, 0] * sx > 0) * smoothstep(-0.02, 0.025, q[:, 1])
			inside = np.maximum(inside, on * smoothstep(1.15, 0.85, np.hypot(q[:, 0] / 0.13, (q[:, 2] - 0.02) / 0.25)))
		ec = mix(np.tile(mix(C["coat"], C["back"], 0.6), (len(P), 1)), C["inner"], inside)
		col = np.where(ear[:, None], ec, col)
		# Darker round the eye.
		c = mirror((self.eyes["R"]["c"] - HEAD0)[None])[0]
		col = mix(col, C["dark"], 0.3 * soft(c, (0.17, 0.18, 0.15), 0.4) * head * ~np.asarray(self.on_lid))
		col = mix(col, C["dark"] * 0.45, 0.75 * soft(c + np.array((0, -0.005, 0.004)), (0.14, 0.158, 0.124), 0.12) * head * ~np.asarray(self.on_lid))
		# Bare nose with two nostrils, the split under it and the lips.
		half = np.interp(H[:, 2], (-0.04, 0.0, 0.06, 0.13, 0.2, 0.25, 0.285), (0.02, 0.045, 0.11, 0.145, 0.145, 0.115, 0.045))  # broad and square, a V to the split lip
		nose = smoothstep(0.008, -0.008, H[:, 0] - half) * smoothstep(-0.04, -0.025, H[:, 2]) * smoothstep(0.29, 0.275, H[:, 2]) * smoothstep(1.07, 1.1, H[:, 1]) * is_("nose", "muzzle", "head")
		col = mix(col, C["nose"], nose)
		comma = np.maximum(soft((0.095, 1.27, 0.1), (0.034, 0.09, 0.034), 0.2), soft((0.135, 1.22, 0.125), (0.04, 0.08, 0.018), 0.2))
		col = mix(col, C["nose"] * 0.3, comma * nose)
		line = smoothstep(0.012, 0.004, H[:, 0]) * smoothstep(1.08, 1.13, H[:, 1]) * (H[:, 2] < 0.01) * (H[:, 2] > -0.24)
		lip = smoothstep(0.024, 0.01, np.abs(H[:, 2] - lips_z(H))) * smoothstep(HINGE[1] - 0.03, HINGE[1] + 0.05, H[:, 1])
		col = mix(col, C["nose"] * 0.55, np.maximum(0.6 * line, 0.8 * lip) * head)
		# The inside of the mouth: a red palate and gums, a pink tongue.
		gap = np.where(jaw > 0.5, lips_z(H) - H[:, 2] < 0.012, H[:, 2] - lips_z(H) < 0.012) & (H[:, 1] > HINGE[1] - 0.02) & (np.abs(nz) > 0.35) & (self.form(P) < -0.012)
		hollow = _len((mirror(opened) - np.array((0, 1.08, -0.235))) / np.array((0.135, 0.12, 0.07))) < 1
		wet = (gap | hollow & (jaw < 0.5)) & head
		mouth = np.tile(rgb(142, 62, 66), (len(P), 1)) * (0.6 + 0.5 * smoothstep(0.95, 1.15, H[:, 1]))[:, None]
		tongue = smoothstep(0.13, 0.1, H[:, 0]) * smoothstep(1.16, 1.12, H[:, 1]) * (jaw > 0.5)
		mouth = mix(mouth, rgb(214, 118, 120), 0.9 * tongue)
		col = np.where(wet[:, None], mouth, col)
		horn = is_("claw", "hoof")
		tip = np.where(region == "hoof", smoothstep(1.6, 2.1, P[:, 1]), 0.3)
		col = np.where(horn[:, None], C["claw"] * (0.85 + 0.45 * tip + 0.18 * (hairs - 0.5))[:, None], col)
		# The soles.
		col = mix(col, C["dark"] * 0.6, 0.7 * is_("foot") * smoothstep(-0.6, -0.9, nz) * smoothstep(0.1, 0.03, P[:, 2]))
		light = 0.95 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		hairy = (1 - nose) * ~wet * ~horn * (1 - 0.45 * is_("hand", "foot")) * (1 - 0.6 * ear) * ~np.asarray(self.on_lid)
		col = col * (1 - 0.26 * hairy * (1 - locks) ** 1.5)[:, None]
		hairy = hairy * (1 - 0.65 * is_("head", "muzzle") * smoothstep(0.0, 0.4, H[:, 1]))  # a smooth face
		shade = 0.3 * (locks - 0.55) + 0.36 * (hairs - 0.5)
		return col * (light * (1 + 0.6 * shade * hairy) * (1 - (0.42 - 0.2 * ear) * crease * ~wet))[:, None]

	def eye_look(self, variant):
		C = self.COATS[variant]
		return dict(iris=C["iris"], pupil=18, ring=self.IRIS, ball=rgb(40, 30, 28), lid=0.9, lid_rgb=C["lid"])

	# -- fur --
	def tuft_sites(self, P, N):
		"""Where locks of hair stand off the body, how long they are and how they lie: short and close, longer on the neck,
		the chest and under the tail."""
		q = self.closed(P)
		region = self.regions(P)
		on = lambda *r: np.isin(region, r)
		H = mirror(q - HEAD0)
		up, front = self.along(q)
		chest = on("torso", "neck") * smoothstep(0.4, 0.9, front) * smoothstep(1.8, 2.8, up)
		under = np.maximum(on("tail") * smoothstep(0.0, -0.6, N[:, 2]) * smoothstep(0.7, 1.3, q[:, 2]), 1.1 * on("torso", "leg") * smoothstep(0.1, -0.5, N[:, 2]) * smoothstep(1.35, 1.6, q[:, 2]))
		rear = on("leg", "torso") * smoothstep(0.1, 0.7, -N[:, 1]) * smoothstep(3.6, 2.4, q[:, 2])
		length = np.select([on("torso"), on("neck"), on("tail"), on("leg"), on("arm")], [0.25, 0.25, 0.2, 0.24, 0.21], 0.2)
		length = length + 0.08 * chest + 0.15 * under + 0.05 * rear
		chance = np.select([on("torso"), on("neck"), on("tail"), on("leg"), on("arm")], [0.6, 0.85, 0.5, 0.6, 0.5], 0.0)
		chance = np.maximum(chance, np.maximum(chest, np.maximum(under, 0.8 * rear)))
		small = np.where(on("leg"), smoothstep(1.1, 2.0, q[:, 2]), np.where(on("tail"), smoothstep(0.3, 1.6, q[:, 2]), np.where(on("arm"), smoothstep(1.0, 0.2, seg_t(H + HEAD0, ARM["joint"], ARM["foot"])), 1)))
		length = length * (0.62 + 0.38 * small)
		chance = np.where(on("leg"), chance * smoothstep(1.25, 1.7, q[:, 2]), chance)
		chance = np.where(on("tail"), chance * smoothstep(0.25, 0.9, q[:, 2]), chance)
		chance = np.where(on("arm") & (seg_t(H + HEAD0, ARM["joint"], ARM["foot"]) > 0.9), 0, chance)
		back = on("head") & (H[:, 1] < 0.35 - 0.6 * smoothstep(0.3, 0.45, H[:, 2]))  # the back of the head and the cheeks
		length = np.where(back, 0.15, length)
		chance = np.where(back, 0.8, chance)
		chance = np.where(self.jaw_w(P) > 0, 0, chance)
		bald = np.min([p.sdf(P) for p in self.PARTS if p.region == "ear"], 0)
		chance = np.where(bald < 0.07, 0, chance)
		for e in self.eyes.values():
			chance = np.where(_len(P - e["c"]) < 2.2 * e["r"], 0, chance)
		return chance, length, self.flow(q, region)

	def view(self, name):
		"""Room over its head for the arms."""
		self.HI = (*type(self).HI[:2], 8.6)
		cam = super().view(name)
		del self.HI
		return cam

	def draft(self, args):
		self.TEX_RES = 1024 if "--fine" in args else 640
		self.quick = True
		super().draft(args)

	def previews(self):
		"""The scale picture from further off: it stands taller than the camera there expects."""
		camera = Z.camera

		def taller(loc, target, lens=50, ortho=None):
			if lens == 40:
				loc, target = (loc[0] * 1.45, loc[1], 4.4), (0, 0.4, 3.4)
			return camera(loc, target, lens, ortho)
		Z.camera = taller
		try:
			super().previews()
		finally:
			Z.camera = camera

	quick = False

	def load(self, *a):
		"""The pictures hide back faces, as Roblox does."""
		out = super().load(*a)
		for m in bpy.data.materials:
			if m.use_nodes and any(n.type == "TEX_IMAGE" for n in m.node_tree.nodes):
				m.use_backface_culling = True
				fur_locks.cull(m)
		return out

	def make_material(self, path):
		"""The tufts grow once the texture is painted: they take their colour from it."""
		body = self.kind == Z.BODY
		body[:len(self.tooth)] &= self.tooth == 0
		me, self.root_at = grow(self.ob.data, body, self.TUFTS, self.tuft_sites, width=0.32, lift=0.17, gap=0.4, stray=0.16, soft=0.8, blade=True)
		self.ob.data = me
		more = len(me.vertices) - len(self.kind)
		self.kind = np.concatenate([self.kind, np.full(more, Z.BODY)])
		self.side = np.concatenate([self.side, np.full(more, "", self.side.dtype)])
		mat = super().make_material(path)
		if self.quick:
			fur_locks.cull(mat)
		return mat

	# -- posing --
	def trunk(self, b, pelvis=0.0, waist=0.0, chest=0.0, neck=0.0, head=0.0, at=(0.0, 0.0, 0.0), yaw=(0, 0, 0, 0, 0), roll=(0, 0, 0, 0, 0)):
		"""Sets the trunk from the pitch of each part in the world (degrees from standing, + leans back). at: where the hips
		move (x, y, z). yaw (+ to its left) and roll (+ right side down) are in the world too."""
		last = Matrix.Identity(3)
		for i, (n, a) in enumerate((("Hips", pelvis), ("Spine", waist), ("Chest", chest), ("Neck", neck), ("Head", head))):
			R = Rz(yaw[i]) @ Ry(roll[i]) @ Rx(a)
			b[n] = (last.inverted() @ R, Vector(at) if i == 0 else None)
			last = R

	def tail_pose(self, b, pitch, swing=lambda i: 0.0):
		"""pitch: of each tail bone in the world (+ lower, - higher than standing); swing: to the side, joint by joint."""
		last = b["Hips"][0]
		for i in range(TAIL_BONES):
			R = Rz(sum(swing(j) for j in range(i + 1))) @ Rx(pitch[i])
			b[f"Tail{i + 1}"] = (last.inverted() @ R, None)
			last = R

	def body_basis(self, clip, t):
		"""The body's pose, with the tail bent up where it would go into the ground."""
		basis = super().body_basis(clip, t)
		P = self.rig.fk(basis)
		_, rad, S_ = self.tail()
		for i in range(TAIL_BONES):
			n = f"Tail{i + 1}"
			M = self.rig.frame0(P, n) @ basis.get(n, Matrix.Identity(4))
			L, r = self.rig.length[n], float(np.interp((i + 1) / TAIL_BONES, S_, rad))
			tip = M @ Vector((0, L, 0))
			if tip.z < r:
				d = tip - M.translation
				flat = math.hypot(d.x, d.y)
				up = math.asin(max(-0.95, min(0.95, (r - M.translation.z) / L)))
				M3 = Matrix.Rotation(up - math.atan2(d.z, flat), 3, d.cross(Vector((0, 0, 1))).normalized()) @ M.to_3x3()
				basis[n] = (self.rig.frame0(P, n).to_3x3().inverted() @ M3).to_4x4()
				M = Matrix.Translation(M.translation) @ M3.to_4x4()
			P[n] = M
		return basis

	def point_bone(self, basis, P, name, to):
		M = self.rig.frame0(P, name)
		r3 = M.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference((to - M.translation).normalized())
		basis[name] = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		P[name] = M @ basis[name]

	def set_bone(self, basis, P, name, R):
		"""Turns a bone to R times its rest direction in the world."""
		M = self.rig.frame0(P, name)
		basis[name] = (M.to_3x3().inverted() @ R @ self.rig.rest[name].to_3x3()).to_4x4()
		P[name] = M @ basis[name]

	def two_bones(self, basis, P, up, lo, goal, pole, most=0.965):
		"""Points two bones so that the end of the second reaches goal, bending towards pole; the joint never snaps straight."""
		s = self.rig.frame0(P, up).translation.copy()
		l1, l2 = self.rig.length[up], self.rig.length[lo]
		v, full = goal - s, l1 + l2
		knee, room = full * most, full * (0.995 - most)
		if v.length > knee:
			d = knee + room * (1 - math.exp(-(v.length - knee) / room))
			self.miss = max(self.miss, v.length - d)
			v = v * (d / v.length)
		d = max(v.length, abs(l1 - l2) * 1.02 + 1e-4)
		u = v.normalized()
		pole = (pole - pole.dot(u) * u).normalized()
		c = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
		self.point_bone(basis, P, up, s + u * l1 * c + pole * l1 * math.sqrt(1 - c * c))
		self.point_bone(basis, P, lo, s + v)

	miss = 0.0  # how far the worst foot was out of reach

	@staticmethod
	def bend(a, b, c):
		"""The way a joint b points at rest, away from the line from a to c."""
		a, b, c = (np.array(v, float) for v in (a, b, c))
		d = unit(c - a)
		return unit(b - a - (b - a) @ d * d)

	def solve_leg(self, basis, P, key, foot):
		"""foot: at = where the toe is (studs, from its rest spot); roll = of the whole long foot (degrees): + tip up, turning on the
		heel; - heel up, turning on the toe, which stays flat until the heel is BEND high and then rolls off over its claw;
		knee = how far out the knee points."""
		n, sx = "Leg" + key + "_", SIDES[key[1]]
		p = lambda k: Vector((sx * LEG[k][0], *LEG[k][1:]))
		ground = Vector((sx * LEG["ground"][0], LEG["ground"][1], 0))
		ball, roll = p("ball") - ground, foot["roll"]
		a = roll if roll > 0 else -5 * math.log1p(math.exp((-roll - BEND) / 5))
		edge = Vector((0, HEEL if a > 0 else TOE, 0))
		at = ground + Vector(foot["at"]) + edge + Rx(a) @ (ball - edge)
		shank = Rx(roll)
		goal = at + shank @ (p("hock") - p("ball"))
		pole = self.bend(LEG["top"], LEG["knee"], LEG["hock"])
		self.two_bones(basis, P, n + "Upper", n + "Lower", goal, Vector((sx * (pole[0] + foot["knee"]), pole[1], pole[2])))
		self.set_bone(basis, P, n + "Hock", shank)
		self.set_bone(basis, P, n + "Hoof", Rx(a))

	def on(self, P, bone, p):
		"""Where the rest-pose point p is while it moves with a bone."""
		return P[bone] @ self.rig.rest[bone].inverted() @ Vector(p)

	def solve_arm(self, basis, P, key, arm):
		"""arm: at = where the wrist is, a point on the standing animal that moves with `on`; elbow = which way it points (for the right
		arm, in the chest's frame); hand, fingers = bent back (+) or curled in (-), degrees; turn = of the hand round the forearm."""
		n, sx = "Leg" + key + "_", SIDES[key[1]]
		m = lambda v: Vector((sx * v[0], v[1], v[2]))
		goal = Vector(arm["world"]) if arm.get("world") else self.on(P, arm["on"], m(arm["at"]))
		D = P["Chest"].to_3x3() @ self.rig.rest["Chest"].to_3x3().inverted()
		self.two_bones(basis, P, n + "Upper", n + "Lower", goal, D @ m(arm["elbow"]), 0.97)
		for bone, deg, aim in (("Hoof", arm["hand"], arm.get("aim")), ("Fingers", arm["fingers"], arm.get("aim2"))):
			if aim:  # points that way in the world
				self.point_bone(basis, P, n + bone, self.rig.frame0(P, n + bone).translation + Vector(aim))
				if deg:
					basis[n + bone] = basis[n + bone] @ self.rig.basis(n + bone, Rx(deg))
					P[n + bone] = self.rig.frame0(P, n + bone) @ basis[n + bone]
				continue
			R = Rx(deg) if bone == "Fingers" else Ry(sx * arm["turn"]) @ Rx(deg)
			basis[n + bone] = self.rig.basis(n + bone, R)
			P[n + bone] = self.rig.frame0(P, n + bone) @ basis[n + bone]

	def pose(self, clip, f):
		n = self.CLIPS[clip]
		if clip == "Squint":
			return super().pose(clip, f)
		t = min(max(f, 0), n) / n if clip in Z.ONESHOT else (f % n) / n
		basis = self.body_basis(clip, t)
		P = self.rig.fk(basis)
		for key in ("BL", "BR"):
			foot = dict(at=(0, 0, 0), roll=0.0, knee=0.0)
			foot.update(self.foot(clip, t, t * n, key))
			self.solve_leg(basis, P, key, foot)
		for key in ("FL", "FR"):
			self.now = P
			arm = dict(at=ARM["foot"], on="Chest", elbow=self.bend(ARM["top"], ARM["joint"], ARM["foot"]), hand=0.0, fingers=0.0, turn=0.0)
			arm.update(self.arms(clip, t, t * n, key))
			self.solve_arm(basis, P, key, arm)
		return basis

	def step(self, clip, t, key):
		"""A hind foot in a gait. On the ground it moves back exactly as fast as the ground; the swing leaves and lands without a jerk.
		The roll of the long foot is a smooth loop, 0..1 the stance, 1..2 the swing."""
		g = self.GAITS[clip]
		d, E, walk = g["duty"], g["exc"], clip == "Walk"
		u = (t - g["phase"][key]) % 1.0
		s = (u - d) / (1 - d)
		if u < d:
			y, z = g["ahead"] * E - E * u / d, 0.0
		else:
			v0, v1 = (-E * (1 - d) / d * g[k] for k in ("off", "land"))
			y = (g["ahead"] - 1) * E + v0 * s + (10 * E - 6 * v0 - 4 * v1) * s**3 + (-15 * E + 8 * v0 + 7 * v1) * s**4 + (6 * E - 3 * v0 - 3 * v1) * s**5
			top = g["top"]
			z = g["lift"] * math.sin(math.pi * (s + (0.5 - top) / (top - top * top) * s * (1 - s))) ** 1.6
		on = lambda *keys: loop(u, [(q * d if q <= 1 else d + (q - 1) * (1 - d), v) for q, v in keys], 0.03 if walk else 0.045)
		x = (1 if key[1] == "L" else -1) * (0.2 if walk else 0.24)  # the feet step close to the line it walks on
		if walk:  # the heel lands first, the sole lies flat, then the heel rises and the toe pushes off
			roll = on((0, 9), (0.14, 0), (0.55, 0), (0.8, -22), (1, -52), (1.3, -50), (1.7, -4), (1.92, 9))
		else:
			roll = on((0, 6), (0.12, 0), (0.42, 0), (0.75, -30), (1, -62), (1.3, -58), (1.7, -4), (1.92, 7))
		if u < d and roll > -0.5 and u / d > 0.12:
			roll = min(roll, 0.0) if abs(roll) > 0.5 else 0.0
		return dict(at=(x, y + self.UNDER[clip], z), roll=roll)

	UNDER = {"Walk": -0.6, "Run": -0.55, "Flee": -0.55}  # how far behind their standing place the feet work: under the hips

	# -- clips --
	def body(self, clip, t, f):
		b = {}
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		q = lambda *keys: spline(f, keys)

		def ears(L, R=None):
			b["EarL"], b["EarR"] = (L, None), (R or L, None)

		def jaw(deg):
			b["Jaw"] = (Rx(-deg), None)
		if clip == "Idle":
			br = s(3)
			look = spline(f, [(0, 0), (12, 14), (30, 15), (48, -11), (62, -9)], 72)
			late = spline(f, [(0, 0), (15, 11), (33, 14), (51, -9), (65, -7)], 72)
			self.trunk(b, pelvis=0.3 * br, waist=0.6 * br, chest=0.9 * br, neck=0.8 * br, head=0.6 * br + 2 * s(1) , at=(0.03 * s(1), 0, 0.008 * br - 0.008),
				yaw=(0, 0, 0.12 * late, 0.55 * late, look), roll=(0.6 * s(1), 0, 0, 0, -0.15 * late))
			ears(Rz(22 * pulse(t, 0.36, 0.05)), Rz(-22 * pulse(t, 0.7, 0.05)))
			self.tail_pose(b, [0] * 5, lambda i: (0.8 + 0.9 * i) * (s(1, -0.07 * i) + math.sin(TAU * 0.07 * i) * (0.5 + 0.5 * c(0))))
			jaw(2.5 * pulse(t, 0.55, 0.12) * (1 + s(6)))
		elif clip == "Walk":
			g = self.GAITS[clip]
			mid = g["phase"]["BL"] + g["duty"] / 2  # when the left leg stands straight under the hips
			side = c(mid)
			self.trunk(b, pelvis=-4 + 1.2 * c(mid + 0.1, 2), waist=-3 + 0.8 * c(mid + 0.12, 2), chest=-2 + 0.8 * c(mid + 0.15, 2), neck=-2, head=0 + 1.2 * c(mid + 0.2, 2),
				at=(-0.09 * side, 0.03, 0.0 + 0.06 * c(mid, 2)), yaw=(-6 * c(0.0), -2 * c(0.0), 4 * c(0.0), 2 * c(0), 0), roll=(3 * side, 0.5 * side, -1.5 * side, 0, 0))
			ears(Rx(3 * c(0.4, 2)))
			self.tail_pose(b, [-12, -18, -22, -14, -8 + 2 * c(0.2, 2)], lambda i: (2 + 1.4 * i) * c(0.05 + 0.07 * i))
		elif clip in ("Run", "Flee"):
			A = 1.25 if clip == "Flee" else 1.0
			g = self.GAITS[clip]
			mid = g["phase"]["BL"] + g["duty"] / 2
			side = c(mid)
			lean = -20 if clip == "Flee" else -13
			self.trunk(b, pelvis=lean + 2.5 * A * c(mid + 0.12, 2), waist=lean + 1.5 * A * c(mid + 0.14, 2), chest=lean + 2 + A * c(mid + 0.16, 2), neck=0.8 * lean, head=0.1 * lean + 2 * c(mid + 0.2, 2),
				at=(-0.07 * side, 0.05, -0.04 - 0.06 * A * c(mid - 0.02, 2)), yaw=(-8 * A * c(0.0), -2 * c(0), 5 * A * c(0.0), 2 * c(0), 0), roll=(3 * side, 0, -2 * side, 0, 0))
			ears(Rx(48 + 5 * s(2)) if clip == "Flee" else Rx(18 + 6 * c(0.4, 2)))
			jaw(7 + 3 * c(0.3, 2) if clip == "Flee" else 2)
			self.tail_pose(b, [-42 * A - 2 * c(0.1, 2), -50 * A - 3 * c(0.14, 2), -52 * A - 4 * c(0.18, 2), -22 * A - 5 * c(0.22, 2), -4 * A - 7 * c(0.27, 2)], lambda i: (1.8 + 1.2 * i) * c(0.03 + 0.08 * i))
		elif clip == "Graze":
			u = self.bite(t)
			chew = s(12) * smoothstep(0.35, 0.7, u)
			self.trunk(b, pelvis=-27 + 2 * u, waist=-35 + 3 * u, chest=-43 + 5 * u, neck=-62 + 14 * u, head=-40 + 14 * u + 1.5 * chew, at=(-0.03, -0.15, -0.75 + 0.05 * u),
				yaw=(0, 0, 2 * s(1), 5 * s(1) - 3 * u, 4 * s(1, 0.05)), roll=(0, 0, 0, 0, 3 * s(2)))
			jaw(4 + 3 * u + 3.5 * chew)
			ears(Rx(-4 - 14 * pulse(t, 0.3, 0.05)), Rx(-4 - 14 * pulse(t, 0.77, 0.05)))
			self.tail_pose(b, [-25, -35, -35, -8, 0], lambda i: (1.2 + 1.2 * i) * s(1, -0.08 * i))
		elif clip == "Startle":
			# Crouches, rears to its full height with the arms thrown up, hops back once and settles.
			rise = q((0, 0), (4, -0.3), (10, 0.26), (14, 0.22), (16, -0.06), (19, 0.7), (21, 0.52), (23.8, -0.2), (28, -0.1), (38, 0))
			back = q((0, 0), (4, -0.05), (15, -0.12), (21, -0.44), (25, -0.42), (38, 0))
			lean = q((0, 0), (4, -14), (9, 12), (14, 13), (19, 5), (23.5, -7), (29, 2), (38, 0))
			shake = q((0, 0), (8, 0), (10, 1), (14, 1), (17, 0), (38, 0)) * math.sin(TAU * f / 5)
			self.trunk(b, pelvis=0.8 * lean, waist=lean, chest=1.15 * lean, neck=q((0, 0), (4, -6), (9, 14), (15, 8), (23, -8), (30, 2), (38, 0)), head=q((0, 0), (4, 4), (10, 12), (16, 5), (23, 2), (30, 4), (38, 0)),
				at=(0, back, rise), yaw=(0, 0, 0, 2 * shake, 5 * shake))
			jaw(q((0, 0), (5, 3), (10, 15), (18, 13), (25, 7), (32, 1), (38, 0)))
			ears(Rx(q((0, 0), (4, -10), (9, 34), (24, 38), (38, 0))))
			puff = q((0, 0), (4, 4), (9, 2), (15, -4), (19, -30), (23, -14), (29, -4), (38, 0))
			self.tail_pose(b, [0.7 * puff, 0.9 * puff, puff, puff, 0.9 * puff], lambda i: 3 * shake)
		elif clip == "Struggle":
			# Leans back against the rope, wrenching from side to side and striking with one arm and then the other.
			pull, tw = s(2, 0.05), s(1)
			self.trunk(b, pelvis=7 + 3 * pull, waist=12 + 5 * pull, chest=14 + 7 * pull, neck=6 + 10 * pull, head=2 + 9 * s(2, -0.07), at=(0.06 * tw, -0.22 - 0.06 * pull, -0.16 + 0.07 * pull),
				yaw=(5 * tw, -2 * tw, -11 * tw, 4 * s(1, 0.3), 15 * s(1, 0.3)), roll=(2 * tw, 4 * tw, 7 * tw, 0, -9 * s(1, 0.25)))
			jaw(9 + 4 * s(2, 0.2))
			ears(Rx(42 + 6 * s(2)))
			self.tail_pose(b, [-8, -8, -5, -3, -3], lambda i: (4 + 2.5 * i) * s(1, -0.1 * i - 0.1))
		elif clip == "Exhausted":
			br, sway = s(5) + 0.18 * s(10), s(1)
			self.trunk(b, pelvis=-9 + 0.8 * br, waist=-16 + 2 * br, chest=-23 + 3 * br, neck=-46 + 4 * s(5, -0.08), head=-40 + 3.5 * s(5, -0.15), at=(0.05 * sway, -0.1, -0.32 + 0.03 * br),
				yaw=(0, 0, 1.5 * sway, 3 * s(1, -0.07), 4 * s(1, -0.14)), roll=(1.5 * sway, 1.5 * sway, 2 * sway, 2 * sway, 3 * sway))
			jaw(9 + 3 * s(5, -0.1))
			ears(Rx(26 + 3 * br) @ Ry(-14), Rx(26 + 3 * br) @ Ry(14))
			self.tail_pose(b, [-6, -8, -6, 0, 0], lambda i: (0.8 + 0.8 * i) * s(1, -0.1 * i))
		return b

	@staticmethod
	def bite(t):
		"""How near the mouth the right hand is in Graze, 0 (on the ground) to 1; two bites a loop."""
		return spline((t * 2 % 1.0) * 48, ((0, 0), (9, 0), (19, 1), (34, 1), (44, 0), (48, 0)))

	def foot(self, clip, t, f, key):
		side = SIDES[key[1]]
		if clip in self.GAITS:
			return self.step(clip, t, key)
		q = lambda *keys: spline(f, keys)
		if clip == "Graze":  # squats on the whole length of its feet
			return dict(at=(side * 0.12, 0.1, 0), knee=0.35)
		if clip == "Startle":
			a = 27 if side < 0 else 31  # it steps back into place one foot after the other
			air = q((0, 0), (16.2, 0), (18.8, 0.4), (20, 0.33), (22, 0), (38, 0))
			small = q((0, 0), (a, 0), (a + 2.5, 0.12), (a + 5, 0), (38, 0))
			return dict(at=(side * q((0, 0), (16, 0), (22, 0.08), (a, 0.08), (a + 5, 0), (38, 0)), q((0, 0), (16, 0), (22, -0.4), (a, -0.4), (a + 5, 0), (38, 0)), max(0.0, air + small)),
				roll=q((0, 0), (5, 0), (9, -26), (13.5, -24), (15.2, -14), (17.8, -62), (20.5, -14), (22.2, 0), (a, 0), (a + 2, -22), (a + 5, 0), (38, 0)))
		if clip == "Struggle":
			return dict(at=(side * 0.14, 0.12 if side < 0 else -0.14, 0))
		if clip == "Exhausted":
			return dict(at=(side * 0.08, 0, 0))
		return {}

	def arms(self, clip, t, f, key):
		side = SIDES[key[1]]
		x0, y0, z0 = ARM["foot"]
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		c = lambda ph, n=1: math.cos(TAU * n * (t - ph))
		q = lambda *keys: spline(f, keys)
		if clip == "Idle":
			return dict(at=(x0, y0 + 0.02 * s(3), z0 + 0.03 * s(3)), hand=3 * s(3, -0.1), fingers=4 * s(1, 0.1 * side) - 4 * math.sin(TAU * 0.1 * side))
		if clip == "Walk":  # each arm swings with the opposite leg
			w = c(0.02 if side > 0 else 0.52)
			return dict(at=(x0 - 0.02, y0 + 0.04 + 0.17 * w, z0 + 0.12 + 0.07 * w), hand=4 - 6 * c(0.14 if side > 0 else 0.64), fingers=-5)
		if clip in ("Run", "Flee"):
			A = 1.3 if clip == "Flee" else 1.0
			w = c(0.02 if side > 0 else 0.52)
			return dict(at=(x0 - 0.06, y0 - 0.02 + 0.26 * A * w, z0 + 0.5 + 0.16 * A * w), hand=6 - 9 * c(0.12 if side > 0 else 0.62), fingers=-12)
		if clip == "Graze":
			if side < 0:  # leans on this hand
				return dict(world=(-0.8, 2.5, 0.32), elbow=(0.9, -0.7, 0.2), aim=(0.1, 0.95, -0.3), aim2=(0.05, 1.0, -0.06))
			u = self.bite(t)
			mouth, wrist = (self.on(self.now, "Head", p) for p in (HEAD0 + (0.03, 1.24, -0.3), HEAD0 + (0.42, 1.2, -1.32)))
			spot = Vector((0.6, 2.9, 0.5))
			w = spot.lerp(wrist, u) + Vector((0.16, 0.0, 0.0)) * math.sin(math.pi * u)
			curl = smoothstep(0.02, 0.3, u)
			to = Vector((-0.1, 0.9, -0.3)).lerp((mouth - wrist).normalized(), u).normalized()
			return dict(world=tuple(w), elbow=(0.8 - 0.2 * u, -0.4 + 0.8 * u, -0.2 - 0.7 * u), aim=tuple(to), aim2=tuple(to), fingers=-22 * float(curl))
		if clip == "Startle":
			up = q((0, 0), (2, -0.03), (13, 1), (16, 0.97), (20, 0.78), (28, 0.12), (34, 0), (38, 0))
			fan = 0.1 * q((0, 0), (9, 0), (11, 1), (15, 1), (19, 0), (38, 0)) * math.sin(TAU * f / 6 + (0 if side > 0 else 1.5))
			return dict(at=(x0 + 0.62 * up, y0 - 0.45 * up + 0.8 * math.sin(math.pi * min(1.0, max(0.0, up))) + fan, z0 + 3.2 * up), elbow=(0.6 + 0.6 * max(up, 0), -0.75, -0.35), hand=48 * up, fingers=22 * up)
		if clip == "Struggle":
			w = 0.5 + 0.5 * s(1, 0.0 if side > 0 else 0.5)
			w = w * w * (3 - 2 * w)
			down = 0.5 + 0.5 * s(1, -0.16 if side > 0 else 0.34)
			return dict(at=(x0 + 0.42 + 0.05 * w, y0 + 0.02 + 0.8 * w, z0 + 0.25 + 0.85 * down), elbow=(0.9, -0.6, -0.3), hand=26 * down - 14 * w, fingers=12 * down - 20 * (1 - down))
		if clip == "Exhausted":  # they hang straight down
			S0 = self.on(self.now, "Chest", (side * ARM["top"][0], *ARM["top"][1:]))
			return dict(world=(S0.x + side * 0.14, S0.y + 0.25 + 0.03 * s(1, -0.1), S0.z - 2.15), elbow=(0.5, -0.9, 0.2), aim=(0.0, 0.25, -1.0), aim2=(0.0, 0.05, -1.0))
		return {}

	now: dict = {}  # the pose while the arms are being worked out: {bone: matrix}


def make_blink(sheet=None):
	"""Runs blink.py for this species. That script judges the eye by the faces within three eye sizes; this muzzle is wider, so from
	in front it would look at the eye from inside the head. Here everything else hides the eye as well."""
	import blink

	class Eye(blink.Eye):
		def showing(self, points, view, which):
			if not hasattr(self, "at"):
				near = np.linalg.norm(self.open[self.a.faces].mean(1) - self.centre, axis=1) < self.half * 3
				keep = near | self.mine[self.a.faces[:, 0]]
				self.at = np.where(keep, np.cumsum(keep) - 1, -1)
			m, _ = blink.look(points, self.a.faces, self.centre, view, self.half, blink.RES)
			k = np.where(m >= 0, self.at[m], -1)
			return (k >= 0) & which[k]
	blink.Eye = Eye
	print(blink.make(("Procoptodon", sheet)))


if __name__ == "__main__":
	if "--blink" in sys.argv:  # after the export, instead of blink.py; a folder after it for pictures
		make_blink(next(iter(sys.argv[sys.argv.index("--blink") + 1:]), None))
	else:
		main(Procoptodon)
