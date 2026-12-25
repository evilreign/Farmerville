"""Farmerville turkey generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/turkey.py                  # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/turkey.py --sheet=all      # previews (lineup, scale, action, motion)

Follows assets/blender/ANIMAL_SPEC.md (bird armature); the shared pipeline is
in bird_common.py. A tom turkey in display, 2.8 studs to the top of the head
(a Roblox player is 5.2), about 2.1 long beak to fan, the fan about 2 wide.

Anatomy: big round body with a deep breast, a hair-like beard hanging from
the breast, long legs with spurred shanks and long toes, a feathered neck
base and a bare upper neck, a small head with a fleshy snood draping over
the hooked beak, a dewlap wattle and caruncles on the throat, folded wing
plates that open, and a fully fanned tail of 13 round-tipped feathers
(Tail1 tilts the whole fan, Tail2 the outer half: it shivers in Idle).

Variants (colour only): Bronze (bronze-copper scallops, barred wings, chestnut
fan with dark bars and buff tips), White, Black (Black Spanish: green-black
sheen), Slate (ash blue-grey with darker flecks). All have the red / blue-white
head, red snood and wattle, black beard and pink legs.

Clips (24 fps, first frame == last frame, in place):
    Idle      72  breathing, look-arounds, a gobble (head thrust, beak open, snood
                  and wattle swinging) and a rattling fan shiver
    Walk      24  strutting walk with a head-bob and a slow body sway
    Run       14  wings half out, fan tipped back, body pitched forward
    Graze     96  two bursts of pecks, head cocks, a look around and two foot rakes
    Startle   30  (1.25 s, NOT looped) flinch with a gobble, crouch, wing-flapping jump
                  about 0.7 studs up with the legs tucked, land, squash, ruffle
    Flee      12  flat-out flapping run: wings spread and beating, fan streaming back
    Struggle  24  wings thrashing out of step, kicking hops, head thrashing, fan shaking
    Exhausted 72  crouched, wings drooping, fan lowered, head low, panting beak open
    Squint    48  (2 s, NOT looped) only the eyelids: they ease shut over frames 0-30 into a
                  menacing slanted glare, then hold (the chase stand-off close-up)

Ground speeds (studs per second at normal playback; printed by the run):
    Walk 1.00, Run 3.86, Flee 6.47   (Walk 24 f, 0.62 stud excursion, duty 0.62;
    Run 14 f, 0.90, duty 0.40; Flee 12 f, 1.10, duty 0.34). Planted toes slip < 0.008 studs/frame.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bird_common as bc  # noqa: E402
from bird_common import (Part, SIDES, Rx, Ry, Rz, chain_w, const_w, mix, pulse, rgb, rot_x, scallops, sd_ellipsoid,  # noqa: E402
	sd_roundcone, sd_sphere, smax, smin, smoothstep, soft_ell, paint_eyes, _len)

LX = 0.27
FAN_C = np.array([0.0, -0.86, 1.64])  # fan pivot
FAN_R = 1.1
FAN_TILT = 12.0  # degrees the fan leans back from vertical
FAN_N = 13


def fan_axes():
	up = np.array([0.0, -math.sin(math.radians(FAN_TILT)), math.cos(math.radians(FAN_TILT))])
	X = np.array([1.0, 0.0, 0.0])
	nrm = np.cross(X, up)
	return X, up, nrm


def fan_coords(P):
	"""(radius, angle from the fan's vertical, distance from the fan plane)."""
	X, up, nrm = fan_axes()
	q = P - FAN_C
	u = q @ X
	v = q @ up
	return np.sqrt(u * u + v * v), np.arctan2(u, v), q @ nrm


class Turkey(bc.Bird):
	SPECIES = "Turkey"
	VARIANTS = ["Bronze", "White", "Black", "Slate"]
	VOXEL = 0.019
	TARGET_TRIS = 3000  # leaves room for the eye sockets (spec: at most 4,500)
	LO = (-1.25, -1.15, -0.03)
	HI = (1.25, 1.15, 2.88)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.62, lift=0.18, curl=50)
	RUN = dict(duty=0.40, exc=0.90, lift=0.28, curl=65)
	FLEE = dict(duty=0.34, exc=1.10, lift=0.32, curl=75)
	SIZE = ((1.7, 2.4), (1.8, 2.5), (2.7, 2.92))
	TRIS = (1500, 4500)
	BEAK_TIP = (0, 1.0, 2.54)
	EYE_R = 0.0364  # painted eye incl. its coloured ring (the lids cover this)
	SQUINT_VARIANTS = ("White", "Black")
	LIDS = dict(cover=-0.1, low=0.68)  # squint slit through the pupil centre: upper lid stops just above it, lower lid just below

	def lid_base(self, variant):
		# Red on red reads as no eye at all: a turkey-blue lid stands out against the red face and the dark eye.
		return rgb(96, 124, 182)
	PREVIEW_K = 1.55
	ACTION_VARIANT = "Bronze"
	A = dict(bc.Bird.A)
	A.update(bob=0.6, bob_hold=0.55, waddle=3.0, waddle_yaw=2.5, hop=0.72, scratch=True, peck_y=0.72, peck_pitch=-60.0, peck_z=0.05,
		graze_pitch=-28.0, graze_drop=0.1, neck_walk=(0.04, -0.03), tail_up=0.45,
		run_head=(0.16, -0.2, -12.0), flee_head=(0.32, -0.46, -18.0))

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.2, 1.42), (0, 0.12, 1.5), "Root"),
			"Spine": ((0, 0.12, 1.5), (0, 0.32, 1.55), "Hips"),
			"Chest": ((0, 0.32, 1.55), (0, 0.48, 1.6), "Spine"),
			"Neck": ((0, 0.42, 1.62), (0, 0.48, 2.1), "Chest"),
			"Neck2": ((0, 0.48, 2.1), (0, 0.66, 2.5), "Neck"),
			"Head": ((0, 0.66, 2.5), (0, 0.9, 2.58), "Neck2"),
			"Jaw": ((0, 0.84, 2.56), (0, 0.97, 2.53), "Head"),
			"Tail1": ((0, -0.84, 1.6), (0, -0.92, 1.95), "Hips"),
			"Tail2": ((0, -0.92, 1.95), (0, -1.04, 2.45), "Tail1"),
		}
		for s, sx in SIDES.items():
			B[f"Wing{s}_Upper"] = ((sx * 0.46, 0.28, 1.74), (sx * 0.53, -0.2, 1.62), "Chest")
			B[f"Wing{s}_Lower"] = ((sx * 0.53, -0.2, 1.62), (sx * 0.45, -0.72, 1.48), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.25, -0.15, 1.38), (x, 0.12, 1.12), "Hips")
			B[f"Leg{s}_Lower"] = ((x, 0.12, 1.12), (x, -0.2, 0.62), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, -0.2, 0.62), (x, 0.02, 0.07), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, 0.02, 0.07), (x, 0.38, 0.05), f"Leg{s}_Foot")
		return B

	def torso_sdf(self, P):
		d = sd_ellipsoid(P, (0, -0.1, 1.56), (0.52, 0.72, 0.5), rot_x(-6))
		d = smin(d, sd_ellipsoid(P, (0, 0.32, 1.5), (0.47, 0.42, 0.5)), 0.25)
		d = smin(d, sd_ellipsoid(P, (0, -0.55, 1.72), (0.42, 0.4, 0.4)), 0.22)
		d = smin(d, sd_ellipsoid(P, (0, -0.1, 1.18), (0.4, 0.48, 0.24)), 0.2)
		return d

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = parts.append

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((-0.05 - y) / 0.5, 0, 1)
			wc = np.clip((y - 0.15) / 0.3, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add(Part("torso", self.torso_sdf, 0, torso_w, "body"))
		add(Part("beard", lambda P: sd_roundcone(P, (0, 0.74, 1.62), (0, 0.8, 1.3), 0.06, 0.045), 0.04, const_w(Chest=1), "beard"))
		# Neck: feathered base, bare upper neck.
		npts = [(0, 0.36, 1.58), (0, 0.5, 2.1), (0, 0.66, 2.5), (0, 0.74, 2.6)]
		nw = chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.3, start="Chest")
		add(Part("neckbase", lambda P: sd_roundcone(P, npts[0], (0, 0.47, 2.0), 0.3, 0.15), 0.18, nw, "body"))
		add(Part("neck", lambda P: smin(sd_roundcone(P, (0, 0.44, 1.86), npts[1], 0.16, 0.12), sd_roundcone(P, npts[1], npts[2], 0.12, 0.1), 0.06),
			0.08, nw, "neck"))
		add(Part("head", lambda P: sd_ellipsoid(P, (0, 0.74, 2.6), (0.12, 0.17, 0.14)), 0.07, const_w(Head=1), "head"))
		add(Part("beak", lambda P: smin(sd_roundcone(P, (0, 0.85, 2.61), (0, 0.95, 2.585), 0.05, 0.03),
			sd_roundcone(P, (0, 0.95, 2.585), (0, 1.0, 2.54), 0.03, 0.012), 0.02), 0.03, const_w(Head=1), "beak"))
		add(Part("jaw", lambda P: sd_roundcone(P, (0, 0.85, 2.56), (0, 0.96, 2.535), 0.034, 0.012), 0.02, const_w(Jaw=1), "beak", tau=0.012))
		# Snood: from the forehead, draping over the beak.
		add(Part("snood", lambda P: sd_capsule(P, [(0, 0.82, 2.72), (0, 0.9, 2.7), (0, 0.97, 2.62), (0, 1.0, 2.5)], [0.034, 0.034, 0.036, 0.042]),
			0.03, const_w(Head=1), "snood"))
		# Wattle (dewlap) and caruncles on the throat.
		add(Part("wattle", lambda P: sd_ellipsoid(P, (0, 0.72, 2.38), (0.05, 0.09, 0.17), rot_x(18)), 0.05,
			lambda P: {"Head": smoothstep(2.25, 2.5, P[:, 2]), "Neck2": 1 - smoothstep(2.25, 2.5, P[:, 2])}, "wattle"))
		for (cy, cz, r) in ((0.66, 2.32, 0.045), (0.6, 2.2, 0.04), (0.56, 2.08, 0.035)):
			for sx in (-1, 1):
				add(Part("car", (lambda c, r: lambda P: sd_sphere(P, c, r))((sx * 0.07, cy, cz), r), 0.03,
					chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.3), "wattle"))
		# Wings.
		for s, sx in SIDES.items():
			wa, wb, wc = B[f"Wing{s}_Upper"][0], B[f"Wing{s}_Lower"][0], B[f"Wing{s}_Lower"][1]

			def wing_sdf(P, sx=sx):
				T = self.torso_sdf(P)
				zl = P[:, 2] - 0.08 * (P[:, 1] + 0.1)
				gap = 0.036 * smoothstep(1.73, 1.62, zl)
				th = 0.07
				shell = np.abs(T - gap - th / 2) - th / 2
				patch = bc.wing_patch(P, (sx * 0.46, -0.14, 1.48), (0.32, 0.5, 0.27), -8)
				return smax(shell, patch, 0.05)
			wwt = chain_w([wa, wb, wc], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

			def wing_w(P, wwt=wwt):
				W = wwt(P)
				hinge = smoothstep(1.64, 1.74, P[:, 2] - 0.08 * (P[:, 1] + 0.1))
				for k in W:
					W[k] = W[k] * (1 - hinge)
				W["Chest"] = W.get("Chest", 0) + hinge
				return W
			add(Part("wing" + s, wing_sdf, 0.02, wing_w, "wing", tau=0.012))
		# Fanned tail: 13 round-tipped feathers in a tilted plane, plus coverts.
		X, up, nrm = fan_axes()

		def fan_sdf(P):
			d = None
			for i in range(FAN_N):
				a = math.radians(-84 + 168 * i / (FAN_N - 1))
				dr = math.sin(a) * X + math.cos(a) * up
				ac = math.cos(a) * X - math.sin(a) * up
				R = np.stack([ac, nrm, dr], 1)  # local x, y, z -> world (columns)
				c = FAN_C + dr * FAN_R * 0.56
				v = sd_ellipsoid(P, c, (0.175, 0.05, FAN_R * 0.47), R)
				d = v if d is None else smin(d, v, 0.04)
			return d

		def fan_w(P):
			r, _, _ = fan_coords(P)
			t2 = smoothstep(0.35, 0.65, r / FAN_R)
			t1 = smoothstep(0.0, 0.2, r / FAN_R)
			return {"Hips": 1 - t1, "Tail1": t1 * (1 - t2), "Tail2": t1 * t2}
		add(Part("fan", fan_sdf, 0.06, fan_w, "fan", tau=0.015))
		add(Part("coverts", lambda P: sd_ellipsoid(P, (0, -0.84, 1.7), (0.34, 0.16, 0.3), rot_x(FAN_TILT)), 0.12,
			lambda P: {"Hips": np.full(len(P), 0.6), "Tail1": np.full(len(P), 0.4)}, "body"))
		# Legs.
		for s, sx in SIDES.items():
			x = sx * LX
			lo, ft, toe = (f"Leg{s}_{n}" for n in ("Lower", "Foot", "Toe"))
			knee_lo = (x, 0.0, 0.98)
			ank = (x, -0.2, 0.62)
			ball = (x, 0.02, 0.07)
			add(Part("thigh" + s, (lambda x: lambda P: sd_ellipsoid(P, (x * 0.95, -0.02, 1.08), (0.17, 0.24, 0.22)))(x), 0.12,
				const_w(**{lo: 0.6, "Hips": 0.4}), "body"))
			add(Part("drum" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.1, 0.06))(knee_lo, ank), 0.06,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "drum"))
			add(Part("shank" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.058, 0.05))(ank, ball), 0.03,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "leg"))
			add(Part("spur" + s, (lambda x: lambda P: sd_roundcone(P, (x, -0.09, 0.36), (x, -0.16, 0.33), 0.03, 0.012))(x), 0.02,
				const_w(**{ft: 1}), "leg"))
			add(Part("pad" + s, (lambda b: lambda P: sd_sphere(P, (b[0], b[1], 0.06), 0.068))(ball), 0.03, const_w(**{ft: 0.6, toe: 0.4}), "leg"))
			toes = [((x, 0.39, 0.042), 0.05, 0.034), ((x + 0.2, 0.27, 0.042), 0.046, 0.032), ((x - 0.2, 0.27, 0.042), 0.046, 0.032)]
			for tip, r0, r1 in toes:
				add(Part("toe" + s, (lambda tip, r0, r1: lambda P: sd_roundcone(P, (x, 0.02, 0.05), tip, r0, r1))(tip, r0, r1), 0.025,
					chain_w([(x, 0.02, 0.05), tip], [toe], blend=0.3, start=ft), "leg", tau=0.012))
			add(Part("hallux" + s, (lambda x: lambda P: sd_roundcone(P, (x, 0.02, 0.05), (x, -0.16, 0.04), 0.042, 0.03))(x), 0.02,
				const_w(**{toe: 1}), "leg", tau=0.012))
		return parts

	def eye_probes(self):
		return {s: ((sx * 0.02, 0.78, 2.63), (sx * 1.0, 0.25, 0.1)) for s, sx in SIDES.items()}

	def is_face(self, c):
		return c[1] > 0.55 and c[2] > 2.25

	def extra_pose(self, an, clip, b, h, t, f):
		"""Turkey flair: gobble and fan rattle in Idle, the fan tipped back when running."""
		if clip == "Idle":
			g = pulse(t, 0.42, 0.06)
			gob = math.sin(2 * math.pi * f / 2.5) * g
			h["dy"] += 0.08 * g
			h["dz"] -= 0.05 * g
			h["pitch"] += 14 * g
			h["jaw"] -= 22 * g
			h["hyaw"] += 10 * gob
			h["roll"] += 8 * gob
			sh = pulse(t, 0.86, 0.06)
			b["Tail1"] = (Rx(-4 * sh) @ b.get("Tail1", (Rx(0), None))[0], None)
			b["Tail2"] = (Rz(5 * math.sin(2 * math.pi * f / 1.6) * sh) @ Rx(-6 * sh), None)
			b["Spine"] = (Ry(1.5 * math.sin(2 * math.pi * f / 1.6) * sh), None)
		elif clip in ("Run", "Flee"):
			b["Tail1"] = (Rx(22 if clip == "Run" else 34) @ b["Tail1"][0], None)
		elif clip == "Exhausted":
			b["Tail1"] = (Rx(30) @ b["Tail1"][0], None)
		elif clip == "Struggle":
			b["Tail2"] = (Rz(8 * math.sin(2 * math.pi * f / 4.0)) @ b["Tail2"][0], None)

	def paint(self, parts, P, N, variant, fp):
		n = len(P)
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		nz = N[:, 2]
		D = np.stack([p.sdf(P) for p in parts], 1)
		names = np.array([p.region for p in parts])
		region = names[np.argmin(D, 1)]
		wing = region == "wing"
		fan = region == "fan"
		neck = region == "neck"
		head = region == "head"
		legs = region == "leg"
		fleshy = np.isin(region, ["snood", "wattle"])
		body = np.isin(region, ["body", "drum"])
		side = np.abs(N[:, 0]) > np.abs(nz)
		e1, _ = scallops(y, z, 0.12, 0.085)
		e2, _ = scallops(y, x + 2.0, 0.12, 0.085)
		edge = np.where(side, e1, e2)
		r, ang, _ = fan_coords(P)
		rr = r / FAN_R
		# Feather separations in the fan.
		fi = (ang + math.radians(84)) / math.radians(168) * (FAN_N - 1)
		bars = 0.5 + 0.5 * np.cos(rr * 2 * math.pi * 7.5)
		prim = wing & (y < -0.4)
		if variant == "Bronze":
			col = np.tile(rgb(92, 66, 48), (n, 1))
			col = mix(col, rgb(176, 122, 70), 0.6 * edge * body)
			col = mix(col, rgb(40, 32, 30), 0.45 * smoothstep(0.2, 0.0, np.abs(edge - 0.5)) * 0.0 + 0.25 * (1 - edge) * body * smoothstep(0.3, 0.9, nz + 0.4))
			col = mix(col, rgb(124, 132, 92), 0.18 * smoothstep(0.5, 0.95, nz) * body)
			cov = wing & (y >= -0.4)
			col = np.where(cov[:, None], mix(rgb(110, 78, 52), rgb(184, 132, 80), 0.6 * e1), col)
			pbar = 0.5 + 0.5 * np.cos((y + 0.4) * 2 * math.pi * 5.5 + (z - 1.4) * 8)
			col = np.where(prim[:, None], mix(rgb(54, 46, 44), rgb(236, 230, 218), smoothstep(0.45, 0.65, pbar)), col)
			fanc = mix(rgb(120, 78, 48), rgb(74, 50, 36), 0.6 * smoothstep(0.5, 0.75, bars))
			fanc = mix(fanc, rgb(36, 30, 30), smoothstep(0.8, 0.84, rr) * smoothstep(0.9, 0.86, rr))
			fanc = mix(fanc, rgb(226, 196, 146), smoothstep(0.88, 0.92, rr))
			beard_c, leg_c = rgb(40, 34, 32), rgb(214, 150, 140)
		elif variant == "White":
			col = np.tile(rgb(246, 244, 238), (n, 1))
			col = mix(col, rgb(224, 220, 210), 0.35 * edge * (body | wing))
			col = mix(col, rgb(255, 255, 250), 0.4 * smoothstep(0.3, 0.9, nz))
			fanc = mix(rgb(248, 246, 240), rgb(228, 224, 214), 0.4 * smoothstep(0.55, 0.8, bars) * smoothstep(0.85, 0.5, rr))
			beard_c, leg_c = rgb(70, 64, 60), rgb(232, 172, 160)
		elif variant == "Black":
			col = np.tile(rgb(40, 40, 46), (n, 1))
			col = mix(col, rgb(56, 92, 78), 0.4 * smoothstep(0.2, 0.95, nz) * (body | wing))
			col = mix(col, rgb(70, 78, 84), 0.35 * edge * (body | wing))
			fanc = mix(rgb(40, 40, 46), rgb(58, 74, 70), 0.4 * smoothstep(0.5, 0.8, bars))
			fanc = mix(fanc, rgb(96, 78, 62), 0.6 * smoothstep(0.9, 0.94, rr))
			beard_c, leg_c = rgb(30, 28, 30), rgb(170, 126, 122)
		else:  # Slate
			col = np.tile(rgb(126, 134, 152), (n, 1))
			col = mix(col, rgb(88, 94, 112), 0.5 * (1 - edge) * smoothstep(0.55, 0.9, 0.5 + 0.5 * np.cos(y * 26) * np.cos(z * 26 + x * 20)) * (body | wing))
			col = mix(col, rgb(166, 174, 190), 0.45 * edge * (body | wing))
			fanc = mix(rgb(128, 136, 154), rgb(90, 96, 114), 0.5 * smoothstep(0.55, 0.8, bars))
			fanc = mix(fanc, rgb(196, 200, 210), smoothstep(0.88, 0.93, rr))
			beard_c, leg_c = rgb(44, 42, 46), rgb(220, 160, 150)
		col = np.where(fan[:, None], fanc, col)
		# Fan feather separations: a soft darker line between neighbouring feathers.
		fsep = smoothstep(0.38, 0.5, np.abs((fi % 1.0) - 0.5)) * fan * smoothstep(0.3, 0.5, rr)
		col = mix(col, col * 0.72, 0.6 * fsep)
		# Painterly light wash.
		shade = 0.93 + 0.09 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Bare head and upper neck: red skin, blue-white face and crown.
		skin = (head | neck) & (z > 2.08)
		red = rgb(206, 64, 62)
		blue = rgb(176, 198, 228)
		col = np.where(skin[:, None], red, col)
		col = mix(col, red * 0.9, (neck & (z > 1.98) & (z <= 2.08)) * 0.6)
		for s in SIDES:
			c = fp["eye" + s]
			face = soft_ell(P, c + np.array([0, 0.0, 0.01]), (0.06, 0.055, 0.045), 0.3) * head
			col = mix(col, blue, 0.9 * face)
		crown = soft_ell(P, (0, 0.72, 2.74), (0.07, 0.1, 0.04), 0.35) * head
		col = mix(col, rgb(214, 222, 240), 0.7 * crown)
		col = np.where(fleshy[:, None], mix(rgb(200, 54, 56), rgb(232, 96, 90), 0.5 * smoothstep(0.0, 0.8, nz)), col)
		col = np.where((region == "beard")[:, None], beard_c * (0.9 + 0.2 * (0.5 + 0.5 * np.sin(x * 160)))[:, None], col)
		beak = region == "beak"
		col = np.where(beak[:, None], mix(rgb(226, 206, 176), rgb(170, 146, 120), smoothstep(0.9, 1.0, y)), col)
		# Legs: pink, scaled.
		ring = 0.5 + 0.5 * np.cos((z - 0.05) * 80)
		col = np.where(legs[:, None], leg_c * (0.9 + 0.1 * ring)[:, None], col)
		dr = region == "drum"
		col = np.where(dr[:, None], mix(col, leg_c, smoothstep(0.72, 0.62, z)), col)
		col = paint_eyes(P, col, fp, (0.026, 0.026, 0.028), rgb(80, 56, 40), ring=1.4)
		return col


def sd_capsule(P, pts, r):
	return bc.sd_capsule_path(P, pts, r)


if __name__ == "__main__":
	bc.run(Turkey)
