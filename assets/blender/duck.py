"""Farmerville duck generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/duck.py                  # textures + model + clips + checks
    /tmp/bvenv/bin/python assets/blender/duck.py --sheet=all      # previews (lineup, scale, action, motion)

Follows assets/blender/ANIMAL_SPEC.md (bird armature); the shared pipeline is
in bird_common.py. A farm duck, 1.6 studs to the top of the head (a Roblox
player is 5.2), about 1.6 long bill to tail, facing +Y.

Anatomy: long boat-shaped body carried level, full breast, short legs set
well back (hence the waddle), a long S-curved neck, round head with a broad
flat bill (the lower mandible is on Jaw), an upturned tail point, folded
wing plates that open, orange webbed feet (the webbed paddle and three front
toes on LegX_Toe, the small hind toe on LegX_Foot).

Variants (colour only): White (Pekin: cream with an orange bill), Mallard (drake:
glossy green head, white collar, chestnut breast, grey body, blue speculum,
black-and-white tail with the curl), Brown (mallard hen / Khaki: scalloped
browns with an eye stripe and a blue speculum), Black (Cayuga: black with a
green sheen, dark bill and feet).

Clips (24 fps, first frame == last frame, in place):
    Idle      72  breathing, look-arounds with head cocks, tail wag, wing rouse
    Walk      24  waddle: big side-to-side roll and yaw over the short legs, small head-bob
    Run       14  wings half out, body pitched forward, quick paddling run
    Graze     96  dabbling: bill down at the grass nibbling (fast jaw), a look up, dabble again
    Startle   30  (1.25 s, NOT looped) flinch with a quack, crouch, wing-flapping hop about
                  0.45 studs up with the feet tucked, land, squash, ruffle
    Flee      11  flat-out flapping run: wings spread and beating, bill open
    Struggle  24  wings thrashing out of step, hops with paddling feet, head thrashing
    Exhausted 72  crouched, wings drooping, head low, panting with the bill open
    Squint    48  (2 s, NOT looped) only the eyelids: they ease shut over frames 0-30 into a
                  menacing slanted glare, then hold (the chase stand-off close-up)

Ground speeds (studs per second at normal playback; printed by the run):
    Walk 0.50, Run 1.89, Flee 3.53   (Walk 24 f, 0.31 stud excursion, duty 0.62;
    Run 14 f, 0.44, duty 0.40; Flee 11 f, 0.55, duty 0.34). Planted feet slip < 0.006 studs/frame.
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bird_common as bc  # noqa: E402
from bird_common import (Part, SIDES, chain_w, const_w, mix, rgb, rot_x, scallops, sd_ellipsoid,  # noqa: E402
	sd_roundcone, sd_sphere, smax, smin, smoothstep, soft_ell, paint_eyes, _len)

LX = 0.16


class Duck(bc.Bird):
	SPECIES = "Duck"
	VARIANTS = ["White", "Mallard", "Brown", "Black"]
	VOXEL = 0.012
	TARGET_TRIS = 2300
	LO = (-0.45, -0.86, -0.03)
	HI = (0.45, 0.9, 1.66)
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.31, lift=0.08, curl=45)
	RUN = dict(duty=0.40, exc=0.44, lift=0.12, curl=60)
	FLEE = dict(duty=0.34, exc=0.55, lift=0.14, curl=70)
	SIZE = ((0.5, 1.0), (1.35, 1.8), (1.5, 1.68))
	TRIS = (1200, 4000)  # spec: up to 4,500; the eye sockets add some round the eyes
	BEAK_TIP = (0, 0.79, 1.335)
	HEADC = (0, 0.43, 1.42)
	EYE_R = 0.0336  # painted eye incl. its coloured ring (the lids cover this)
	SQUINT_VARIANTS = ("White", "Black")
	LIDS = dict(cover=-0.1, low=0.68)  # squint slit through the pupil centre: upper lid stops just above it, lower lid just below
	PREVIEW_K = 0.95
	A = dict(bc.Bird.A)
	A.update(bob=0.15, bob_hold=0.5, waddle=9.0, waddle_yaw=7.0, sway=0.03, hop=0.45, scratch=False, dabble=True,
		peck_y=0.78, peck_pitch=-38.0, graze_pitch=-18.0, graze_drop=0.1, neck_walk=(0.03, -0.02),
		run_head=(0.12, -0.12, -10.0), flee_head=(0.24, -0.26, -14.0))

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.2, 0.6), (0, 0.05, 0.62), "Root"),
			"Spine": ((0, 0.05, 0.62), (0, 0.22, 0.64), "Hips"),
			"Chest": ((0, 0.22, 0.64), (0, 0.35, 0.68), "Spine"),
			"Neck": ((0, 0.25, 0.72), (0, 0.3, 1.04), "Chest"),
			"Neck2": ((0, 0.3, 1.04), (0, 0.39, 1.3), "Neck"),
			"Head": ((0, 0.39, 1.3), (0, 0.6, 1.38), "Neck2"),
			"Jaw": ((0, 0.55, 1.335), (0, 0.76, 1.31), "Head"),
			"Tail1": ((0, -0.5, 0.72), (0, -0.62, 0.8), "Hips"),
			"Tail2": ((0, -0.62, 0.8), (0, -0.72, 0.87), "Tail1"),
		}
		for s, sx in SIDES.items():
			B[f"Wing{s}_Upper"] = ((sx * 0.29, 0.2, 0.8), (sx * 0.33, -0.12, 0.76), "Chest")
			B[f"Wing{s}_Lower"] = ((sx * 0.33, -0.12, 0.76), (sx * 0.26, -0.52, 0.74), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.14, -0.2, 0.54), (x, -0.06, 0.41), "Hips")
			B[f"Leg{s}_Lower"] = ((x, -0.06, 0.41), (x, -0.2, 0.22), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, -0.2, 0.22), (x, -0.08, 0.04), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, -0.08, 0.04), (x, 0.18, 0.02), f"Leg{s}_Foot")
		return B

	def torso_sdf(self, P):
		d = sd_ellipsoid(P, (0, -0.07, 0.635), (0.32, 0.56, 0.27), rot_x(-4))
		d = smin(d, sd_ellipsoid(P, (0, 0.24, 0.64), (0.3, 0.28, 0.27)), 0.16)
		d = smin(d, sd_ellipsoid(P, (0, -0.44, 0.69), (0.24, 0.25, 0.19)), 0.14)
		d = smin(d, sd_ellipsoid(P, (0, -0.05, 0.47), (0.26, 0.42, 0.13)), 0.12)
		return d

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = parts.append

		def torso_w(P):
			y = P[:, 1]
			wh = np.clip((-0.05 - y) / 0.35, 0, 1)
			wc = np.clip((y - 0.1) / 0.2, 0, 1)
			return {"Hips": wh, "Chest": wc, "Spine": 1 - wh - wc}
		add(Part("torso", self.torso_sdf, 0, torso_w, "body"))
		# Tail point, turned up.
		tw = chain_w([(0, -0.4, 0.68), (0, -0.5, 0.72), (0, -0.62, 0.8), (0, -0.72, 0.87)], ["Hips", "Tail1", "Tail2"], blend=0.35)
		add(Part("tail", lambda P: smin(sd_ellipsoid(P, (0, -0.6, 0.76), (0.15, 0.16, 0.08), rot_x(-22)),
			sd_ellipsoid(P, (0, -0.7, 0.83), (0.09, 0.09, 0.045), rot_x(-35)), 0.05), 0.1, tw, "tail"))
		# Long neck into a round head.
		npts = [(0, 0.22, 0.7), (0, 0.33, 1.04), (0, 0.39, 1.3), (0, 0.45, 1.42)]
		nw = chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.3, start="Chest")
		add(Part("neck", lambda P: smin(sd_roundcone(P, npts[0], npts[1], 0.15, 0.085), sd_roundcone(P, npts[1], npts[2], 0.085, 0.09), 0.08),
			0.12, nw, "neck"))
		add(Part("head", lambda P: smin(sd_ellipsoid(P, (0, 0.43, 1.42), (0.12, 0.16, 0.145)),
			sd_ellipsoid(P, (0, 0.52, 1.43), (0.095, 0.1, 0.105)), 0.06), 0.07, const_w(Head=1), "head"))
		# Broad flat bill: upper on Head, lower mandible on Jaw.
		add(Part("bill", lambda P: smin(sd_ellipsoid(P, (0, 0.66, 1.36), (0.074, 0.14, 0.034), rot_x(-8)),
			bc.sd_roundbox(P, (0, 0.6, 1.37), (0.06, 0.07, 0.035), 0.03, rot_x(-8)), 0.03), 0.035, const_w(Head=1), "bill"))
		add(Part("lowbill", lambda P: sd_ellipsoid(P, (0, 0.645, 1.322), (0.064, 0.125, 0.02), rot_x(-5)), 0.012,
			const_w(Jaw=1), "bill", tau=0.008))
		# Wings.
		for s, sx in SIDES.items():
			wa, wb, wc = B[f"Wing{s}_Upper"][0], B[f"Wing{s}_Lower"][0], B[f"Wing{s}_Lower"][1]

			def wing_sdf(P, sx=sx):
				T = self.torso_sdf(P)
				zl = P[:, 2] - 0.03 * (P[:, 1] + 0.1)
				gap = 0.024 * smoothstep(0.79, 0.73, zl)
				th = 0.044
				shell = np.abs(T - gap - th / 2) - th / 2
				patch = bc.wing_patch(P, (sx * 0.29, -0.1, 0.7), (0.2, 0.38, 0.145), -5)
				return smax(shell, patch, 0.03)
			wwt = chain_w([wa, wb, wc], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

			def wing_w(P, wwt=wwt):
				W = wwt(P)
				hinge = smoothstep(0.75, 0.8, P[:, 2] - 0.03 * (P[:, 1] + 0.1))
				for k in W:
					W[k] = W[k] * (1 - hinge)
				W["Chest"] = W.get("Chest", 0) + hinge
				return W
			add(Part("wing" + s, wing_sdf, 0.012, wing_w, "wing", tau=0.008))
		# Short legs, webbed feet.
		for s, sx in SIDES.items():
			x = sx * LX
			lo, ft, toe = (f"Leg{s}_{n}" for n in ("Lower", "Foot", "Toe"))
			knee_lo = (x, -0.12, 0.36)
			ank = (x, -0.2, 0.22)
			ball = (x, -0.08, 0.04)
			add(Part("thigh" + s, (lambda x: lambda P: sd_ellipsoid(P, (x * 0.95, -0.1, 0.42), (0.09, 0.12, 0.1)))(x), 0.08,
				const_w(**{lo: 0.6, "Hips": 0.4}), "body"))
			add(Part("drum" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.055, 0.036))(knee_lo, ank), 0.04,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "leg"))
			add(Part("shank" + s, (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.034, 0.03))(ank, ball), 0.02,
				chain_w([knee_lo, ank, ball], [lo, ft], blend=0.25), "leg"))
			add(Part("pad" + s, (lambda b: lambda P: sd_sphere(P, (b[0], b[1], 0.036), 0.04))(ball), 0.02, const_w(**{ft: 0.6, toe: 0.4}), "leg"))
			bw = chain_w([(x, -0.08, 0.03), (x, 0.16, 0.02)], [toe], blend=0.3, start=ft)

			def web_sdf(P, x=x):
				d = sd_ellipsoid(P, (x, 0.07, 0.018), (0.1, 0.1, 0.018))
				for tip in ((x, 0.165, 0.02), (x + 0.1, 0.125, 0.02), (x - 0.1, 0.125, 0.02)):
					d = smin(d, sd_roundcone(P, (x, -0.08, 0.026), tip, 0.026, 0.018), 0.02)
				return d
			add(Part("web" + s, web_sdf, 0.015, bw, "web", tau=0.01))
			add(Part("hallux" + s, (lambda x: lambda P: sd_roundcone(P, (x, -0.08, 0.03), (x, -0.15, 0.03), 0.02, 0.015))(x), 0.012,
				const_w(**{toe: 1}), "leg", tau=0.01))
		return parts

	def eye_probes(self):
		return {s: ((sx * 0.02, 0.48, 1.46), (sx * 1.0, 0.2, 0.1)) for s, sx in SIDES.items()}

	def is_face(self, c):
		return c[1] > 0.33 and c[2] > 1.22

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
		head = region == "head"
		bill = region == "bill"
		legs = np.isin(region, ["leg", "web"])
		body = region == "body"
		feather = ~(bill | legs)
		# Feather scallops: (y, z) on the sides, (y, x) on top / underneath.
		side = np.abs(N[:, 0]) > np.abs(nz)
		e1, _ = scallops(y, z, 0.08, 0.055)
		e2, _ = scallops(y, x + 0.5, 0.08, 0.055)
		edge = np.where(side, e1, e2)
		speculum = wing & (y < -0.16) & (y > -0.34) & (z < 0.74)
		spec_band = smoothstep(-0.15, -0.19, y) * smoothstep(-0.36, -0.31, y) * smoothstep(0.75, 0.71, z)
		spec_rim = (smoothstep(-0.13, -0.155, y) * smoothstep(-0.2, -0.17, y) + smoothstep(-0.31, -0.335, y) * smoothstep(-0.38, -0.35, y)) * smoothstep(0.75, 0.71, z)
		if variant == "White":
			col = np.tile(rgb(248, 244, 230), (n, 1))
			col = mix(col, rgb(255, 253, 244), 0.5 * smoothstep(0.2, 0.9, nz))
			col = mix(col, rgb(226, 218, 198), 0.35 * smoothstep(0.0, -0.8, nz))
			col = np.where(wing[:, None], mix(col, rgb(222, 214, 196), 0.45 * e1), col)
			billc, legc = rgb(242, 156, 58), rgb(244, 142, 52)
		elif variant == "Mallard":
			grey = rgb(192, 192, 188)
			col = np.tile(grey, (n, 1))
			# fine soft grey vermiculation
			col = col * (0.96 + 0.04 * np.sin(z * 160 + 6 * np.sin(y * 20)))[:, None]
			col = mix(col, rgb(226, 226, 222), 0.5 * smoothstep(0.0, -0.8, nz) * body)
			back = smoothstep(0.55, 0.85, nz) * (body | wing) * smoothstep(0.7, 0.8, z)
			col = mix(col, rgb(136, 118, 100), 0.85 * back)
			breast = smoothstep(0.12, 0.28, y) * smoothstep(0.95, 0.85, z) * (body | neck)
			col = mix(col, rgb(124, 66, 48), breast)
			col = np.where(wing[:, None], mix(rgb(150, 140, 128), rgb(120, 108, 98), 0.5 * e1), col)
			col = mix(col, rgb(58, 82, 196), spec_band * wing)
			col = mix(col, rgb(250, 248, 240), np.clip(spec_rim, 0, 1) * wing)
			gr = (head | (neck & (z > 1.1))) * 1.0
			green = mix(rgb(30, 92, 58), rgb(60, 150, 100), smoothstep(-0.2, 0.8, nz * 0.5 + N[:, 1] * 0.3 + np.abs(N[:, 0]) * 0.4))
			col = mix(col, green, gr)
			ring = smoothstep(0.018, 0.0, np.abs(z - 1.08 + 0.12 * (y - 0.4))) * neck
			col = mix(col, rgb(250, 250, 246), ring)
			col = mix(col, rgb(124, 66, 48), neck * smoothstep(1.06, 1.0, z - 0.12 * (y - 0.4)) * 0.8)
			# tail: black coverts with the curl, white outer tail
			col = np.where(tail[:, None], mix(rgb(40, 40, 46), rgb(236, 234, 228), smoothstep(-0.6, -0.68, y) * smoothstep(0.2, -0.3, nz)), col)
			col = mix(col, rgb(40, 40, 46), body * smoothstep(-0.48, -0.58, y) * smoothstep(0.6, 0.7, z))
			billc, legc = rgb(214, 204, 92), rgb(244, 140, 50)
		elif variant == "Brown":
			base = rgb(160, 118, 80)
			col = np.tile(base, (n, 1))
			col = mix(col, rgb(204, 170, 126), 0.45 * smoothstep(0.0, -0.8, nz))
			col = mix(col, rgb(96, 68, 46), 0.55 * (1 - edge) * smoothstep(0.3, 0.9, 0.5 + 0.5 * np.cos(y * 40) * np.cos(z * 40 + x * 30)) * feather * (~(head | neck)))
			col = mix(col, rgb(214, 182, 136), 0.6 * edge * feather * (~(head | neck)))
			col = np.where((head | neck)[:, None], mix(rgb(170, 132, 94), rgb(136, 100, 70), smoothstep(1.4, 1.5, z)), col)
			col = mix(col, rgb(58, 82, 196), spec_band * wing)
			col = mix(col, rgb(248, 244, 236), np.clip(spec_rim, 0, 1) * wing)
			billc, legc = rgb(214, 136, 62), rgb(232, 132, 52)
		else:  # Black
			col = np.tile(rgb(42, 44, 50), (n, 1))
			col = mix(col, rgb(54, 92, 78), 0.45 * smoothstep(0.2, 0.95, nz) * feather)
			col = mix(col, rgb(60, 96, 86), 0.35 * smoothstep(0.3, 0.9, np.abs(N[:, 0])) * (head | neck))
			col = np.where(wing[:, None], mix(col, rgb(64, 84, 80), 0.35 * e1), col)
			billc, legc = rgb(56, 56, 62), rgb(70, 64, 66)
		# Painterly light wash.
		shade = 0.94 + 0.08 * smoothstep(-0.2, 0.9, nz) - 0.08 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Eye stripe for the brown hen.
		if variant == "Brown":
			for s in SIDES:
				c = fp["eye" + s]
				t = (y - c[1])
				stripe = smoothstep(0.022, 0.006, np.abs(z - c[2] - 0.1 * t)) * smoothstep(0.2, 0.1, np.abs(t + 0.02)) * head
				col = mix(col, rgb(80, 56, 40), 0.8 * stripe)
		# Bill with a darker nail and nostrils.
		bcol = mix(billc, billc * 0.85, smoothstep(0.0, -0.6, nz))
		if variant == "Brown":
			bcol = mix(bcol, rgb(110, 84, 60), 0.6 * smoothstep(0.03, 0.0, np.abs(x)) * smoothstep(0.5, 0.9, nz))
		col = np.where(bill[:, None], bcol, col)
		nail = soft_ell(P, (0, 0.79, 1.345), (0.03, 0.02, 0.02), 0.3) * bill
		col = mix(col, billc * 0.65, nail)
		nc = np.stack([np.sign(x) * 0.025, np.full(n, 0.6), np.full(n, 1.392)], 1)
		col = mix(col, billc * 0.55, smoothstep(1.3, 0.7, _len((P - nc) / np.array([0.01, 0.02, 0.008]))) * bill)
		# Feet: orange, webs a little lighter.
		col = np.where(legs[:, None], mix(legc, legc * 1.08, (region == "web") * 0.6), col)
		col = paint_eyes(P, col, fp, (0.024, 0.024, 0.026), rgb(70, 46, 34), ring=1.4)
		return col


if __name__ == "__main__":
	bc.run(Duck)
