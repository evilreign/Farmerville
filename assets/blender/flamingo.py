"""Farmerville flamingo generator (Blender 5.x, run as a Python module).

    python assets/blender/flamingo.py --draft      # model, checks and quick previews in /tmp/lagoon/Flamingo
    python assets/blender/flamingo.py --preview    # the real files and previews (see lagoon_kit.py for the rest)

Follows assets/blender/ANIMAL_SPEC.md (bird armature plus `Neck3`). Uses the long-necked bird engine in
ostrich.py through lagoon_kit.py, which adds eyeballs, eyelids and the Squint clip. This file holds the
flamingo's anatomy, bones, paint, variants and clip tuning, and its own Idle.

Modelling: a plump body of layered feathers with folded wings, black flight feathers peeping out under them
and a short tail; an S-curved neck; a small round head with the big kinked bill (pale base, black end); long
slim legs with knobbly backward ankles and webbed feet.
Size at rest: about 5.6 studs to the top of the head (an R15 player is about 5.2).

Variants (same mesh, rig and clips): Pink, Coral, White and Black (the rare dark one).

Clips (24 fps, in place, loops unless noted): Idle 72 (stands on one leg for half of it), Walk 24, Run 13,
Graze 96, Startle 30 (once), Flee 12, Struggle 24, Exhausted 72, Squint 48 (once, lids only).
Ground speeds: Walk 2.6, Run 12, Flee 18 studs/s.
Units: 1 m = 1 stud. Facing +Y in Blender (-Z in Roblox), ground at z = 0.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402
import ostrich as O  # noqa: E402  (the long-necked bird engine)
from ostrich import (  # noqa: E402
	SIDES, C, Prim, bump, body_weights, clump, cone, curve, ellipsoid, mix, neck_weights, ramp, rot_x, smoothstep, sstep,
	surface_point)

HIP_X = 0.255
LEG = dict(hip=(-0.05, 2.68), ankle=(-0.30, 1.36), ball=(0.02, 0.13), toe_base=(0.22, 0.065), toe_tip=(0.60, 0.05))
NECK = [(0, 0.74, 3.16), (0, 1.12, 3.80), (0, 0.80, 4.56), (0, 0.90, 5.20)]
HEAD = (0, 1.03, 5.33)
BILL = [(0, 1.16, 5.30), (0, 1.40, 5.27), (0, 1.56, 5.14), (0, 1.62, 4.92)]  # out, then bent down
BEAK_TIP = BILL[-1]


def smooth(pts, per=5):
	"""Catmull-Rom line through the points."""
	pts, out = [np.array(p, float) for p in pts], []
	for i in range(len(pts) - 1):
		a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
		for j in range(per):
			t = j / per
			out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
	return out + [pts[-1]]


def tube(pts, radii):
	"""One distance function for a tube along the points."""
	parts = [cone(a, b, ra, rb) for a, b, ra, rb in zip(pts, pts[1:], radii, radii[1:])]
	return lambda P: np.min(np.stack([f(P) for f in parts]), 0)


def bones():
	n = NECK
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.05, 2.90), (0, -0.85, 3.02), "Root"),
		"Spine": ((0, -0.05, 2.92), (0, 0.38, 3.00), "Hips"),
		"Chest": ((0, 0.38, 3.00), n[0], "Spine"),
		"Neck": (n[0], n[1], "Chest"),
		"Neck2": (n[1], n[2], "Neck"),
		"Neck3": (n[2], n[3], "Neck2"),
		"Head": (n[3], BEAK_TIP, "Neck3"),
		"Jaw": ((0, 1.14, 5.20), (0, 1.50, 4.96), "Head"),
		"Tail1": ((0, -0.86, 3.06), (0, -1.10, 3.00), "Hips"),
		"Tail2": ((0, -1.10, 3.00), (0, -1.36, 2.84), "Tail1"),
	}
	for side, s in SIDES.items():
		x = s * HIP_X
		B[f"Wing{side}_Upper"] = ((s * 0.40, 0.42, 3.16), (s * 0.58, -0.15, 3.06), "Chest")
		B[f"Wing{side}_Lower"] = ((s * 0.58, -0.15, 3.06), (s * 0.44, -0.92, 2.86), f"Wing{side}_Upper")
		p = f"Leg{side}_"
		B[p + "Upper"] = ((x,) + LEG["hip"], (x,) + LEG["ankle"], "Hips")
		B[p + "Lower"] = ((x,) + LEG["ankle"], (x,) + LEG["ball"], p + "Upper")
		B[p + "Foot"] = ((x,) + LEG["ball"], (x,) + LEG["toe_base"], p + "Lower")
		B[p + "Toe"] = ((x,) + LEG["toe_base"], (x,) + LEG["toe_tip"], p + "Foot")
	return B


def prims():
	P = []
	add = lambda fn, k, bones, label: P.append(Prim(fn, k, bones, label))
	# ---- plump body, a little higher at the breast
	add(ellipsoid((0, -0.14, 2.94), (0.54, 0.94, 0.50), rot_x(7)), 0.0, body_weights, "plume")
	add(ellipsoid((0, 0.42, 2.98), (0.42, 0.44, 0.46)), 0.22, body_weights, "plume")
	add(ellipsoid((0, -0.10, 2.66), (0.44, 0.66, 0.30)), 0.22, body_weights, "plume")
	# ---- S-curved neck
	line = smooth(NECK, 5)
	add(tube(line, np.interp(np.linspace(0, 1, len(line)), [0, 0.2, 0.5, 1], [0.30, 0.185, 0.145, 0.130])), 0.16, neck_weights, "neck")
	# ---- round head and the big kinked bill
	add(ellipsoid(HEAD, (0.195, 0.235, 0.195)), 0.09, {"Head": 1.0}, "head")
	up = smooth(BILL, 4)
	add(tube(up, np.interp(np.linspace(0, 1, len(up)), [0, 0.35, 0.65, 1], [0.135, 0.125, 0.115, 0.045])), 0.07, {"Head": 1.0}, "beak")
	low = smooth([(0, 1.14, 5.19), (0, 1.32, 5.13), (0, 1.44, 5.03), (0, 1.52, 4.94)], 4)
	add(tube(low, np.interp(np.linspace(0, 1, len(low)), [0, 0.5, 1], [0.095, 0.100, 0.035])), 0.025, {"Jaw": 1.0}, "jaw")
	for side, s in SIDES.items():
		x = s * HIP_X
		up_, lo, ft, to = (f"Leg{side}_" + b for b in ("Upper", "Lower", "Foot", "Toe"))
		# ---- feathered thigh, long thin leg with a knobbly ankle
		add(ellipsoid((s * 0.265, -0.06, 2.46), (0.19, 0.24, 0.34), rot_x(-10)), 0.10, {up_: 1.0}, "thigh")
		add(cone((x, -0.10, 2.24), (x, LEG["ankle"][0], LEG["ankle"][1]), 0.10, 0.066), 0.08, {up_: 1.0}, "leg")
		add(ellipsoid((x,) + LEG["ankle"], (0.098, 0.108, 0.115)), 0.04, {up_: 0.5, lo: 0.5}, "ankle")
		add(cone((x,) + LEG["ankle"], (x, LEG["ball"][0], LEG["ball"][1]), 0.066, 0.06), 0.04, {lo: 1.0}, "leg")
		add(ellipsoid((x, 0.06, 0.075), (0.085, 0.12, 0.075)), 0.05, {ft: 1.0}, "toe")
		# ---- webbed foot: three toes and the skin between them
		for dx, ty in ((0.0, 0.60), (-0.165, 0.50), (0.165, 0.50)):
			a, b = (x + dx * 0.15, 0.10, 0.065), (x + dx, ty, 0.045)
			add(cone(a, b, 0.058, 0.043), 0.025, {to: 0.8, ft: 0.2} if ty > 0.5 else {to: 0.7, ft: 0.3}, "toe")
		add(ellipsoid((x, 0.33, 0.03), (0.145, 0.20, 0.034)), 0.02, {to: 0.75, ft: 0.25}, "web")
	# ---- short tail
	P.append(clump((0, -1.05, 2.98), (0, -1.0, -0.42), 0.24, 0.17, 0.36, {"Tail1": 0.5, "Tail2": 0.5}, "tail", 0.12))
	for s in (-1, 1):
		P.append(clump((s * 0.15, -1.06, 2.92), (s * 0.18, -1.0, -0.55), 0.15, 0.13, 0.34, {"Tail1": 0.4, "Tail2": 0.6}, "tail", 0.07))
	return P


def feathers(sdf):
	"""Layered feathers over the back and breast, folded wings, black flight feathers under their rear edge."""
	out = []
	c0 = np.array([0.0, -0.14, 2.94])
	for row, (th, ys) in enumerate(((22, (-0.60, -0.15, 0.32)), (105, (0.18, 0.48)), (140, (-0.52, -0.12, 0.28)))):
		a = math.radians(th)
		for y in ys:
			for s in (-1, 1):
				d = np.array([s * math.sin(a), 0.0, math.cos(a)])
				p = surface_point(sdf, c0 + np.array([0, y, 0]), d, far=1.5)
				out.append(clump(p - d * 0.13, (s * 0.25 * math.sin(a), -1.0, -0.45), 0.23, 0.17, 0.33, body_weights, "plume", 0.12))
	for y, z, x in ((0.74, 2.98, 0.0), (0.66, 2.82, 0.20), (0.62, 3.14, 0.24)):  # breast
		for s in ((-1, 1) if x else (1,)):
			out.append(clump((s * x, y, z), (s * x * 0.4, -0.15, -1.0), 0.20, 0.16, 0.25, body_weights, "plume", 0.12))
	for y in (-0.34, 0.02, 0.32):  # skirt over the thighs
		for s in (-1, 1):
			out.append(clump((s * 0.30, y, 2.56), (s * 0.15, -0.35, -1.0), 0.17, 0.20, 0.22, body_weights, "plume", 0.10))
	for side, s in SIDES.items():
		wu, wl = f"Wing{side}_Upper", f"Wing{side}_Lower"

		def ww(P, wu=wu, wl=wl):
			w = ramp(-P[..., 1], -0.05, 0.40)
			return {wu: 1.0 - w, wl: w}
		out.append(Prim(ellipsoid((s * 0.50, -0.14, 3.06), (0.135, 0.64, 0.33), rot_x(12)), 0.07, ww, "wing"))
		out.append(Prim(ellipsoid((s * 0.44, 0.32, 3.10), (0.13, 0.28, 0.24)), 0.08, ww, "wing"))
		# scalloped coverts along the lower edge, longest at the back
		for i, (y, z, ln) in enumerate(((0.04, 2.81, 0.27), (-0.26, 2.76, 0.29), (-0.56, 2.76, 0.31))):
			out.append(clump((s * (0.56 - 0.02 * i), y, z), (s * 0.03, -0.95, -0.62), 0.085, 0.17, ln, ww, "covert", 0.05))
		for i, (y, z, ln) in enumerate(((-0.20, 2.60, 0.25), (-0.50, 2.61, 0.30), (-0.80, 2.68, 0.36), (-0.92, 2.82, 0.36))):
			out.append(clump((s * (0.49 - 0.035 * i), y, z), (-s * 0.06, -1.0, -0.40), 0.075, 0.115, ln, ww, "flight", 0.03))
	return out


def eye(sdf):
	d = (1.0, 0.36, 0.12)
	return L.seat_eye(sdf, (0.02, 1.06, 5.375), d, 0.082, 0.42), 0.082, d


VARIANTS = {
	"Pink": dict(top=(255, 176, 190), mid=(246, 146, 168), belly=(226, 118, 146), tip=(255, 204, 210), wing=(250, 130, 156), covert=(238, 96, 130),
		flight=(50, 42, 50), neck=(255, 164, 182), head=(255, 178, 192), bill=(252, 226, 210), bill_mid=(244, 150, 160), bill_tip=(44, 38, 44),
		leg=(244, 128, 146), joint=(224, 86, 112), web=(232, 108, 130)),
	"Coral": dict(top=(255, 128, 88), mid=(242, 94, 62), belly=(212, 66, 50), tip=(255, 164, 112), wing=(236, 74, 50), covert=(206, 44, 40),
		flight=(46, 36, 40), neck=(250, 98, 62), head=(255, 116, 74), bill=(255, 226, 184), bill_mid=(250, 150, 80), bill_tip=(42, 34, 38),
		leg=(238, 120, 92), joint=(206, 70, 56), web=(222, 96, 74)),
	"White": dict(top=(255, 248, 244), mid=(250, 232, 228), belly=(238, 208, 206), tip=(255, 253, 250), wing=(254, 228, 224), covert=(250, 184, 188),
		flight=(60, 52, 58), neck=(255, 242, 238), head=(255, 246, 242), bill=(255, 234, 214), bill_mid=(250, 186, 176), bill_tip=(56, 48, 54),
		leg=(250, 178, 180), joint=(238, 138, 146), web=(244, 160, 164)),
	"Black": dict(top=(92, 84, 98), mid=(66, 59, 72), belly=(50, 44, 55), tip=(118, 106, 124), wing=(60, 53, 66), covert=(150, 74, 98),
		flight=(30, 27, 33), neck=(72, 64, 78), head=(84, 75, 90), bill=(222, 198, 194), bill_mid=(196, 124, 138), bill_tip=(30, 27, 31),
		leg=(188, 142, 150), joint=(158, 106, 118), web=(172, 124, 134)),
}


def paint(pt, v):
	p, n, lab = pt.p, pt.n, pt.label
	y, z = p[:, 1], p[:, 2]
	up = n[:, 2]
	lit = smoothstep(-0.6, 0.85, up)
	shade = (0.90 + 0.12 * lit)[:, None]
	strands = 0.5 + 0.5 * np.sin(pt.u * 60.0 + np.sin(pt.t * 3.0) * 1.2)
	# --- legs: bands on the shin, a deeper ankle
	col = C(v["leg"]) * shade
	scutes = (0.5 + 0.5 * np.cos(z * 60.0)) * smoothstep(0.1, 0.6, n[:, 1]) * (z < 1.25) * (z > 0.15)
	col = mix(col, C(v["joint"]), 0.28 * scutes)
	col = mix(col, C(v["joint"]) * shade, 0.85 * smoothstep(0.20, 0.10, np.abs(z - LEG["ankle"][1])))
	col = mix(col, C(v["web"]) * shade, 0.9 * pt.soft_mask(["web"], 0.012))
	# --- feathers: light tops, deep bellies, a pale tip on each
	body = pt.soft_mask(["plume", "tail", "thigh"], 0.03)
	pc = mix(C(v["mid"]), C(v["top"]), lit)
	pc = mix(pc, C(v["belly"]), 0.75 * smoothstep(-0.15, -0.8, up))
	pc = mix(pc, C(v["tip"]), 0.55 * smoothstep(0.25, 0.95, pt.t) * pt.has_strand * lit)
	pc = pc * (0.95 + 0.07 * strands * pt.has_strand)[:, None]
	col = mix(col, pc, body)
	# --- folded wings: rows of rounded coverts, deeper colour towards the edge
	wing = pt.soft_mask(["wing"], 0.03)
	rows = (z - 0.18 * y) * 8.5
	k = np.floor(rows)
	arc = np.abs(((y * 5.0 + 0.5 * (k % 2)) % 1.0) - 0.5) * 2
	scallop = smoothstep(0.30, 0.0, (rows % 1.0) - 0.35 * (1 - arc ** 2) + 0.12)
	wc = mix(C(v["wing"]), C(v["top"]), 0.55 * smoothstep(2.95, 3.30, z)) * (0.95 + 0.09 * lit)[:, None]
	wc = mix(wc, C(v["covert"]), 0.30 * scallop)
	col = mix(col, wc, wing)
	cv = mix(C(v["wing"]), C(v["covert"]), smoothstep(-0.5, 0.6, pt.t)) * (0.94 + 0.08 * lit + 0.05 * strands)[:, None]
	col = mix(col, cv, pt.soft_mask(["covert"], 0.02))
	fl = C(v["flight"]) * (0.9 + 0.3 * lit + 0.12 * strands)[:, None]
	col = mix(col, fl, pt.soft_mask(["flight"], 0.008))
	# --- neck and head, the neck slightly deeper at the back
	neck = pt.soft_mask(["neck"], 0.06)
	nc = mix(C(v["neck"]), C(v["mid"]), 0.6 * smoothstep(0.2, -0.7, n[:, 1])) * shade
	col = mix(col, nc, neck)
	head = np.isin(lab, ["head"])
	col = mix(col, C(v["head"]) * shade, head * 1.0)
	# --- bill: pale base, a blush in the middle, a sharp black end
	bill = pt.soft_mask(["beak", "jaw"], 0.012)
	s = (y - 1.16) * 0.75 + (5.30 - z) * 0.85  # along the bend
	bc = mix(C(v["bill"]), C(v["bill_mid"]), 0.75 * smoothstep(0.10, 0.30, s))
	bc = mix(bc, C(v["bill_tip"]), smoothstep(0.355, 0.385, s) * (y > 1.2)) * (0.92 + 0.12 * lit)[:, None]
	col = mix(col, bc, bill)
	da, db = (pt.D[pt.labels == q].min(0) for q in ("beak", "jaw"))
	line = smoothstep(0.016, 0.004, np.abs(da - db)) * bill * smoothstep(1.16, 1.22, y)
	col = mix(col, bc * 0.42, 0.85 * line)
	for sx in (-1, 1):
		d = np.linalg.norm((p - np.array([sx * 0.10, 1.31, 5.335])) * np.array([1.0, 0.55, 1.5]), axis=1)
		col = mix(col, C(v["bill_mid"]) * 0.5, smoothstep(0.034, 0.018, d) * bill)
	# --- soft shade round the eye
	for e in pt.eyes:
		d = np.linalg.norm(p - e, axis=1)
		col = mix(col, col * 0.80, 0.6 * smoothstep(0.15, 0.10, d) * head)
	return pt.finish(col)


def clip_idle(rig):
	"""The flamingo's own Idle: it draws one leg up under the belly, stands on the other while the neck sways and
	the head looks about, and puts the foot down again."""
	a = O.CFG["clip"]["idle_neck"]
	H = O.CFG["clip"]["scale"]

	def fn(t):
		b, s1 = math.sin(math.tau * 2 * t), math.sin(math.tau * t)
		tuck = sstep((t - 0.12) / 0.13) * (1 - sstep((t - 0.72) / 0.13))
		legs = {k: O.leg_rest(lg) for k, lg in rig.legs.items()}

		def held(A):
			return A + O.V(0.52 * H, -1.02 * H), -78.0, -112.0
		legs["R"] = O.air_leg(O.leg_rest(rig.legs["R"], 0.0, -20 * math.sin(math.pi * min(tuck * 2, 1.0)) * (tuck < 0.5)), held, tuck)
		yaw = curve([(0, 0), (0.26, 0), (0.31, 30), (0.44, 30), (0.49, -26), (0.64, -26), (0.70, 0), (1, 0)], t)
		flick = bump(t, 0.90, 0.03)
		body = {
			"Hips": {"rot": O.qx(0.5 * b) @ O.qy(4.0 * tuck)},
			"Spine": {"rot": O.qx(0.8 * b) @ O.qy(-2.0 * tuck)},
			"Chest": {"rot": O.qx(-1.0 * b) @ O.qy(-2.0 * tuck)},
			"Jaw": {"rot": O.qx(-9 * bump(t, 0.56, 0.02) - 7 * bump(t, 0.60, 0.02))},
			"Tail1": {"rot": O.qx(-3 * b) @ O.qz(16 * math.sin(math.tau * t * 9) * flick)},
			"Tail2": {"rot": O.qz(10 * math.sin(math.tau * t * 9 - 0.8) * flick)},
		}
		sway = math.sin(math.tau * t - 0.8)
		O.neck(body, a[0] + 3.5 * sway + 1.5 * b, a[1] - 6.0 * sway - 5 * tuck, a[2] + 4.0 * sway + 6 * tuck, a[3] - 2.0 * sway,
			yaw=(yaw * 0.12 + 4 * s1, yaw * 0.2 - 3 * s1, yaw * 0.28, yaw * 0.4))
		O.wings(body, 0, 2 * tuck + 1.5 * b)
		return body, legs, -0.03 + 0.010 * b
	return O.build_clip(rig, "Idle", 72, fn)


DARK = dict(white=(60, 40, 40), pupil=(22, 18, 20), iris_r=0.84, pupil_r=0.44)
DARK.update(sclera=(238, 234, 228), iris_r=0.74, iris_w=0.72, pupil_r=0.36)  # whites at the corners, also in the staredown squint

FLAMINGO = dict(
	species="Flamingo",
	voxel=0.026,
	target_tris=3300,
	bounds=((-0.95, -1.75, -0.05), (0.95, 1.85, 5.75)),
	body_w=(0.28, 0.70, 0.22, 0.62),
	neck_pts=NECK,
	bones=bones,
	prims=prims,
	feathers=feathers,
	eyes=eye,
	eye_r=0.082,
	scale=0.75,
	paint=paint,
	variants=VARIANTS,
	head_sel=lambda c: c.z > 4.85,
	head_uv=1.9,
	back_y=-0.15,
	beak_y=1.2,
	head_z=5.25,
	height=5.6,
	size_ok=((5.3, 5.8), (2.6, 3.4), (1.0, 1.6)),
	clip=dict(
		scale=0.75,
		walk_speed=2.6,
		walk_g=dict(reach=0.80, heel=26, toe_off=20, lift=0.34, flex=78, curl=55, peak=0.42),
		walk_neck=(-3.0, 2.0, 0.0, 0.0),
		idle_neck=(0.0, 0.0, 0.0, 0.0),
		run_speed=12.0, run_frames=13, run_duty=0.30,
		run_g=dict(reach=0.98, heel=40, toe_off=34, lift=0.66, flex=105, curl=65, peak=0.38),
		run_pose=dict(pitch=-9, roll=3, yaw=3, tail=-6, neck=(-20, -14, 6, 22), spread=22, lift=14, flap=12, dz0=0.08, bob=0.12),
		flee_speed=18.0, flee_frames=12, flee_duty=0.27,
		flee_g=dict(reach=1.18, heel=46, toe_off=40, lift=0.76, flex=115, curl=75, peak=0.36),
		flee_pose=dict(pitch=-14, roll=3, yaw=4, tail=-12, neck=(-30, -40, -20, 60), spread=42, lift=30, flap=30, dz0=0.06, bob=0.15, jaw=-10),
		peck_z=0.05, hover_z=0.55, graze_pitch=26, graze_dz=0.42, graze_split=(0.30, 0.38, 0.30), peck_pitch=-88,
		startle_frames=30, kick_leg="R", startle_up=(-4, 12, -8, 12),
		tired_neck=(-34, -40, -30, 44), tired_dz=0.20,
	),
	look={
		"Pink": dict(DARK, iris=(250, 206, 92)), "Coral": dict(DARK, iris=(255, 214, 96)),
		"White": dict(DARK, iris=(246, 190, 96)), "Black": dict(DARK, iris=(238, 96, 80)),
	},
	lid={"Pink": (240, 138, 160), "Coral": (232, 84, 56), "White": (248, 214, 212), "Black": (98, 84, 102)},
	neck=dict(at=(0, 0.80, 4.72), axis=(0, 0.10, 1.0), reach=0.35),
	view=dict(size=5.0, mid=2.75, gap=0.72, eye_at=(0, 1.26, 5.18), eye_size=1.15,
		action=dict(Startle=(3, 7, 12, 15, 21), Struggle=(0, 5, 10, 14, 17), Exhausted=(0, 9, 18, 40, 54))),
)


if __name__ == "__main__":
	O.clip_idle = clip_idle
	L.run_bird(FLAMINGO)
