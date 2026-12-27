"""Farmerville vulture generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/vulture.py                  # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/vulture.py --sheet=all      # previews (lineup, scale, action, motion)
    /tmp/bvenv/bin/python assets/blender/vulture.py --sheet=squint   # and the eyelids

Follows assets/blender/ANIMAL_SPEC.md (bird armature); the shared pipeline is in bird_common.py. A hunched vulture,
3.1 studs to the top of the head: big folded wings whose long feathers reach past the short tail, feathered
trousers, a fluffy ruff, a bare crooked neck and a bald head with a heavy hooked beak.

Variants (colour only): Brown (pale ruff, pink head), White (black flight feathers, golden face), Black (red head)
and Red (rusty breast, slate wings, blue-grey face).

Clips are those of bird_common.py: a slow hunched strut, a flapping run, tearing at food on the ground, a
wing-beating jump, a thrashing struggle and a drooping, panting rest, plus Squint for the eyelids.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bird_common as bc  # noqa: E402
from skin_detail import cells, fbm, feathers, folds, fur, hollow  # noqa: E402
from bird_common import (Part, SIDES, Rx, Ry, Rz, chain_w, const_w, mix, paint_eyes, pulse, rgb, rot_x, rot_z, sd_ellipsoid,  # noqa: E402
	sd_roundcone, sd_sphere, smax, smin, smoothstep, soft_ell)

LX = 0.31
WING_GAP = 0.045  # between a folded wing and the body: wider than two voxels, or they fuse
DY, DZ = 0.1, -0.18  # the head and the top of the neck sit this much forward and down: a hunched look

COATS = {
	"Brown": dict(body=rgb(134, 98, 70), edge=rgb(178, 136, 96), wing=rgb(116, 82, 60), wedge=rgb(190, 150, 108), flight=rgb(62, 48, 46), ruff=rgb(246, 230, 204),
		skin=rgb(238, 166, 150), face=rgb(222, 128, 122), beak=rgb(150, 148, 156), tip=rgb(66, 62, 72), leg=rgb(196, 176, 164), iris=rgb(150, 86, 40)),
	"White": dict(body=rgb(248, 242, 230), edge=rgb(226, 212, 190), wing=rgb(244, 236, 222), wedge=rgb(216, 200, 178), flight=rgb(56, 52, 60), ruff=rgb(255, 252, 244),
		skin=rgb(250, 206, 96), face=rgb(248, 176, 60), beak=rgb(120, 114, 124), tip=rgb(58, 54, 64), leg=rgb(242, 188, 150), iris=rgb(190, 70, 40)),
	"Black": dict(body=rgb(58, 54, 64), edge=rgb(86, 82, 98), wing=rgb(50, 47, 57), wedge=rgb(90, 88, 108), flight=rgb(36, 33, 41), ruff=rgb(78, 74, 88),
		skin=rgb(214, 74, 70), face=rgb(186, 52, 56), beak=rgb(246, 234, 208), tip=rgb(226, 200, 164), leg=rgb(222, 196, 180), iris=rgb(236, 176, 70)),
	"Red": dict(body=rgb(222, 128, 66), edge=rgb(244, 168, 96), wing=rgb(92, 90, 110), wedge=rgb(146, 146, 168), flight=rgb(58, 56, 72), ruff=rgb(252, 206, 146),
		skin=rgb(150, 170, 200), face=rgb(112, 134, 172), beak=rgb(92, 92, 104), tip=rgb(48, 46, 56), leg=rgb(184, 178, 190), iris=rgb(250, 196, 70)),
}


class Vulture(bc.Bird):
	SPECIES = "Vulture"
	VARIANTS = ["Brown", "White", "Black", "Red"]
	VOXEL = 0.022
	TARGET_TRIS = 3050  # leaves room for the eye sockets (spec: at most 4,500)
	LO = (-1.1, -1.95, -0.03)
	HI = (1.1, 1.75, 3.45)
	CLIPS = {"Idle": 72, "Walk": 28, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.78, lift=0.2, curl=50)
	RUN = dict(duty=0.40, exc=1.1, lift=0.32, curl=65)
	FLEE = dict(duty=0.34, exc=1.35, lift=0.38, curl=75)
	SIZE = ((1.1, 1.8), (2.7, 3.6), (2.95, 3.3))
	TRIS = (1500, 4500)
	BEAK_TIP = (0, 1.5 + DY, 2.86 + DZ)
	EYE_R = 0.058
	SQUINT_VARIANTS = ("Brown", "Black")
	LIDS = dict(cover=-0.1, low=0.68)  # squint slit through the pupil centre: upper lid stops just above it, lower lid just below
	PREVIEW_K = 1.9
	ACTION_VARIANT = "Brown"
	A = dict(bc.Bird.A)
	A.update(bob=0.35, bob_hold=0.5, waddle=5.0, waddle_yaw=3.5, sway=0.04, hop=0.85, scratch=False, peck_y=1.05, peck_pitch=-58.0, peck_z=0.06,
		graze_pitch=-40.0, graze_drop=0.28, neck_walk=(0.05, -0.08), tail_up=0.5,
		run_head=(0.18, -0.24, -12.0), flee_head=(0.34, -0.46, -18.0))

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.25, 1.7), (0, 0.12, 1.82), "Root"),
			"Spine": ((0, 0.12, 1.82), (0, 0.36, 1.94), "Hips"),
			"Chest": ((0, 0.36, 1.94), (0, 0.54, 2.06), "Spine"),
			"Neck": ((0, 0.5, 2.12), (0, 0.84, 2.42), "Chest"),
			"Neck2": ((0, 0.84, 2.42), (0, 0.92 + DY, 3.0 + DZ), "Neck"),
			"Head": ((0, 0.92 + DY, 3.0 + DZ), (0, 1.3 + DY, 3.08 + DZ), "Neck2"),
			"Jaw": ((0, 1.1 + DY, 3.0 + DZ), (0, 1.4 + DY, 2.94 + DZ), "Head"),
			"Tail1": ((0, -0.86, 1.62), (0, -1.2, 1.42), "Hips"),
			"Tail2": ((0, -1.2, 1.42), (0, -1.6, 1.2), "Tail1"),
		}
		for s, sx in SIDES.items():
			B[f"Wing{s}_Upper"] = ((sx * 0.5, 0.38, 2.12), (sx * 0.6, -0.25, 1.92), "Chest")
			B[f"Wing{s}_Lower"] = ((sx * 0.6, -0.25, 1.92), (sx * 0.42, -1.2, 1.45), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.28, -0.18, 1.64), (x, 0.14, 1.32), "Hips")
			B[f"Leg{s}_Lower"] = ((x, 0.14, 1.32), (x, -0.22, 0.72), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, -0.22, 0.72), (x, 0.03, 0.085), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, 0.03, 0.085), (x, 0.46, 0.06), f"Leg{s}_Foot")
		return B

	def torso_sdf(self, P):
		d = sd_ellipsoid(P, (0, -0.12, 1.86), (0.54, 0.86, 0.55), rot_x(20))
		d = smin(d, sd_ellipsoid(P, (0, 0.34, 1.96), (0.48, 0.42, 0.52)), 0.25)
		d = smin(d, sd_ellipsoid(P, (0, -0.1, 1.46), (0.42, 0.5, 0.28)), 0.2)
		return d

	def near_wings_sdf(self, P):
		"""The body with the thighs and the tail: all that a folded wing lies against."""
		d = self.torso_sdf(P)
		for sx in SIDES.values():
			d = smin(d, sd_ellipsoid(P, (sx * LX, -0.02, 1.26), (0.22, 0.3, 0.32)), 0.12)
		for i in range(-2, 3):
			d = smin(d, self.tail_feather_sdf(P, i), 0.04 if i > -2 else 0.08)
		return d

	def tail_feather_sdf(self, P, i):
		a = 8 * i
		c = (0.27 * math.sin(math.radians(a)) * 1.7, -1.16 + 0.03 * abs(i), 1.44)
		return sd_ellipsoid(P, c, (0.105, 0.52, 0.05), rot_z(a) @ rot_x(30))

	def build_parts(self):
		B = self.bone_table()
		parts = []

		def add(name, sdf, k, w, region, **kw):
			parts.append(Part(name, sdf, k, w, region, **kw))

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((-0.05 - y) / 0.6, 0, 1)
			wc = np.clip((y - 0.15) / 0.35, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add("torso", self.torso_sdf, 0, torso_w, "body")
		# The bare neck and the head.
		npts = [(0, 0.46, 2.06), (0, 0.84, 2.42), (0, 0.92 + DY, 3.0 + DZ), (0, 1.02 + DY, 3.08 + DZ)]
		nw = chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.3, start="Chest")
		add("neck", lambda P: smin(sd_roundcone(P, npts[0], npts[1], 0.22, 0.165), sd_roundcone(P, npts[1], npts[2], 0.165, 0.135), 0.08), 0.1, nw, "neck")
		H = const_w(Head=1)
		up = lambda sdf: lambda P: sdf(P - np.array([0, DY, DZ]))  # head parts are drawn before that shift
		# A flat, narrow skull with a brow, and a deep hooked beak half as long as the head.
		add("head", up(lambda P: sd_ellipsoid(P, (0, 1.05, 3.105), (0.172, 0.235, 0.178), rot_x(-8))), 0.08, H, "head")
		for sx in SIDES.values():
			add("brow", up((lambda sx: lambda P: sd_roundcone(P, (sx * 0.066, 0.96, 3.238), (sx * 0.046, 1.18, 3.224), 0.030, 0.024))(sx)), 0.04, H, "head")
		add("cere", up(lambda P: sd_roundcone(P, (0, 1.17, 3.1), (0, 1.31, 3.095), 0.118, 0.096)), 0.04, H, "cere")
		add("beak", up(lambda P: smin(sd_roundcone(P, (0, 1.31, 3.085), (0, 1.47, 3.05), 0.098, 0.074), sd_roundcone(P, (0, 1.475, 3.045), (0, 1.52, 2.86), 0.07, 0.016), 0.03)), 0.02, H, "beak")
		add("jaw", up(lambda P: sd_roundcone(P, (0, 1.14, 3.0), (0, 1.41, 2.965), 0.072, 0.034)), 0.02, const_w(Jaw=1), "beak", tau=0.012)
		# The ruff: a ring of soft tufts lying over the shoulders.
		for ring, (n, R, r, L, y0, z0) in enumerate(((9, 0.24, 0.125, 0.2, 0.6, 2.36), (9, 0.3, 0.14, 0.24, 0.5, 2.24))):
			for i in range(n):
				a = math.tau * (i + 0.5 * ring) / n + math.pi / 2
				c, s = math.cos(a), math.sin(a)
				p = (R * c, y0 + 0.86 * R * s, z0 - 0.42 * R * s)
				q = (p[0] + L * c, p[1] + 0.8 * L * s - 0.04, p[2] - 0.12 - 0.36 * L * s)
				add(f"ruff{ring}{i}", (lambda p, q, r: lambda P: sd_roundcone(P, p, q, r, r * 0.5))(p, q, r), 0.05,
					lambda P: {"Chest": np.full(len(P), 0.75), "Neck": np.full(len(P), 0.25)}, "ruff")
		# Wings: a plate hinged along its top, and long flight feathers.
		for s, sx in SIDES.items():
			wa, wb, wc = B[f"Wing{s}_Upper"][0], B[f"Wing{s}_Lower"][0], B[f"Wing{s}_Lower"][1]
			slope = lambda P: P[:, 2] - 0.36 * (P[:, 1] + 0.1)

			def wing_sdf(P, sx=sx):
				# The gap goes round the thighs and the tail too: where a wing is joined to them it
				# tears open in strips with holes between them when it spreads.
				gap = WING_GAP * smoothstep(2.12, 1.98, slope(P))
				th = 0.09
				shell = np.abs(self.near_wings_sdf(P) - gap - th / 2) - th / 2
				return smax(shell, bc.wing_patch(P, (sx * 0.5, -0.16, 1.82), (0.36, 0.72, 0.4), 20), 0.05)
			wwt = chain_w([wa, wb, wc], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

			def wing_w(P, wwt=wwt):
				W = wwt(P)
				hinge = smoothstep(2.0, 2.12, slope(P)) * smoothstep(-0.75, -0.45, P[:, 1])
				for k in W:
					W[k] = W[k] * (1 - hinge)
				W["Chest"] = W.get("Chest", 0) + hinge
				return W
			add("wing" + s, wing_sdf, 0.02, wing_w, "wing", tau=0.012)
			for i in range(4):
				a = (sx * (0.6 - 0.01 * i), -0.42 - 0.03 * i, 1.86 - 0.1 * i)
				b = (sx * (0.53 - 0.01 * i), -1.6 + 0.15 * i, 1.32 - 0.07 * i)
				m = tuple((u + v) / 2 for u, v in zip(a, b))
				d = np.subtract(b, a)
				L = float(np.linalg.norm(d))
				Y = d / L
				X = np.cross(Y, (0, 0, 1.0))
				X /= np.linalg.norm(X)
				R = np.stack([X, Y, np.cross(X, Y)], 1)
				add(f"flight{s}{i}", (lambda m, L, R: lambda P: sd_ellipsoid(P, m, (0.05, L * 0.56, 0.115), R))(m, L, R), 0.025,
					const_w(**{f"Wing{s}_Lower": 1}), "flight", tau=0.012)
		# A short wedge of a tail.

		def tail_w(P):
			t1, t2 = smoothstep(-0.75, -0.95, P[:, 1]), smoothstep(-1.1, -1.35, P[:, 1])
			return {"Hips": 1 - t1, "Tail1": t1 * (1 - t2), "Tail2": t1 * t2}
		for i in range(-2, 3):
			add(f"tail{i}", (lambda i: lambda P: self.tail_feather_sdf(P, i))(i), 0.04 if i > -2 else 0.08, tail_w, "tail", tau=0.015)
		# Legs in feathered trousers.
		for s, sx in SIDES.items():
			x = sx * LX
			lo, ft, toe = (f"Leg{s}_{n}" for n in ("Lower", "Foot", "Toe"))
			knee, ank, ball = (x, 0.02, 1.2), (x, -0.22, 0.72), (x, 0.03, 0.085)
			add("thigh" + s, (lambda x: lambda P: sd_ellipsoid(P, (x, -0.02, 1.26), (0.22, 0.3, 0.32)))(x), 0.12, const_w(**{lo: 0.6, "Hips": 0.4}), "body")
			add("drum" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.17, 0.095))(knee, ank), 0.08, chain_w([knee, ank, ball], [lo, ft], blend=0.25), "body")
			add("shank" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.078, 0.066))(ank, ball), 0.03, chain_w([knee, ank, ball], [lo, ft], blend=0.25), "leg")
			add("pad" + s, (lambda b: lambda P: sd_sphere(P, (b[0], b[1], 0.075), 0.085))(ball), 0.03, const_w(**{ft: 0.6, toe: 0.4}), "leg")
			for tip, r0, r1 in (((x, 0.46, 0.05), 0.062, 0.04), ((x + 0.23, 0.33, 0.05), 0.056, 0.038), ((x - 0.23, 0.33, 0.05), 0.056, 0.038)):
				add("toe" + s, (lambda tip, r0, r1, x: lambda P: sd_roundcone(P, (x, 0.03, 0.062), tip, r0, r1))(tip, r0, r1, x), 0.025,
					chain_w([(x, 0.03, 0.06), tip], [toe], blend=0.3, start=ft), "leg", tau=0.012)
			add("hallux" + s, (lambda x: lambda P: sd_roundcone(P, (x, 0.02, 0.06), (x, -0.2, 0.045), 0.052, 0.036))(x), 0.02, const_w(**{toe: 1}), "leg", tau=0.012)
		return parts

	def eye_probes(self):
		return {s: ((sx * 0.02, 1.1 + DY, 3.1 + DZ), (sx * 1.0, 0.25, 0.02)) for s, sx in SIDES.items()}

	def is_face(self, c):
		return c[1] > 0.88 and c[2] > 2.55

	def extra_pose(self, an, clip, b, h, t, f):
		if clip == "Idle":
			# Hunches, then shrugs its wings.
			sink = pulse(t, 0.35, 0.2)
			h["dz"] -= 0.12 * sink
			h["dy"] -= 0.05 * sink
			shrug = pulse(t, 0.84, 0.07)
			for s, sx in SIDES.items():
				R0, v0 = b.get(f"Wing{s}_Upper", (Rx(0), None))
				b[f"Wing{s}_Upper"] = (Ry(-sx * 14 * shrug) @ R0, v0)
			b["Tail1"] = (Rz(6 * math.sin(math.tau * 3 * t) * shrug) @ b.get("Tail1", (Rx(0), None))[0], None)
		elif clip == "Graze":
			h["hyaw"] += 7 * math.sin(math.tau * 4 * t)  # tears from side to side

	def paint(self, parts, P, N, variant, fp):
		C = COATS[variant]
		n = len(P)
		x, y, z = P.T
		nz = N[:, 2]
		hy, hz = y - DY, z - DZ
		D = np.stack([p.sdf(P) for p in parts], 1)
		D[:, [p.region == "wing" for p in parts]] -= 0.06  # the simplified mesh dips towards the body under the wing
		region = np.array([p.region for p in parts])[np.argmin(D, 1)]
		is_ = lambda *r: np.isin(region, r)
		tile = lambda c: np.tile(c, (n, 1))
		# Layered feathers running back over the body and wings: a pale fringe, a fine shaft, a shadow on the row below.
		wing = is_("wing")
		around = np.arctan2(x, z - 1.55) * 0.58
		t, across, pick, under = feathers(-y - 0.4 * z + 9, around + 9, np.where(wing, 0.15, 0.115), np.where(wing, 0.155, 0.12))
		fringe = smoothstep(0.62, 0.95, np.hypot(across, np.clip(t - 0.45, 0, 1) * 1.8))
		shaft = smoothstep(0.1, 0.03, np.abs(across)) * smoothstep(1.0, 0.8, t)
		lay = lambda base, edge, a: mix(mix(tile(base) * (0.9 + 0.2 * pick)[:, None], edge, a * fringe), base * 0.72, 0.35 * shaft + 0.55 * under)
		col = lay(C["body"], C["edge"], 0.5)
		down = np.maximum(smoothstep(1.62, 1.42, z), smoothstep(0.45, 0.7, y) * smoothstep(2.1, 1.8, z)) * is_("body")
		fluff = fur(P, N, (0, -0.3, -1.0), 14, 0.2)
		col = mix(col, mix(tile(C["body"]), C["edge"], 0.45) * (0.86 + 0.28 * fluff)[:, None], down)
		w = lay(C["wing"], C["wedge"], 0.6)
		w = mix(w, C["flight"] * (0.9 + 0.2 * pick)[:, None], smoothstep(-0.55, -0.75, y))
		col = np.where(wing[:, None], w, col)
		barb = fur(P, N, (0, -1.0, -0.45), 15, 0.4, 3)
		fl = mix(tile(C["flight"]) * (0.82 + 0.34 * barb)[:, None], C["wedge"], 0.25 * smoothstep(-0.95, -0.6, y))
		col = np.where(is_("flight", "tail")[:, None], fl, col)
		out = np.stack([x, 0.7 * (y - 0.55), -0.5 + 0 * z], 1)
		col = np.where(is_("ruff")[:, None], C["ruff"] * (0.74 + 0.34 * fur(P, N, out, 15, 0.22, 6))[:, None], col)
		# Bare skin: folds round the neck, thin down on the crown.
		skin = is_("neck", "head", "cere")
		sk = mix(tile(C["skin"]), C["face"], 0.65 * is_("neck") * folds(P, (0, 0.25, 1.0), 9))
		sk = sk * (0.92 + 0.16 * fbm(P, 9, 2))[:, None]
		sk = mix(sk, C["face"], 0.7 * is_("head") * smoothstep(1.0, 1.15, hy))
		sk = mix(sk, C["ruff"], 0.35 * is_("head") * smoothstep(0.3, 0.9, nz) * smoothstep(1.15, 1.0, hy))
		sk = mix(sk, C["face"], is_("cere"))
		col = np.where(skin[:, None], sk, col)
		r = 0.16
		open_ = smoothstep(0.1, 0.8, hollow(lambda Q: bc.full_sdf(parts, Q), P, N, r))
		open_ = np.where(wing, np.maximum(open_, 0.9), open_)  # flat triangles dip under the wing's surface: no false creases
		col = col * ((0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)) * (0.74 + 0.26 * open_))[:, None]
		beak = is_("beak")
		col = np.where(beak[:, None], mix(tile(C["beak"]), C["tip"], smoothstep(1.36, 1.5, hy)), col)
		for sx in SIDES.values():
			col = mix(col, C["face"] * 0.4, soft_ell(P, (sx * 0.085, 1.3 + DY, 3.14 + DZ), (0.03, 0.045, 0.022), 0.3) * is_("cere", "beak"))
		col = mix(col, C["tip"] * 0.6, 0.7 * beak * smoothstep(0.016, 0.006, np.abs(hz - (3.02 - 0.12 * (hy - 1.2)))) * (hy < 1.42))
		leg = is_("leg")
		border, tone = cells(P, 15, 4)  # scaly legs
		lc = tile(C["leg"]) * (0.84 + 0.1 * tone + 0.14 * smoothstep(0.02, 0.14, border))[:, None]
		lc = mix(lc, C["flight"], 0.85 * smoothstep(0.36, 0.43, np.hypot((np.abs(x) - LX) * 1.35, y - 0.03)))
		col = np.where(leg[:, None], lc, col)
		return paint_eyes(P, col, fp, (0.041, 0.041, 0.043), C["face"] * 0.45, ring=1.4, iris=C["iris"])


if __name__ == "__main__":
	bc.run(Vulture)
