"""Farmerville chicken generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/chicken.py                  # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/chicken.py --sheet=all      # previews (lineup, scale, action, motion)
    /tmp/bvenv/bin/python assets/blender/chicken.py --diag --no-export

Follows assets/blender/ANIMAL_SPEC.md (bird armature); the shared pipeline is
in bird_common.py. A plump hen, 1.8 studs to the top of the comb (a Roblox
player is 5.2), about 1.35 long nose to tail, facing +Y.

Anatomy: round body tilted up to the rump, fluffy breast and thigh fluff,
hackled neck, small round head with a single serrated comb, two wattles,
red face and earlobes, a short curved beak (lower half on Jaw), folded
wing plates that open, an upright fan of tail feathers, yellow scaly shanks
and four toes (three forward on LegX_Toe, the hind toe on LegX_Foot).

Variants (colour only): White (Leghorn-ish, white earlobes), Brown (red-brown
with golden hackles and a dark tail), Black (Australorp: soft black with a
green-blue sheen, slate legs), Speckled (Speckled Sussex: mahogany with white
speckles and dark bars).

Clips (24 fps, first frame == last frame, in place):
    Idle      72  breathing, jerky look-arounds with head cocks, tail flick, wing rouse
    Walk      24  head-bob (the head holds still in the world, then thrusts), body sway
    Run       14  wings half out, body pitched forward, running with a short float
    Graze     96  two bursts of quick pecks at the ground with head cocks between,
                  a look around and two backward rakes of the left foot
    Startle   30  (1.25 s, NOT looped) flinch with a squawk, crouch, big wing-flapping
                  jump about 0.6 studs up with the legs tucked, land, squash, ruffle
    Flee      11  flat-out flapping run: wings fully spread and beating, beak open
    Struggle  24  wings thrashing out of step, frantic hops with kicking feet,
                  head thrashing, squawking
    Exhausted 72  crouched, wings drooping, head low, panting with the beak open
    Squint    48  (2 s, NOT looped) only the eyelids: they ease shut over frames 0-30 into a
                  menacing slanted glare, then hold (the chase stand-off close-up)

Ground speeds (studs per second at normal playback; printed by the run):
    Walk 0.68, Run 2.70, Flee 5.01   (Walk 24 f, 0.42 stud excursion, duty 0.62;
    Run 14 f, 0.63, duty 0.40; Flee 11 f, 0.78, duty 0.34). Planted toes slip < 0.006 studs/frame.
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bird_common as bc  # noqa: E402
from bird_common import (Part, SIDES, chain_w, const_w, mix, rgb, rot_x, scallops, sd_ellipsoid,  # noqa: E402
	sd_roundcone, sd_sphere, smax, smin, smoothstep, soft_ell, paint_eyes, _len)

LX = 0.17  # leg x


class Chicken(bc.Bird):
	SPECIES = "Chicken"
	VARIANTS = ["White", "Brown", "Black", "Speckled"]
	VOXEL = 0.0125
	TARGET_TRIS = 2300
	LO = (-0.45, -0.75, -0.03)
	HI = (0.45, 0.75, 1.88)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.42, lift=0.11, curl=55)
	RUN = dict(duty=0.40, exc=0.63, lift=0.17, curl=70)
	FLEE = dict(duty=0.34, exc=0.78, lift=0.2, curl=80)
	SIZE = ((0.5, 1.0), (1.15, 1.6), (1.72, 1.9))
	TRIS = (1200, 4000)  # spec: up to 4,500; the eye sockets add some round the eyes
	BEAK_TIP = (0, 0.66, 1.53)
	HEADC = (0, 0.42, 1.585)
	EYE_R = 0.0416  # painted eye incl. its coloured ring (the lids cover this)
	SQUINT_VARIANTS = ("White", "Black")
	LIDS = dict(cover=-0.1, low=0.68)  # squint slit through the pupil centre: upper lid stops just above it, lower lid just below

	def __init_subclass__(cls, **kw):
		super().__init_subclass__(**kw)
		if "LIDS" not in cls.__dict__:
			cls.LIDS = None  # subclasses (race_chickens.py) keep the kit's squint unless they set their own

	PREVIEW_K = 1.0
	A = dict(bc.Bird.A)
	A.update(bob=0.75, bob_hold=0.6, waddle=3.0, waddle_yaw=3.0, hop=0.62, scratch=True, peck_y=0.46,
		graze_pitch=-30.0, graze_drop=0.12, neck_walk=(0.03, -0.02))

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.12, 0.9), (0, 0.08, 0.95), "Root"),
			"Spine": ((0, 0.08, 0.95), (0, 0.2, 0.98), "Hips"),
			"Chest": ((0, 0.2, 0.98), (0, 0.3, 1.02), "Spine"),
			"Neck": ((0, 0.2, 1.0), (0, 0.25, 1.3), "Chest"),
			"Neck2": ((0, 0.25, 1.3), (0, 0.35, 1.5), "Neck"),
			"Head": ((0, 0.35, 1.5), (0, 0.55, 1.56), "Neck2"),
			"Jaw": ((0, 0.5, 1.52), (0, 0.62, 1.51), "Head"),
			"Tail1": ((0, -0.4, 1.1), (0, -0.52, 1.3), "Hips"),
			"Tail2": ((0, -0.52, 1.3), (0, -0.58, 1.55), "Tail1"),
		}
		for s, sx in SIDES.items():
			B[f"Wing{s}_Upper"] = ((sx * 0.29, 0.14, 1.11), (sx * 0.33, -0.12, 1.04), "Chest")
			B[f"Wing{s}_Lower"] = ((sx * 0.33, -0.12, 1.04), (sx * 0.29, -0.44, 0.98), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.15, -0.1, 0.88), (x, 0.07, 0.71), "Hips")
			B[f"Leg{s}_Lower"] = ((x, 0.07, 0.71), (x, -0.13, 0.37), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, -0.13, 0.37), (x, 0.0, 0.045), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, 0.0, 0.045), (x, 0.21, 0.03), f"Leg{s}_Foot")
		return B

	def torso_sdf(self, P):
		d = sd_ellipsoid(P, (0, -0.05, 0.95), (0.31, 0.45, 0.33), rot_x(-8))
		d = smin(d, sd_ellipsoid(P, (0, 0.19, 0.93), (0.28, 0.27, 0.31)), 0.16)
		d = smin(d, sd_ellipsoid(P, (0, -0.33, 1.07), (0.24, 0.26, 0.23)), 0.16)
		d = smin(d, sd_ellipsoid(P, (0, -0.1, 0.76), (0.25, 0.3, 0.19)), 0.14)
		return d

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = parts.append

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((0.0 - y) / 0.35, 0, 1)
			wc = np.clip((y - 0.08) / 0.2, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add(Part("torso", self.torso_sdf, 0, torso_w, "body"))
		# Neck with fluffy hackles, blending into the head.
		npts = [(0, 0.17, 0.98), (0, 0.29, 1.3), (0, 0.38, 1.52), (0, 0.44, 1.58)]
		nw = chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.3, start="Chest")
		add(Part("neck", lambda P: smin(sd_roundcone(P, npts[0], npts[1], 0.19, 0.12), sd_roundcone(P, npts[1], npts[2], 0.12, 0.1), 0.06),
			0.1, nw, "neck"))
		# Head, beak, comb, wattles.
		add(Part("head", lambda P: sd_ellipsoid(P, (0, 0.42, 1.585), (0.115, 0.14, 0.125)), 0.07, const_w(Head=1), "head"))
		add(Part("beak", lambda P: smin(sd_roundcone(P, (0, 0.52, 1.578), (0, 0.6, 1.565), 0.05, 0.03),
			sd_roundcone(P, (0, 0.6, 1.565), (0, 0.66, 1.53), 0.03, 0.01), 0.02), 0.03, const_w(Head=1), "beak"))
		add(Part("jaw", lambda P: sd_roundcone(P, (0, 0.52, 1.535), (0, 0.62, 1.517), 0.032, 0.01), 0.02, const_w(Jaw=1), "beak", tau=0.01))
		comb = [((0, 0.505, 1.7), (0.028, 0.045, 0.06)), ((0, 0.45, 1.745), (0.03, 0.045, 0.07)), ((0, 0.39, 1.765), (0.03, 0.045, 0.07)),
			((0, 0.33, 1.74), (0.028, 0.045, 0.065)), ((0, 0.275, 1.69), (0.025, 0.05, 0.05))]

		def comb_sdf(P):
			d = sd_ellipsoid(P, (0, 0.4, 1.69), (0.028, 0.14, 0.05))
			for c, r in comb:
				d = smin(d, sd_ellipsoid(P, c, r), 0.025)
			return d
		add(Part("comb", comb_sdf, 0.03, const_w(Head=1), "comb"))
		for s, sx in SIDES.items():
			add(Part("wattle" + s, (lambda sx: lambda P: sd_ellipsoid(P, (sx * 0.03, 0.535, 1.45), (0.03, 0.035, 0.065)))(sx), 0.03,
				const_w(Jaw=0.3, Head=0.7), "wattle"))
		# Folded wings: curved plates following the body with a gap, fused along the top.
		for s, sx in SIDES.items():
			wa, wb, wc = B[f"Wing{s}_Upper"][0], B[f"Wing{s}_Lower"][0], B[f"Wing{s}_Lower"][1]

			def wing_sdf(P, sx=sx):
				T = self.torso_sdf(P)
				zl = P[:, 2] - 0.06 * (P[:, 1] + 0.1)  # top edge rises toward the front
				gap = 0.024 * smoothstep(1.085, 1.02, zl)
				th = 0.045
				shell = np.abs(T - gap - th / 2) - th / 2
				patch = bc.wing_patch(P, (sx * 0.3, -0.1, 0.97), (0.2, 0.32, 0.165), -10)
				return smax(shell, patch, 0.03)
			wwt = chain_w([wa, wb, wc], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

			def wing_w(P, wwt=wwt):
				W = wwt(P)
				hinge = smoothstep(1.04, 1.1, P[:, 2] - 0.06 * (P[:, 1] + 0.1))
				for k in W:
					W[k] = W[k] * (1 - hinge)
				W["Chest"] = W.get("Chest", 0) + hinge
				return W
			add(Part("wing" + s, wing_sdf, 0.012, wing_w, "wing", tau=0.008))
		# Tail: an upright fan of feathers.
		tw = chain_w([(0, -0.36, 1.0), (0, -0.4, 1.1), (0, -0.52, 1.3), (0, -0.58, 1.55)], ["Hips", "Tail1", "Tail2"], blend=0.35)

		def tail_sdf(P):
			d = sd_ellipsoid(P, (0, -0.46, 1.2), (0.09, 0.13, 0.17), rot_x(15))
			d = smin(d, sd_ellipsoid(P, (0, -0.52, 1.3), (0.05, 0.1, 0.22), rot_x(28)), 0.05)
			for sx in (-1, 1):
				d = smin(d, sd_ellipsoid(P, (sx * 0.045, -0.5, 1.28), (0.035, 0.1, 0.2), rot_x(22) @ bc.rot_y(sx * 12)), 0.04)
			d = smin(d, sd_ellipsoid(P, (0, -0.61, 1.36), (0.035, 0.09, 0.2), rot_x(48)), 0.04)
			return d
		add(Part("tail", tail_sdf, 0.08, tw, "tail"))
		# Legs.
		for s, sx in SIDES.items():
			x = sx * LX
			up, lo, ft, toe = (f"Leg{s}_{n}" for n in ("Upper", "Lower", "Foot", "Toe"))
			add(Part("thigh" + s, (lambda x: lambda P: sd_ellipsoid(P, (x * 0.95, -0.02, 0.67), (0.11, 0.14, 0.15)))(x), 0.08,
				const_w(**{lo: 0.6, "Hips": 0.4}), "body"))
			knee_lo = (x, -0.03, 0.6)
			ank = (x, -0.13, 0.37)
			ball = (x, 0.0, 0.045)
			add(Part("drum" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.065, 0.042))(knee_lo, ank), 0.05,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "drum"))
			add(Part("shank" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.04, 0.036))(ank, ball), 0.02,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "leg"))
			add(Part("pad" + s, (lambda b: lambda P: sd_sphere(P, (b[0], b[1], 0.04), 0.045))(ball), 0.02, const_w(**{ft: 0.6, toe: 0.4}), "leg"))
			toes = [((x, 0.215, 0.026), 0.032, 0.022), ((x + 0.11, 0.15, 0.026), 0.03, 0.02), ((x - 0.11, 0.15, 0.026), 0.03, 0.02)]
			for tip, r0, r1 in toes:
				add(Part("toe" + s, (lambda tip, r0, r1: lambda P: sd_roundcone(P, (x, 0.0, 0.03), tip, r0, r1))(tip, r0, r1), 0.015,
					chain_w([(x, 0.0, 0.03), tip], [toe], blend=0.3, start=ft), "leg", tau=0.01))
			add(Part("hallux" + s, (lambda x: lambda P: sd_roundcone(P, (x, 0.0, 0.03), (x, -0.1, 0.024), 0.028, 0.019))(x), 0.015,
				const_w(**{toe: 1}), "leg", tau=0.01))
		return parts

	def eye_probes(self):
		return {s: ((sx * 0.02, 0.45, 1.6), (sx * 1.0, 0.28, 0.12)) for s, sx in SIDES.items()}

	def is_face(self, c):
		return c[1] > 0.3 and c[2] > 1.4

	def paint(self, parts, P, N, variant, fp):
		n = len(P)
		x, y, z = P[:, 0], P[:, 1], P[:, 2]
		ax = np.abs(x)
		nz = N[:, 2]
		D = np.stack([p.sdf(P) for p in parts], 1)
		names = np.array([p.region for p in parts])
		region = names[np.argmin(D, 1)]
		wing = region == "wing"
		tail = region == "tail"
		neck = region == "neck"
		legs = np.isin(region, ["leg"])
		head = region == "head"
		# Coat colours.
		if variant == "White":
			base, light, deep = rgb(246, 242, 230), rgb(255, 253, 246), rgb(222, 214, 196)
			hackle, tailc, edge = rgb(250, 246, 236), rgb(236, 230, 214), rgb(214, 206, 188)
			beakc, legc, lobe = rgb(240, 200, 100), rgb(242, 200, 92), rgb(246, 242, 232)
		elif variant == "Brown":
			base, light, deep = rgb(170, 88, 48), rgb(204, 120, 62), rgb(128, 62, 36)
			hackle, tailc, edge = rgb(206, 128, 58), rgb(64, 48, 52), rgb(120, 56, 32)
			beakc, legc, lobe = rgb(238, 188, 100), rgb(236, 194, 96), rgb(214, 70, 60)
		elif variant == "Black":
			base, light, deep = rgb(50, 52, 62), rgb(72, 80, 92), rgb(36, 36, 44)
			hackle, tailc, edge = rgb(62, 74, 80), rgb(42, 50, 58), rgb(80, 98, 102)
			beakc, legc, lobe = rgb(84, 80, 84), rgb(92, 92, 104), rgb(214, 70, 60)
		else:  # Speckled
			base, light, deep = rgb(150, 72, 40), rgb(176, 92, 52), rgb(112, 52, 32)
			hackle, tailc, edge = rgb(160, 80, 44), rgb(60, 46, 46), rgb(56, 40, 40)
			beakc, legc, lobe = rgb(236, 210, 170), rgb(238, 214, 186), rgb(214, 70, 60)
		col = np.tile(base, (n, 1))
		# Soft wash: light on top / breast, deeper under the belly and the rump.
		col = mix(col, light, 0.55 * smoothstep(0.1, 0.9, nz) * smoothstep(0.7, 1.1, z))
		col = mix(col, deep, 0.45 * smoothstep(0.0, -0.8, nz))
		col = mix(col, light, 0.35 * smoothstep(0.05, 0.35, y) * (region == "body"))
		# Hackles: long flowing feathers on the neck, a lighter mane.
		hk = (neck | (head & (y < 0.38))) * 1.0
		strokes = 0.5 + 0.5 * np.sin(np.arctan2(x, y - 0.3) * 14 + z * 6)
		hk = hk * smoothstep(1.12, 1.4, z)
		col = mix(col, hackle, hk * (0.55 + 0.25 * strokes))
		col = mix(col, mix(hackle, base, 0.5), (region == "body") * smoothstep(1.2, 1.05, z) * smoothstep(0.1, 0.25, y) * 0.0)
		# Wings: scalloped coverts, darker flight feathers at the back.
		e, bdy = scallops(y * 1.0, z, 0.075, 0.06)
		col = np.where(wing[:, None], mix(col, edge, 0.5 * e), col)
		prim = wing & (y < -0.24)
		col = np.where(prim[:, None], mix(col, mix(base, edge, 0.6), 0.6 * smoothstep(-0.24, -0.34, y)), col)
		pstripe = 0.5 + 0.5 * np.cos((z - 0.95) * 70)
		col = np.where(prim[:, None], mix(col, edge * 0.9, 0.3 * pstripe * smoothstep(-0.28, -0.38, y)), col)
		under = wing & (np.abs(N[:, 0]) > 0.2) & (N[:, 0] * np.sign(x) < -0.2)
		col = np.where(under[:, None], mix(col, light, 0.4), col)
		# Tail.
		tf = 0.5 + 0.5 * np.cos(np.arctan2(y + 0.45, z - 1.1) * 26)
		col = np.where(tail[:, None], mix(tailc, tailc * 1.25, 0.25 * tf + 0.25 * smoothstep(1.2, 1.5, z)), col)
		if variant == "Black":
			col = np.where(tail[:, None], mix(col, rgb(72, 110, 104), 0.35 * smoothstep(0.2, 0.9, N[:, 1] * -1 + nz)), col)
			col = mix(col, rgb(70, 96, 104), 0.25 * smoothstep(0.3, 0.95, nz) * (wing | neck))
		if variant == "Brown":
			col = np.where(tail[:, None], mix(col, rgb(88, 108, 86), 0.25 * smoothstep(1.25, 1.5, z)), col)
			col = np.where(prim[:, None], mix(col, rgb(70, 50, 44), 0.45), col)
		if variant == "Speckled":
			# White tips with a dark bar above: a regular lattice of soft speckles.
			lat = np.cos(np.pi * 2 * x / 0.105) * np.cos(np.pi * 2 * (y + 0.5 * x) / 0.105) * np.cos(np.pi * 2 * z / 0.105)
			sp = smoothstep(0.55, 0.8, lat) * (~np.isin(region, ["leg", "comb", "wattle", "beak", "head"]))
			bar = smoothstep(0.35, 0.55, np.cos(np.pi * 2 * x / 0.105) * np.cos(np.pi * 2 * (y + 0.5 * x) / 0.105) * np.cos(np.pi * 2 * (z - 0.016) / 0.105))
			col = mix(col, rgb(48, 34, 32), 0.6 * bar * (1 - sp) * (~np.isin(region, ["leg", "comb", "wattle", "beak", "head"])))
			col = mix(col, rgb(250, 246, 236), sp)
			col = np.where(tail[:, None], mix(col, rgb(240, 236, 226), 0.6 * smoothstep(1.45, 1.6, z)), col)
		# Head: red bare face around the eye, earlobes, comb, wattles, beak.
		red, red_hi = rgb(214, 62, 54), rgb(240, 98, 84)
		for s in SIDES:
			c = fp["eye" + s]
			face = soft_ell(P, c + np.array([0, -0.005, -0.012]), (0.07, 0.07, 0.065), 0.25) * head
			col = mix(col, rgb(222, 92, 78), 0.9 * face)
			lb = soft_ell(P, c + np.array([0.0, -0.07, -0.06]), (0.035, 0.03, 0.035), 0.3) * head
			col = mix(col, lobe, lb)
		comb = np.isin(region, ["comb", "wattle"])
		col = np.where(comb[:, None], mix(red, red_hi, smoothstep(0.0, 0.8, nz) * 0.6), col)
		beak = region == "beak"
		col = np.where(beak[:, None], mix(beakc, mix(beakc, rgb(160, 120, 90), 0.5), smoothstep(0.58, 0.66, y)), col)
		nc = np.stack([np.sign(x) * 0.03, np.full(n, 0.555), np.full(n, 1.59)], 1)
		nostril = smoothstep(1.3, 0.7, _len((P - nc) / np.array([0.012, 0.014, 0.008]))) * beak
		col = mix(col, beakc * 0.6, nostril)
		# Legs: scaly shanks (soft rings) and toes.
		ring = 0.5 + 0.5 * np.cos((z - 0.04) * 120)
		lg = legs & (z < 0.42)
		col = np.where(lg[:, None], legc * (0.92 + 0.08 * ring)[:, None], col)
		toe_dark = legs & (z < 0.06)
		col = np.where(toe_dark[:, None], mix(col, legc * 0.82, 0.4), col)
		# Feathered drumstick bottom fades into the leg colour at the ankle.
		dr = region == "drum"
		col = np.where(dr[:, None], mix(col, legc, smoothstep(0.5, 0.42, z)), col)
		col = paint_eyes(P, col, fp, (0.026, 0.026, 0.028), rgb(232, 140, 40), ring=1.6)
		return col


if __name__ == "__main__":
	bc.run(Chicken)
