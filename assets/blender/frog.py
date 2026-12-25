"""Farmerville frog generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/frog.py              # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/frog.py --preview    # ...and the lineup / motion / action / scale previews
    /tmp/bvenv/bin/python assets/blender/frog.py --action     # chase-clip contact sheet only (no export)
    /tmp/bvenv/bin/python assets/blender/frog.py --squint     # the squint close-up preview only (no export)

Follows assets/blender/ANIMAL_SPEC.md (hopping four-legged body plan). Uses
the hopper kit at the top of rabbit.py (same SDF / surface nets / paint /
skin / IK / export / checks pipeline as cow.py and horse.py).

Size (rest pose, sitting): about 0.9 studs to the top of the eyes, 1.5 long
(snout to the folded heels), 1.15 wide across the folded knees.

Mesh: soft SDF: a squat pear-shaped body tilted nose-up, a wide flat head
with a broad rounded snout, big domed eyes on top, a real mouth slit (the
lips part when the jaw opens, the inside is painted dark pink), a throat sac,
slim arms with three round-tipped fingers, big folded hind legs (heavy
thighs, long feet with four webbed toes). Surface nets, Taubin smoothing,
decimated to about 2,500 triangles; soles cut flat at z = 0.

Rig: shared quadruped names without ears or tail (a frog has neither):
Root, Hips, Spine, Chest, Neck, Head, the four three-bone legs (front
Upper/Lower/Hoof = upper arm / forearm / hand; hind = thigh / shin / long
foot), plus `Jaw` (lower jaw), `Throat` (sac pulse, child of Jaw) and
`Tongue1` -> `Tongue2` (the tongue lying on the mouth floor, child of Jaw),
and four eyelid bones under Head (`LidL`, `LidR` upper, `LidLowL`,
`LidLowR` lower) with their heads at the centres of the eye domes.

Eyelids (the kit's eyelid section in rabbit.py): dome-shaped shells on each
eye dome inside the Body mesh (264 triangles): the upper lid covers the top
of the dome in skin colour (with a dark lid line), the lower lid is a thin
crescent at the foot of the dome; every lid vertex is weighted 100 % to its
lid bone and only `Squint` keys them.

Clips (24 fps, first frame == last frame, in place, no root motion):
    Idle      72  slow breathing, fast buccal throat pumping, one big croak (the sac balloons), small head turns
    Walk      24  one small hop (sit, push, short flight, arms land first, legs fold)
    Run       14  a bigger hop
    Graze     96  watches a fly, crouches, the mouth snaps open and the tongue shoots out and back,
                  gulp (throat swallow, head bob), then a second quicker snap
    Startle   28  (1.17 s, NOT looped) flinch, crouch, a big straight-up jump (~0.75 studs clear,
                  legs fully stretched below), land with a squash, settle
    Flee      12  long fast leaps, legs stretched straight out behind in the air
    Struggle  24  alternating swimming kicks with both hind legs, arms pushing, body twisting, mouth open
    Exhausted 72  flattened on its belly, legs splayed, heavy throat pumping and flank heaves
    Squint    48  (2.0 s, NOT looped) the chase standoff glare, lids only: frames 0..30 the upper lids
                  slide slowly down over the domes and the lower lids rise into a narrow slit (the
                  pupils just peek out under the lid line, inner corners lower = angry brow),
                  frames 30..48 held still (the game freezes on the last frame)
The body surges forward through the air and settles back over the planted
feet; planted feet move backwards at exactly the ground speed.

Ground speeds (studs per second at normal playback):
    Walk 1.00 studs/s  (24-frame loop, one 1.0-stud hop)
    Run  3.00 studs/s  (14-frame loop, one 1.75-stud hop)
    Flee 6.50 studs/s  (12-frame loop, one 3.25-stud leap)

Orientation: the frog looks along +Y in Blender (= -Z, Roblox forward, after
the Y-up glTF export). The animal's left (bones *L) is at -X.
"""

from __future__ import annotations

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import rabbit as kit  # noqa: E402
from rabbit import (  # noqa: E402
	LID_NAMES, SIDES, SQUINT, SQUINT_FRAMES, TAU, V, Part, Rx, Ry, Rz, _len, assign, axis_frame, chain_w, const_w, eval_verts, find_action, loop_keys,
	mix, pulse, rgb, rot_x, sd_ellipsoid, sd_roundcone, sd_sphere, seg_t, smoothstep, soft_ell, spline, surface_point,
	union_parts,
)

MOUTH_Z = 0.535  # mouth plane (design units)
SLIT_H = 0.0105  # half thickness of the mouth slit


def ell2d(P, c, r):
	"""Approximate signed distance to an ellipse in the XY plane (negative inside)."""
	q = (P[:, :2] - np.asarray(c)) / np.asarray(r)
	return (_len(q) - 1.0) * min(r)


def slit_h(P):
	"""Half thickness of the mouth slit: a thin line at the lips, a roomier mouth inside."""
	inner = ell2d(P, (0, 0.4), (0.2, 0.17))
	return SLIT_H + 0.013 * smoothstep(0.09, 0.02, inner)


def slit_sdf(P):
	band = np.abs(P[:, 2] - MOUTH_Z) - slit_h(P)
	inner = ell2d(P, (0, 0.4), (0.2, 0.17))
	return np.maximum(np.maximum(band, -inner), 0.3 - P[:, 1])


class Frog:
	SPECIES = "Frog"
	VARIANTS = ["Green", "Brown", "Tree", "Spotted"]
	TEX = 512
	SCALE = 1.06
	VOXEL = 0.0085
	TARGET_TRIS = 2500
	DECIMATE_SYMMETRY = False
	TRIS_RANGE = (1200, 3200)
	SIZE_RANGE = ((1.0, 1.35), (1.35, 1.7), (0.82, 1.0))
	GRID_LO = (-0.72, -0.82, -0.03)
	GRID_HI = (0.72, 0.95, 0.98)
	ROUGHNESS = 0.55
	SPECULAR = 0.35
	CAM_K = 0.72
	FACE_Z = 0.9
	SHIFT_MAX = 0.04
	AIR_BLEND = 0.05
	CLEAR = 0.03
	MAX_SLIP = 0.03
	STARTLE_AIR = 0.25
	CONTACT = {"F": (-0.03, 0.15), "B": (-0.04, 0.64)}
	MAXANG = {"F": 50, "B": 80}
	REQUIRED_BONES = [
		"Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw",
		"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
		"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof", *LID_NAMES,
	]
	BONE_ORDER = [
		"Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Throat", "Tongue1", "Tongue2", *LID_NAMES,
		"LegFL_Upper", "LegFL_Lower", "LegFL_Hoof", "LegFR_Upper", "LegFR_Lower", "LegFR_Hoof",
		"LegBL_Upper", "LegBL_Lower", "LegBL_Hoof", "LegBR_Upper", "LegBR_Lower", "LegBR_Hoof",
	]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 28, "Flee": 12, "Struggle": 24, "Exhausted": 72,
		SQUINT: SQUINT_FRAMES}
	ONESHOT = {"Startle", SQUINT}
	# Eyelids: dome-shaped shells on the eye domes (pivot = the dome's centre); the squint
	# narrows the iris band facing out-forward to a slit.
	# the dome only leaves a narrow band below the iris for the lower lid, so it rises less
	LIDS = dict(off=0.003, thick=0.008, gap=0.03, cover=0.63, rim=0.008, margin=0.0, ph_max=66.0, tilt=12.0, low_rise=0.13, low_extra=0.0, low_tilt=-5.0, paint_low=0.25, cap=1.12,
		paint_up=0.55, paint_ph=0.3, seg_up=8, seg_low=6, seg_bunch=0.5, r_fit=True)  # smooth shells, ~300 lid triangles
	LID_BONE_LEN = 0.08
	SQUINT_VARIANTS = ("Green", "Brown")
	SQUINT_CAM = ((0.8, 1.0, 0.45), (0.0, 0.0, 0.0), 1.7)
	EYE_C = 0.195, 0.44, 0.75  # eye dome centre (design units, x mirrored)
	EYE_R = 0.112

	@staticmethod
	def eye_look(sx):
		look = np.array([sx * 0.78, 0.5, 0.36])
		return look / np.linalg.norm(look)

	def eye_pivot(self, s):
		sx = SIDES[s]
		c = np.array([sx * self.EYE_C[0], self.EYE_C[1], self.EYE_C[2]])
		return self.warp(c), self.eye_look(sx), self.EYE_R * self.SCALE

	def eye_mask(self, parts, s, P):
		"""The iris band on the dome (design units): on the eye sphere, below the painted skin lid."""
		sx = SIDES[s]
		ec = np.array([sx * self.EYE_C[0], self.EYE_C[1], self.EYE_C[2]])
		q = P - ec
		r = _len(q)
		qn = q / np.maximum(r, 1e-9)[:, None]
		lid = smoothstep(0.62, 0.8, qn[:, 2] - 0.25 * (qn @ self.eye_look(sx)))
		# the iris wraps round the whole dome; the lids close over the half that looks out-forward
		# (and stops a little above where the dome sinks into the head)
		return (np.abs(r - self.EYE_R) < 0.012) * (lid < 0.5) * (qn @ self.eye_look(sx) > 0.15) * (qn[:, 2] > -0.2) * (np.sign(P[:, 0]) == sx)
	AIR_CLIPS = {"Startle", "Struggle"}
	# Hop gaits: hinds touch down at t = 0, the arms a moment earlier; both pairs stay planted
	# through the sit and the push, then the whole frog is in the air.
	GAITS = {
		"Walk": dict(v=1.0, phase={"BL": 0.0, "BR": 0.0, "FL": 0.93, "FR": 0.93}, duty={"F": 0.5, "B": 0.56},
			lift={"F": 0.06, "B": 0.16}, flex={"F": 20, "B": -10}, trail={"B": 0.04}, swing_pow={"B": 0.7}),
		"Run": dict(v=3.0, phase={"BL": 0.0, "BR": 0.0, "FL": 0.92, "FR": 0.92}, duty={"F": 0.4, "B": 0.46},
			lift={"F": 0.08, "B": 0.22}, flex={"F": 25, "B": 20}, trail={"B": 0.16}, swing_pow={"B": 0.95}),
		"Flee": dict(v=6.5, phase={"BL": 0.0, "BR": 0.0, "FL": 0.92, "FR": 0.92}, duty={"F": 0.3, "B": 0.37},
			lift={"F": 0.1, "B": 0.25}, flex={"F": 30, "B": 105}, trail={"B": 0.3}, swing_pow={"B": 1.6}),
	}
	ACTION_FRAMES = [
		("Startle", (3, 7, 11, 15, 20), "side"),
		("Flee", (0, 3, 5, 7, 10), "side"),
		("Struggle", (2, 6, 10, 14, 18), "34"),
		("Exhausted", (0, 6, 18, 36, 54), "34"),
	]

	def warp(self, P):
		return np.asarray(P, float) * self.SCALE

	def unwarp(self, Q):
		return np.asarray(Q, float) / self.SCALE

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.38, 0.34), (0, -0.1, 0.4), "Root"),
			"Spine": ((0, -0.1, 0.4), (0, 0.12, 0.48), "Hips"),
			"Chest": ((0, 0.12, 0.48), (0, 0.28, 0.55), "Spine"),
			"Neck": ((0, 0.28, 0.55), (0, 0.36, 0.6), "Chest"),
			"Head": ((0, 0.36, 0.6), (0, 0.76, 0.6), "Neck"),
			"Jaw": ((0, 0.33, MOUTH_Z - 0.01), (0, 0.74, 0.5), "Head"),
			"Throat": ((0, 0.42, 0.43), (0, 0.56, 0.42), "Jaw"),
			"Tongue1": ((0, 0.57, MOUTH_Z - 0.02), (0, 0.64, MOUTH_Z - 0.02), "Jaw"),
			"Tongue2": ((0, 0.64, MOUTH_Z - 0.02), (0, 0.72, MOUTH_Z - 0.02), "Tongue1"),
		}
		for s, sx in SIDES.items():
			B[f"LegF{s}_Upper"] = ((sx * 0.19, 0.3, 0.38), (sx * 0.31, 0.29, 0.21), "Chest")
			B[f"LegF{s}_Lower"] = ((sx * 0.31, 0.29, 0.21), (sx * 0.27, 0.42, 0.05), f"LegF{s}_Upper")
			B[f"LegF{s}_Hoof"] = ((sx * 0.27, 0.42, 0.05), (sx * 0.31, 0.57, 0.012), f"LegF{s}_Lower")
			B[f"LegB{s}_Upper"] = ((sx * 0.2, -0.36, 0.3), (sx * 0.5, -0.1, 0.2), "Hips")
			B[f"LegB{s}_Lower"] = ((sx * 0.5, -0.1, 0.2), (sx * 0.33, -0.47, 0.085), f"LegB{s}_Upper")
			B[f"LegB{s}_Hoof"] = ((sx * 0.33, -0.47, 0.085), (sx * 0.45, 0.16, 0.015), f"LegB{s}_Lower")
		return B

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = parts.append

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((-0.02 - y) / 0.3, 0, 1)
			wc = np.clip((y - 0.08) / 0.2, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}

		def head_w(P):
			y, z = P[:, 1], P[:, 2]
			jaw = smoothstep(MOUTH_Z + 0.006, MOUTH_Z - 0.006, z) * smoothstep(0.28, 0.36, y)
			neck = 0.5 * smoothstep(0.38, 0.28, y) * (1 - jaw)
			return {"Head": np.maximum(1 - jaw - neck, 0), "Jaw": jaw, "Neck": neck}

		tilt = rot_x(16)
		add(Part("body", lambda P: sd_ellipsoid(P, (0, -0.06, 0.36), (0.33, 0.47, 0.22), tilt), 0, torso_w, "torso"))
		add(Part("belly", lambda P: sd_ellipsoid(P, (0, -0.04, 0.22), (0.31, 0.42, 0.16)), 0.14, torso_w, "torso"))
		add(Part("rump", lambda P: sd_ellipsoid(P, (0, -0.4, 0.3), (0.25, 0.2, 0.18)), 0.16, torso_w, "torso"))
		# Head: wide and flat, a broad round snout, a soft lower jaw.
		add(Part("head", lambda P: sd_ellipsoid(P, (0, 0.44, 0.6), (0.33, 0.3, 0.14)), 0.13, head_w, "head"))
		add(Part("snout", lambda P: sd_ellipsoid(P, (0, 0.6, 0.57), (0.21, 0.16, 0.085)), 0.08, head_w, "head"))
		add(Part("jaw", lambda P: sd_ellipsoid(P, (0, 0.44, 0.5), (0.3, 0.3, 0.08)), 0.1, head_w, "head"))

		def throat_w(P):
			r = _len((P - np.array([0, 0.48, 0.41])) / np.array([0.2, 0.18, 0.1]))
			w = smoothstep(1.5, 0.55, r)
			return {"Throat": w, "Jaw": 1 - w}
		add(Part("throat", lambda P: sd_ellipsoid(P, (0, 0.48, 0.43), (0.18, 0.165, 0.075)), 0.07, throat_w, "throat"))
		# Big domed eyes on top, sitting in soft brow mounds.
		for s, sx in SIDES.items():
			add(Part("brow" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.13, 0.14, 0.09)))((sx * 0.18, 0.42, 0.67)), 0.06, const_w(Head=1), "head"))
			add(Part("eye" + s, (lambda c: lambda P: sd_sphere(P, c, 0.112))((sx * 0.195, 0.44, 0.75)), 0.03, const_w(Head=1), "eye", tau=0.01))
		# The mouth slit (carved), so the lips can part.
		add(Part("mouth", slit_sdf, 0.006, None, "mouth", op="sub"))
		# The tongue: a soft pad lying on the mouth floor, tip at the front (frogs flip it out from the front).
		tz = MOUTH_Z - SLIT_H - 0.013 + 0.004

		def tongue_w(P):
			w2 = smoothstep(0.6, 0.67, P[:, 1])
			w1 = (1 - w2) * smoothstep(0.55, 0.6, P[:, 1])
			return {"Tongue2": w2, "Tongue1": w1, "Jaw": 1 - w1 - w2}
		add(Part("tongue", lambda P: sd_ellipsoid(P, (0, 0.635, tz), (0.05, 0.075, 0.014)), 0.004, tongue_w, "tongue", tau=0.006))
		# Arms with three round-tipped fingers.
		for s, sx in SIDES.items():
			n = f"LegF{s}_"
			sh, el, wr = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1]

			def fup_w(P, sh=sh, el=el, n=n):
				t = seg_t(P, sh, el)
				wp = np.clip(1 - t / 0.5, 0, 1)
				wl = 0.5 * np.clip((t - 0.8) / 0.2, 0, 1)
				return {"Chest": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add(Part("arm" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.075, 0.05))(sh, el), 0.08, fup_w, "leg"))
			add(Part("fore" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.05, 0.038))(el, wr), 0.04,
				chain_w(el, wr, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.2), "leg"))
			hc = (sx * 0.28, 0.46, 0.024)
			add(Part("hand" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.06, 0.065, 0.026)))(hc), 0.03, const_w(**{n + "Hoof": 1}), "hand"))
			for ang in (-38, 0, 38):
				a = math.radians(ang + sx * 12)
				d = np.array([math.sin(a) * sx, math.cos(a), 0])
				tip = np.array(hc) + d * 0.1 + np.array([0, 0, -0.004])
				add(Part("finger" + s, (lambda a0, b0: lambda P: np.minimum(sd_roundcone(P, a0, b0, 0.02, 0.017), sd_sphere(P, b0, 0.026)))(tuple(hc), tuple(tip)),
					0.015, const_w(**{n + "Hoof": 1}), "hand", tau=0.01))
		# Hind legs: heavy thighs, slim shins, long feet with four webbed toes.
		for s, sx in SIDES.items():
			n = f"LegB{s}_"
			hp, kn, ak, toe = B[n + "Upper"][0], B[n + "Upper"][1], B[n + "Lower"][1], B[n + "Hoof"][1]

			def thigh_w(P, hp=hp, kn=kn, n=n):
				t = seg_t(P, hp, kn)
				wp = np.clip(1 - t / 0.45, 0, 1) * 0.8
				wl = 0.5 * np.clip((t - 0.82) / 0.18, 0, 1)
				return {"Hips": wp, n + "Upper": 1 - wp - wl, n + "Lower": wl}
			add(Part("thigh" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.14, 0.085))(hp, kn), 0.08, thigh_w, "leg"))
			add(Part("shin" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.085, 0.052))(kn, ak), 0.05,
				chain_w(kn, ak, n + "Lower", parent=n + "Upper", child=n + "Hoof", top=0.25, bottom=0.12), "leg"))
			fa = (ak[0], ak[1] + 0.02, 0.05)
			fb_ = (sx * 0.41, -0.02, 0.03)

			def foot_w(P, fa=fa, fb_=fb_, n=n):
				t = seg_t(P, fa, fb_)
				wl = smoothstep(0.15, 0.0, t) * 0.6
				return {n + "Hoof": 1 - wl, n + "Lower": wl}
			add(Part("tarsus" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.05, 0.036))(fa, fb_), 0.04, foot_w, "foot"))
			add(Part("web" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.1, 0.11, 0.02)))((sx * 0.44, 0.08, 0.02)), 0.03,
				const_w(**{n + "Hoof": 1}), "foot"))
			for ang in (-40, -14, 12, 36):
				a = math.radians(ang + sx * 10)
				d = np.array([math.sin(a) * sx, math.cos(a), 0])
				base = np.array(fb_)
				tip = base + d * 0.19 + np.array([0, 0, -0.012])
				add(Part("toe" + s, (lambda a0, b0: lambda P: np.minimum(sd_roundcone(P, a0, b0, 0.022, 0.016), sd_sphere(P, b0, 0.026)))(tuple(base), tuple(tip)),
					0.015, const_w(**{n + "Hoof": 1}), "foot", tau=0.01))
		return parts

	PROTECT_FACTOR = 1.0

	@staticmethod
	def tongue_sdf(P):
		return sd_ellipsoid(P, (0, 0.635, MOUTH_Z - SLIT_H - 0.009), (0.05, 0.075, 0.014))

	def weight_fix(self, P, W):
		"""Tongue vertices sit inside the head volume: weight them from the tongue itself."""
		m = smoothstep(0.009, 0.003, np.abs(self.tongue_sdf(P))) * (P[:, 2] < MOUTH_Z)
		w2 = smoothstep(0.6, 0.67, P[:, 1])
		w1 = (1 - w2) * smoothstep(0.55, 0.6, P[:, 1])
		tot = sum(W[b] for b in W)
		for b in W:
			W[b] = W[b] * (1 - m)
		W["Tongue2"] += m * w2 * tot
		W["Tongue1"] += m * w1 * tot
		W["Jaw"] += m * (1 - w1 - w2) * tot

	def protect(self, P):
		mouth = smoothstep(0.03, 0.0, np.abs(slit_sdf(P))) * smoothstep(0.3, 0.4, P[:, 1])
		throat = 0.7 * smoothstep(1.4, 0.8, _len((P - np.array([0, 0.48, 0.4])) / np.array([0.2, 0.18, 0.1])))
		return np.clip(np.maximum(mouth, throat), 0, 1)

	def uv_boost(self, c):
		if c[1] > 0.25 and c[2] > 0.45:
			return 1.7 if c[2] > 0.62 else 1.3  # eyes and head
		if c[2] < 0.05:
			return 1.1
		return None

	# -- paint --
	def paint(self, parts, P, N, variant):
		n = len(P)
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		nz = N[:, 2]
		up = union_parts(parts)
		D = np.stack([p.sdf(P) for p in up], 1)
		region = np.array([p.region for p in up])[np.argmin(D, 1)]
		se = lambda c, r, e=0.25: soft_ell(P, c, r, e)
		is_eye = region == "eye"
		limbs = np.isin(region, ["leg", "hand", "foot"])
		# Top / belly split: a soft wavy flank line.
		flank = z - (0.27 + 0.05 * np.sin(9 * y) + 0.12 * smoothstep(0.2, 0.5, y))
		top = smoothstep(-0.05, 0.05, flank) * smoothstep(-0.7, -0.1, nz + 0.4)
		top = np.where(limbs, smoothstep(-0.6, 0.1, nz), top)
		rng = random.Random({"Green": 3, "Brown": 5, "Tree": 7, "Spotted": 9}[variant])

		cand = np.nonzero((top > 0.6) & ~is_eye & (y < 0.4) & (region != "head"))[0]

		def blobs(count, rr, zmin=0.25):
			"""Soft round spots centred on random points of the frog's back and legs."""
			f = np.full(n, -10.0)
			for _ in range(count):
				c = P[cand[rng.randrange(len(cand))]]
				r = rng.uniform(*rr)
				f = np.maximum(f, 1 - _len((P - c) / np.array([r * 1.2, r, r])))
			return f
		if variant == "Green":
			back = rgb(110, 176, 66)
			col = mix(rgb(96, 158, 58), rgb(134, 194, 78), smoothstep(0.0, 0.9, nz))
			col = mix(col, rgb(80, 130, 52), 0.5 * smoothstep(0.02, 0.12, blobs(9, (0.05, 0.075))) * (1 - is_eye))
			belly = rgb(238, 228, 172)
			iris = rgb(226, 178, 60)
			pupil_shape = "h"
			hand_c = None
		elif variant == "Brown":
			col = mix(rgb(140, 102, 66), rgb(176, 134, 88), smoothstep(0.0, 0.9, nz))
			col = mix(col, rgb(104, 72, 48), 0.6 * smoothstep(0.02, 0.1, blobs(12, (0.05, 0.085))) * (1 - is_eye))
			belly = rgb(232, 214, 176)
			iris = rgb(200, 150, 70)
			pupil_shape = "h"
			hand_c = None
		elif variant == "Tree":
			col = mix(rgb(70, 186, 66), rgb(118, 220, 84), smoothstep(0.0, 0.9, nz))
			belly = rgb(240, 232, 186)
			iris = rgb(240, 120, 36)
			pupil_shape = "v"
			hand_c = rgb(246, 140, 46)
		else:  # Spotted (leopard frog)
			col = mix(rgb(98, 150, 58), rgb(132, 178, 74), smoothstep(0.0, 0.9, nz))
			f = blobs(22, (0.05, 0.075))
			col = mix(col, rgb(190, 204, 120), 0.45 * smoothstep(-0.3, 0.0, f) * smoothstep(0.12, 0.0, f) * (1 - is_eye))
			col = mix(col, rgb(66, 70, 38), smoothstep(0.02, 0.16, f) * (1 - is_eye))
			# Pale ridges down each side of the back.
			ridge = smoothstep(0.035, 0.0, np.abs(ax - (0.2 + 0.06 * smoothstep(0.0, -0.5, y)))) * smoothstep(-0.55, -0.35, y) * smoothstep(0.42, 0.3, y) * (z > 0.35)
			col = mix(col, rgb(206, 200, 140), 0.7 * ridge * ~limbs)
			belly = rgb(240, 236, 210)
			iris = rgb(210, 172, 70)
			pupil_shape = "h"
			hand_c = None
		col = mix(belly, col, top)
		if variant == "Tree":
			# Blue-violet flanks with cream bars (red-eyed tree frog colours, softened).
			fl = smoothstep(0.08, 0.0, np.abs(flank - 0.02)) * (region == "torso") * smoothstep(0.15, -0.1, y)
			col = mix(col, rgb(92, 104, 200), 0.85 * fl)
			bars = smoothstep(0.35, 0.8, np.sin(y * 34)) * fl
			col = mix(col, rgb(240, 226, 170), 0.8 * bars)
			col = mix(col, rgb(96, 120, 196), 0.35 * limbs * smoothstep(-0.2, -0.7, nz))
		if variant == "Brown":
			# Dark eye mask from the snout through the eye to behind the ear drum.
			for sx in (-1, 1):
				mask = se((sx * 0.25, 0.42, 0.6), (0.11, 0.2, 0.07), 0.3) * (region == "head")
				col = mix(col, rgb(84, 56, 40), 0.7 * mask)
		# Light lip line just above the mouth, darker below.
		lip = smoothstep(0.02, 0.0, np.abs(z - (MOUTH_Z + SLIT_H + 0.012))) * (region == "head") * smoothstep(0.32, 0.4, y)
		col = mix(col, mix(col, rgb(250, 246, 220), 0.6), 0.6 * lip)
		# Mouth inside (on the slit walls): dark pink, the tongue patch pinker.
		mouth = (np.abs(slit_sdf(P)) < 0.006) & (np.abs(z - MOUTH_Z) < slit_h(P) + 0.004)
		inner_d = ell2d(P, (0, 0.4), (0.2, 0.17))
		mouth_c = mix(np.tile(rgb(158, 66, 78), (n, 1)), np.tile(rgb(84, 40, 46), (n, 1)), smoothstep(0.06, 0.12, inner_d))
		col = np.where(mouth[:, None], mouth_c, col)
		tongue = (np.abs(self.tongue_sdf(P)) < 0.006) & (z < MOUTH_Z)
		col = np.where(tongue[:, None], mix(rgb(214, 98, 112), rgb(240, 140, 150), smoothstep(-0.2, 0.8, nz)), col)
		# Ear drum (tympanum) behind each eye.
		for sx in (-1, 1):
			c = surface_point(parts, (sx * 0.18, 0.3, 0.6), (sx * 1.0, -0.2, 0.15), 0.4)
			ty = se(c, (0.05, 0.055, 0.055), 0.2)
			col = mix(col, col * 0.72 + rgb(60, 40, 30) * 0.12, ty)
			col = mix(col, col * 1.15, 0.5 * se(c, (0.03, 0.035, 0.035), 0.3) * ty)
		# Nostrils.
		for sx in (-1, 1):
			col = mix(col, col * 0.45, se((sx * 0.06, 0.73, 0.62), (0.018, 0.014, 0.014), 0.4))
		# Eyes: iris over the dome, dark pupil looking out-forward, skin-coloured upper lid.
		for s, sx in SIDES.items():
			ec = np.array([sx * 0.195, 0.44, 0.75])
			q = P - ec
			qn = q / np.maximum(_len(q), 1e-9)[:, None]
			on = is_eye & (np.sign(x) == sx)
			look = np.array([sx * 0.78, 0.5, 0.36])
			look /= np.linalg.norm(look)
			cosang = qn @ look
			ic = mix(iris * 0.8, iris * 1.08, smoothstep(-0.2, 0.6, qn[:, 2]))
			ring = smoothstep(0.55, 0.7, cosang)
			ic = mix(ic * 0.9, ic, ring)
			# Pupil ellipse in the look direction's tangent plane.
			upv = np.array([0, 0, 1.0]) - look * look[2]
			upv /= np.linalg.norm(upv)
			side = np.cross(look, upv)
			pu, ps = qn @ upv, qn @ side
			if pupil_shape == "h":
				pr = np.sqrt((pu / 0.22) ** 2 + (ps / 0.42) ** 2)
			else:
				pr = np.sqrt((pu / 0.42) ** 2 + (ps / 0.2) ** 2)
			pup = smoothstep(1.1, 0.85, pr) * (cosang > 0.3)
			ic = mix(ic, rgb(20, 16, 18), pup)
			# The white of the eye: the iris is narrower front to back than the open eye, so off-white
			# corners show at the front and back of the Squint slit (the staredown always shows some
			# white); greyer up under the lid and toward the corners, a darker rim round the iris.
			ir = np.sqrt((pu / 0.92) ** 2 + (ps / 0.69) ** 2)
			scl = mix(rgb(240, 236, 226), rgb(204, 198, 188), smoothstep(-0.1, 0.5, pu))
			scl = mix(scl, rgb(190, 184, 174), smoothstep(0.7, 0.88, np.abs(ps)))
			ic = mix(ic, ic * 0.55, smoothstep(0.86, 0.98, ir))
			ic = mix(scl, ic, smoothstep(1.04, 0.97, ir) * (cosang > 0))
			hl = smoothstep(1.0, 0.6, np.sqrt(((pu - 0.32) / 0.12) ** 2 + ((ps + 0.18) / 0.12) ** 2)) * (cosang > 0.3)
			ic = mix(ic, rgb(252, 250, 240), 0.85 * hl)
			lid = smoothstep(0.62, 0.8, qn[:, 2] - 0.25 * (qn @ look))
			# The back of the dome (facing away from where the eye looks) is
			# skin, as on a real frog: bare iris there read as the eyeball
			# poking out behind the lids.
			# The lids reach only ph_max (66 deg) round from where the eye looks: skin from there on,
			# so no thin line of eye colour peeks out past the lid corners in the squint.
			lid = np.maximum(lid, smoothstep(0.52, 0.44, cosang))
			# and so is the bottom of the dome, which the lower lid hides at
			# rest and shows when it rises in the squint
			lid = np.maximum(lid, smoothstep(-0.12, -0.3, qn[:, 2]))
			ec_col = mix(ic, col, lid)
			col = np.where(on[:, None], ec_col, col)
		# Hands and feet: lighter toes, round toe pads (orange on the tree frog).
		digits = (region == "hand") | ((region == "foot") & (y > -0.06))
		pads = digits & (z < 0.05)
		tipc = hand_c if hand_c is not None else mix(belly, col, 0.4)
		if hand_c is not None:
			col = mix(col, hand_c, 0.85 * digits)
		col = mix(col, tipc, 0.4 * pads)
		# Painterly light wash and a soft sheen on the back.
		shade = 0.93 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		return np.clip(col, 0, 1)

	# -- motion --
	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":
			sx = SIDES[key[1]]
			return (sx * 0.1, -0.07) if key[0] == "B" else (sx * 0.07, 0.06)
		return 0.0, 0.0

	def air(self, clip, f, key):
		fb = key[0]
		sx = SIDES[key[1]]
		if clip == "Startle":
			k = lambda pts: spline(f, pts)
			air = k([(0, 0), (8, 0), (10, 0.7), (12, 1), (16, 1), (18, 0.4), (20, 0), (28, 0)])
			if fb == "B":
				return -sx * 0.06 * air, -0.6 * air, -0.04 * air, -150 * air
			return 0.0, 0.1 * air, -0.08 * air, -35 * air
		n = self.CLIPS["Struggle"]
		half = 12 if key in ("BR", "FL") else 0  # left and right legs kick in turn
		g = f - half
		kk = lambda pts: spline(g, pts, n)
		if fb == "B":
			dy = kk([(0, 0.05), (2, 0.15), (5, -0.55), (7, -0.5), (10, 0.0), (12, 0.05), (24, 0.05)])
			dz = kk([(0, 0.02), (2, 0.08), (5, 0.12), (7, 0.1), (10, 0.03), (12, 0.02), (24, 0.02)])
			th = kk([(0, -10), (2, -20), (5, -90), (7, -80), (10, -20), (12, -10), (24, -10)])
			return sx * kk([(0, 0), (5, 0.06), (10, 0), (24, 0)]), dy, dz, th
		dy = kk([(0, 0), (3, 0.1), (6, 0.02), (9, -0.04), (12, 0), (24, 0)])
		dz = kk([(0, 0), (3, 0.1), (6, 0.12), (9, 0.04), (12, 0), (24, 0)])
		th = kk([(0, 0), (3, -40), (6, -50), (9, -10), (12, 0), (24, 0)])
		return sx * 0.04 * dz, dy, dz, th

	def body(self, an, clip, t):
		b = {}
		if clip == "Idle":
			self.body_idle(b, t)
		elif clip in self.GAITS:
			self.body_hop(b, clip, t)
		elif clip == "Graze":
			self.body_graze(b, t)
		elif clip == "Startle":
			self.body_startle(b, t * self.CLIPS[clip])
		elif clip == "Struggle":
			self.body_struggle(b, t * self.CLIPS[clip])
		elif clip == "Exhausted":
			self.body_exhausted(b, t)
		return b

	@staticmethod
	def throat(amount, fwd=0.0):
		"""Throat sac translation: down (and a little forward) to inflate."""
		return (None, V(0, fwd, -amount))

	def body_idle(self, b, t):
		br = math.sin(TAU * t * 3)
		croak = pulse(t, 0.55, 0.09) + 0.6 * pulse(t, 0.67, 0.05)
		b["Hips"] = (Rx(0.5 * br), V(0, 0, 0.003 * br))
		b["Spine"] = (Rx(0.8 * br - 2 * croak), V(0, 0, 0.004 * br - 0.006 * croak))
		b["Chest"] = (Rx(0.6 * br - 1.5 * croak), V(0, 0, 0.003 * br))
		look = math.sin(TAU * t)
		turn = spline(t * 72, [(0, 0), (12, 0), (16, 9), (30, 9), (34, 0), (48, 0), (52, -7), (64, -7), (68, 0), (72, 0)])
		b["Neck"] = (Rz(0.4 * turn), None)
		b["Head"] = (Rz(0.6 * turn) @ Rx(1.5 * look + 3 * croak), None)
		pump = 0.5 + 0.5 * math.sin(TAU * t * 10)
		b["Throat"] = self.throat(0.012 * pump + 0.075 * croak, 0.03 * croak)
		b["Jaw"] = (Rx(0.6 * croak), None)

	def body_hop(self, b, clip, t):
		g = self.GAITS[clip]
		K = lambda pts: loop_keys(t, pts)
		tl = g["duty"]["B"]  # hind lift-off
		tf = g["phase"]["FL"]  # arms touch down
		big = {"Walk": 0.0, "Run": 0.55, "Flee": 1.0}[clip]
		D = g["v"] * self.CLIPS[clip] / kit.FPS
		# World-frame body travel over the cycle (0 at the hind touch-down, D one cycle later):
		# settle forward a little, sit, push (legs extend), fly, land on the arms.
		ts = tl * 0.45
		X = [(0.0, 0.0), (0.08, 0.04 * D), (ts, 0.06 * D), (tl, 0.3 * D), (tf, 0.3 * D + 0.7 * D * (tf - tl) / (1 - tl))]
		surge = K([(a, xv - D * a) for a, xv in X])
		hz = {"Walk": 0.16, "Run": 0.28, "Flee": 0.42}[clip]
		air = 1 - tl
		rise = K([(0.0, -0.04 - 0.02 * big), (0.08, -0.03), (ts, -0.02 - 0.01 * big), (tl * 0.85, 0.06 + 0.04 * big), (tl + air * 0.4, hz),
			(tl + air * 0.6, hz * 0.95), (tf, 0.04), (0.97, -0.03)])
		pa = {"Walk": 14, "Run": 22, "Flee": 28}[clip]
		pitch = K([(0.0, -4), (0.08, -2), (ts, -6 - 4 * big), (tl * 0.9, pa), (tl + air * 0.35, pa * 0.6), (tl + air * 0.7, -pa * 0.25), (tf, -pa * 0.35), (0.97, -6)])
		b["Hips"] = (Rx(pitch), V(0, surge, rise))
		stretch = K([(0.0, -0.02), (ts, -0.03), (tl, 0.04 + 0.04 * big), (tl + air * 0.5, 0.05 + 0.04 * big), (tf, 0.0), (0.97, -0.03)])
		curl = K([(0.0, 3), (ts, 5), (tl, -6 - 6 * big), (tl + air * 0.5, -4 - 6 * big), (tf, 2), (0.97, 5)])
		b["Spine"] = (Rx(curl), V(0, stretch * 0.5, 0))
		b["Chest"] = (Rx(curl * 0.6), V(0, stretch * 0.5, 0))
		b["Head"] = (Rx(-0.5 * pitch + K([(0.0, 3), (tl, -4), (tf, 4)])), None)
		b["Throat"] = self.throat(0.01 + 0.01 * math.sin(TAU * t * 2))
		b["Jaw"] = (Rx(0.0), None)

	def body_graze(self, b, t):
		n = self.CLIPS["Graze"]
		f = t * n
		k = lambda pts: spline(f, pts, n)
		# Watch the fly (head tracks it), crouch, SNAP, gulp; again quicker at f 76.
		track = k([(0, 0), (10, -6), (22, 8), (30, 4), (36, 0), (48, 0), (58, -10), (66, 6), (74, 0), (90, 0)])
		crouch = k([(0, 0), (30, 0), (36, 1), (40, 1.2), (42, 0.5), (48, 0), (70, 0), (74, 1), (77, 0.4), (82, 0), (96, 0)])
		snap = k([(0, 0), (39.5, 0), (41, 1), (42.5, 1), (44.5, 0), (75.5, 0), (76.8, 0.85), (78, 0.85), (80, 0), (96, 0)])
		gulp = k([(0, 0), (44, 0), (47, 1), (52, 0.4), (56, 0), (80, 0), (83, 0.8), (87, 0), (96, 0)])
		b["Hips"] = (Rx(-3 * crouch), V(0, 0.01 * crouch, -0.02 * crouch))
		b["Spine"] = (Rx(2 * crouch - 3 * gulp), None)
		b["Chest"] = (Rx(3 * crouch), V(0, 0.015 * crouch, 0))
		b["Neck"] = (Rz(0.4 * track) @ Rx(4 * crouch + 6 * snap), None)
		b["Head"] = (Rz(0.6 * track) @ Rx(6 * snap - 6 * gulp + 2 * crouch), V(0, 0.02 * snap, 0))
		b["Jaw"] = (Rx(-32 * snap - 2 * gulp), None)
		b["Tongue1"] = (Rx(10 * snap), V(0, 0.13 * snap, 0.03 * snap))
		b["Tongue2"] = (Rx(16 * snap), V(0, 0.34 * snap, 0.1 * snap))
		pump = 0.5 + 0.5 * math.sin(TAU * t * 12)
		b["Throat"] = self.throat(0.012 * pump + 0.035 * gulp - 0.01 * snap, 0.01 * gulp)

	def body_startle(self, b, f):
		k = lambda pts: spline(f, pts)
		rise = k([(0, 0), (2, -0.02), (6, -0.035), (8, -0.03), (10, 0.3), (12, 0.62), (14, 0.74), (16, 0.66), (18, 0.32), (19.5, 0.02), (21, -0.06),
			(23, 0.01), (25, -0.01), (28, 0)])
		pitch = k([(0, 0), (2, -3), (7, -5), (10, 18), (13, 8), (16, -4), (19, -10), (21, -6), (24, 2), (28, 0)])
		twist = k([(0, 0), (10, 0), (13, 8), (16, -6), (19, 0), (28, 0)])
		b["Hips"] = (Ry(twist) @ Rx(pitch), V(0, k([(0, 0), (8, -0.03), (14, 0.06), (21, 0.02), (28, 0)]), rise))
		arch = k([(0, 0), (6, 4), (11, -8), (15, -6), (19, 4), (22, -2), (28, 0)])
		b["Spine"] = (Rx(arch), V(0, k([(0, 0), (8, -0.02), (12, 0.05), (18, 0.03), (21, -0.02), (28, 0)]), 0))
		b["Chest"] = (Rx(arch * 0.6), None)
		b["Head"] = (Rx(k([(0, 0), (2, 6), (8, -4), (11, -10), (15, 4), (19, 8), (22, -3), (28, 0)])), None)
		b["Jaw"] = (Rx(k([(0, 0), (9, 0), (12, -14), (16, -8), (19, 0), (28, 0)])), None)
		b["Throat"] = self.throat(k([(0, 0.01), (2, 0.05), (6, 0.03), (12, -0.01), (20, 0.02), (24, 0.04), (28, 0.01)]))

	def body_struggle(self, b, f):
		n = self.CLIPS["Struggle"]
		k = lambda pts: spline(f, pts, n)
		roll = k([(0, 0), (5, 9), (10, 2), (12, 0), (17, -9), (22, -2)])
		yaw = k([(0, 0), (5, -10), (10, -3), (12, 0), (17, 10), (22, 3)])
		pitch = k([(0, 0), (3, 6), (6, -4), (9, 3), (12, 0), (15, 6), (18, -4), (21, 3)])
		b["Hips"] = (Rz(yaw) @ Ry(roll) @ Rx(pitch), V(0, 0, k([(0, 0.0), (5, 0.06), (9, 0.02), (12, 0.0), (17, 0.06), (21, 0.02)])))
		b["Spine"] = (Rz(-0.6 * yaw) @ Rx(k([(0, 0), (5, -8), (9, 4), (12, 0), (17, -8), (21, 4)])), None)
		b["Chest"] = (Rz(-0.4 * yaw) @ Ry(-0.5 * roll), None)
		b["Head"] = (Rz(k([(0, 0), (4, 14), (9, -6), (12, 0), (16, -14), (21, 6)])) @ Rx(k([(0, 4), (5, 12), (10, 0), (17, 12), (22, 0)])), None)
		b["Jaw"] = (Rx(k([(0, -10), (4, -22), (8, -8), (12, -12), (16, -24), (20, -8)])), None)
		b["Throat"] = self.throat(0.03 + 0.02 * math.sin(TAU * f / n * 4))

	def body_exhausted(self, b, t):
		th = TAU * t * 6
		br = math.sin(th) + 0.3 * math.sin(2 * th)
		shift = math.sin(TAU * t)
		b["Hips"] = (Ry(1.5 * shift) @ Rx(3 + 0.8 * br), V(0, 0, -0.07 + 0.008 * br))
		b["Spine"] = (Rx(-3 + 2.2 * br), V(0, 0, 0.014 * br))
		b["Chest"] = (Rx(-6 + 1.6 * br), V(0, 0.01, -0.035 + 0.01 * br))
		b["Neck"] = (Rx(-6), None)
		b["Head"] = (Rz(4 * math.sin(TAU * t - 1.0)) @ Rx(-10 + 2 * math.sin(th - 1.0)), None)
		b["Jaw"] = (Rx(-4 - 3 * (0.5 + 0.5 * math.sin(th - 0.5))), None)
		pump = 0.5 + 0.5 * math.sin(TAU * t * 18)
		b["Throat"] = self.throat(0.02 + 0.03 * pump * (0.6 + 0.4 * math.sin(th)))

	def extra_checks(self, arm, ob, co_rest, errors):
		# Graze: the tongue must leave the mouth (tip well in front of the snout) at the snap.
		import bpy
		gi = {g.name: g.index for g in ob.vertex_groups}
		tip = [v.index for v in ob.data.vertices for g in v.groups if g.group == gi.get("Tongue2") and g.weight > 0.5]
		if not tip:
			errors.append("Graze: no tongue vertices (Tongue2)")
			return
		assign(arm, find_action("Graze"))
		bpy.context.scene.frame_set(0)
		y0 = eval_verts(ob)[:, 1].max()
		bpy.context.scene.frame_set(42)
		co = eval_verts(ob)
		reach = co[tip, 1].max() - y0
		print(f"Graze: tongue tip {reach:+.2f} studs past the snout at the snap ({len(tip)} tongue vertices)")
		if reach < 0.15:
			errors.append(f"Graze: tongue does not leave the mouth ({reach:.2f})")


SP = Frog()

if __name__ == "__main__":
	kit.run(SP)
