"""Farmerville emu generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/emu.py              # textures + export + checks
    /tmp/bvenv/bin/python assets/blender/emu.py --preview    # ...and preview renders
    /tmp/bvenv/bin/python assets/blender/emu.py --preview-only

Follows assets/blender/ANIMAL_SPEC.md (bird armature plus `Neck3`). Uses the
shared ratite engine in assets/blender/ostrich.py (SDF modelling, surface
nets, painting, rig, bird-leg IK, the eight clips, export, checks, previews);
this file supplies the emu's anatomy, bones, paint, variants and clip tuning.

Modelling: a deep rounded body hidden under a shaggy coat of long drooping
double-shafted feathers that fall from a parting along the back, the coat
hanging low over the thighs and in a soft fall at the rear (no real tail);
tiny wing stubs lost in the coat; a medium-long neck, feathered with sparse
dark feathers and bare blue skin on the throat and face; a small head with
dark crown feathers, a short flat dark beak and amber eyes; thick bare
grey-brown drumsticks, stout scaly shanks and three-toed feet with short
dark nails. Meshed with surface nets, smoothed, decimated (symmetric) to
~3,500 triangles, smart-UV unwrapped, soles cut flat at z = 0.

Size (rest pose): about 5.4 studs to the top of the head, 3.5 at the back,
2.9 beak to tail, 1.6 wide (an R15 player is about 5.2 studs tall).

Painting: every texel is painted from its 3D rest position and normal: the
shaggy coat is painted strand by strand along each hanging feather clump
(paler bases, a warm mid band, dark tips, a dark parting line down the
back), dark speckled neck feathers over blue throat skin, a dark crown and
beak, amber eyes with a lid line and highlight, scaly grey legs and toes,
soft occlusion in the creases.

Variants (same mesh / rig / clips, colour only):
    Brown   classic warm brown coat with dark tips
    Grey    cool grey-brown coat
    Dark    near-black breeding coat
    Pale    sandy, pale coat

Clips (24 fps, loops first frame == last frame, in place):
    Idle       72 frames (3.0 s) breathing, snap head turns with holds, a coat
                                 shake, beak smack
    Walk       24 frames (1.0 s) long-legged stride, duty 0.62, neck pumps
    Run        13 frames (0.54 s) bounding run with a flight phase, duty 0.30
    Graze      96 frames (4.0 s) bends down, five pecks at the grass, gulps
    Startle    30 frames (1.25 s, one-shot) flinch, tall alarm stretch on the
                                 toes with the coat flared, crouch, a hop with a
                                 forward kick, landing, settle
    Flee       12 frames (0.5 s) flat-out sprint, long flight, neck forward
    Struggle   24 frames (1.0 s) alternating kicks with hops, neck thrashing
    Exhausted  72 frames (3.0 s) neck sagging, beak open panting, heavy breaths,
                                 weight rocking from foot to foot

Ground speeds (studs per second at normal playback):
    Walk    3.00 studs/s
    Run    14.00 studs/s
    Flee   20.00 studs/s

Units: 1 m = 1 stud. Facing +Y in Blender (-Z in Roblox), ground at z = 0.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ostrich as O  # noqa: E402  (the shared ratite engine)
from ostrich import (  # noqa: E402
	SIDES, C, Prim, cone, ellipsoid, mix, rot_x, smoothstep, surface_point,
	body_weights, neck_weights)

HIP_X = 0.30
LEG = dict(hip=(-0.05, 2.62), ankle=(-0.36, 1.32), ball=(0.05, 0.14), toe_base=(0.30, 0.07), toe_tip=(0.72, 0.05))
NECK = [(0, 0.78, 3.12), (0, 1.02, 3.86), (0, 1.12, 4.56), (0, 1.14, 5.12)]
HEAD = (0, 1.18, 5.22)
BEAK_TIP = (0, 1.63, 5.16)


def emu_bones():
	L = LEG
	n = NECK
	B = {
		"Root": ((0, 0, 0), (0, 0.4, 0), None),
		"Hips": ((0, -0.05, 2.85), (0, -0.95, 3.00), "Root"),
		"Spine": ((0, -0.05, 2.87), (0, 0.45, 2.96), "Hips"),
		"Chest": ((0, 0.45, 2.96), n[0], "Spine"),
		"Neck": (n[0], n[1], "Chest"),
		"Neck2": (n[1], n[2], "Neck"),
		"Neck3": (n[2], n[3], "Neck2"),
		"Head": (n[3], BEAK_TIP, "Neck3"),
		"Jaw": ((0, 1.28, 5.13), (0, 1.60, 5.11), "Head"),
		"Tail1": ((0, -1.00, 3.02), (0, -1.25, 2.90), "Hips"),
		"Tail2": ((0, -1.25, 2.90), (0, -1.45, 2.55), "Tail1"),
	}
	for side, s in SIDES.items():
		x = s * HIP_X
		B[f"Wing{side}_Upper"] = ((s * 0.42, 0.45, 3.05), (s * 0.60, 0.05, 2.95), "Chest")
		B[f"Wing{side}_Lower"] = ((s * 0.60, 0.05, 2.95), (s * 0.60, -0.30, 2.82), f"Wing{side}_Upper")
		p = f"Leg{side}_"
		B[p + "Upper"] = ((x,) + L["hip"], (x,) + L["ankle"], "Hips")
		B[p + "Lower"] = ((x,) + L["ankle"], (x,) + L["ball"], p + "Upper")
		B[p + "Foot"] = ((x,) + L["ball"], (x,) + L["toe_base"], p + "Lower")
		B[p + "Toe"] = ((x,) + L["toe_base"], (x,) + L["toe_tip"], p + "Foot")
	return B


def emu_prims():
	P = []
	add = lambda fn, k, bones, label: P.append(Prim(fn, k, bones, label))
	# ---- deep rounded body (under the coat)
	add(ellipsoid((0, -0.18, 2.86), (0.64, 0.98, 0.64), rot_x(6)), 0.0, body_weights, "shag")
	add(ellipsoid((0, 0.48, 2.86), (0.44, 0.42, 0.48)), 0.25, body_weights, "shag")  # breast
	add(ellipsoid((0, -0.10, 2.50), (0.50, 0.78, 0.32)), 0.25, body_weights, "shag")  # belly
	# ---- neck: medium-long, sparse dark feathers, blue throat
	n = NECK
	add(cone(n[0], n[1], 0.25, 0.15), 0.12, neck_weights, "neck")
	add(cone(n[1], n[2], 0.15, 0.12), 0.07, neck_weights, "neck")
	add(cone(n[2], n[3], 0.12, 0.11), 0.07, neck_weights, "neck")
	# ---- head: small, dark crown, short flat dark beak
	add(ellipsoid(HEAD, (0.165, 0.20, 0.16)), 0.08, {"Head": 1.0}, "head")
	add(ellipsoid((0, 1.26, 5.30), (0.12, 0.13, 0.08)), 0.05, {"Head": 1.0}, "head")  # brow
	add(ellipsoid((0, 1.44, 5.175), (0.085, 0.19, 0.05), rot_x(-5)), 0.05, {"Head": 1.0}, "beak")  # upper bill
	add(ellipsoid((0, 1.41, 5.12), (0.075, 0.17, 0.035), rot_x(-3)), 0.02, {"Jaw": 1.0}, "beak")  # lower bill
	add(ellipsoid((0, 1.20, 5.11), (0.12, 0.14, 0.09)), 0.04, {"Head": 0.6, "Jaw": 0.4}, "head")  # throat
	for side, s in SIDES.items():
		x = s * HIP_X
		up, lo, ft, to = (f"Leg{side}_" + b for b in ("Upper", "Lower", "Foot", "Toe"))
		L = LEG
		# ---- thick drumstick, stout shank, three-toed foot
		add(ellipsoid((s * 0.33, -0.04, 2.30), (0.22, 0.27, 0.42), rot_x(-12)), 0.08, {up: 1.0}, "thigh")
		add(cone((s * 0.32, -0.12, 2.05), (x, L["ankle"][0] + 0.02, L["ankle"][1] + 0.04), 0.18, 0.085), 0.10, {up: 1.0}, "thigh")
		add(ellipsoid((x, L["ankle"][0], L["ankle"][1]), (0.09, 0.10, 0.10)), 0.04, {up: 0.5, lo: 0.5}, "leg")
		add(cone((x,) + L["ankle"], (x, L["ball"][0], L["ball"][1] + 0.03), 0.08, 0.07), 0.04, {lo: 1.0}, "leg")
		add(ellipsoid((x, 0.10, 0.09), (0.11, 0.13, 0.09)), 0.05, {ft: 1.0}, "toe")  # pad
		for (dx, ty, r0, r1, w) in ((0.0, 0.66, 0.075, 0.05, {to: 1.0}), (-s * 0.17, 0.54, 0.065, 0.045, {to: 0.7, ft: 0.3}),
				(s * 0.19, 0.52, 0.065, 0.045, {to: 0.7, ft: 0.3})):
			a = np.array((x + dx * 0.25, 0.20, 0.075))
			b = np.array((x + dx, ty, 0.05))
			add(cone(a, b, r0, r1), 0.035, w, "toe")
			d = (b - a) / np.linalg.norm(b - a)
			add(cone(b, b + d * 0.09 + np.array([0, 0, -0.01]), r1 * 0.85, 0.02), 0.015, w, "nail")
	return P


def emu_feathers(sdf):
	"""The shaggy coat: long clumps hanging from a parting along the back,
	lowest over the thighs, a soft fall at the rear and up the neck base."""
	out = []
	c0 = np.array([0.0, -0.18, 2.86])
	rows = ((8, 7, 0.0, 0.8), (32, 9, 0.5, 0.95), (58, 9, 0.0, 1.0), (84, 9, 0.5, 1.05), (110, 8, 0.0, 1.1), (136, 7, 0.5, 1.15), (156, 5, 0.0, 1.1))
	for row, (th, cnt, off, sz) in enumerate(rows):
		a = math.radians(th)
		span = 0.95 * math.sin(math.radians(min(th + 40, 180)) * 0.5 + 0.6)
		for i in range(cnt):
			y = -1.05 + (i + 0.5 + off * 0.5) * (1.75 / cnt)
			for s in (-1, 1):
				d = np.array([s * math.sin(a), 0.0, math.cos(a)])
				p = surface_point(sdf, c0 + np.array([0, y, 0]), d, far=1.5)
				tang = np.array([s * math.cos(a), 0.0, -math.sin(a)])  # down along the surface, away from the parting
				down = tang * 0.35 + np.array([0.0, -0.2, -1.0])
				ln = 0.62 * sz * (1.0 + 0.35 * smoothstep(90, 150, th))
				out.append(lock(p - d * 0.07, down, 0.12 * sz, ln, body_weights))
	return out + emu_extra()


def lock(root, down, r, length, bones, label="shag"):
	"""A tapered, pointed lock of hanging feathers (a round cone root -> tip)."""
	dn = np.array(down, float)
	dn /= np.linalg.norm(dn)
	root = np.array(root, float)
	tip = root + dn * length
	side = np.cross(dn, np.array([0.0, 1.0, 0.0]))
	if np.linalg.norm(side) < 1e-6:
		side = np.array([1.0, 0.0, 0.0])
	side /= np.linalg.norm(side)
	return Prim(cone(root, tip, r, r * 0.45), 0.07, bones, label, meta=((root + tip) / 2, dn, length / 2, side))


def emu_extra():
	out = []
	# rear fall (the emu has no real tail: the coat droops over the rump)
	for (x, y, z, w) in ((0.0, -1.02, 2.78, "Tail2"), (0.22, -0.96, 2.74, "Tail2"), (-0.22, -0.96, 2.74, "Tail2"),
			(0.0, -0.94, 3.08, "Tail1"), (0.3, -0.86, 2.98, "Tail1"), (-0.3, -0.86, 2.98, "Tail1")):
		out.append(lock((x, y, z + 0.18), (x * 0.6, -0.30, -1.0), 0.13, 0.62, {w: 0.8, "Hips": 0.2}))
	# coat climbing the neck base
	for (y, z, sx) in ((0.80, 3.30, 0.0), (0.70, 3.18, 0.22), (0.62, 3.05, 0.34), (0.86, 3.48, 0.12)):
		for s in ((-1, 1) if sx else (1,)):
			out.append(lock((s * sx, y, z + 0.2), (s * sx * 0.6, 0.15, -1.0), 0.12, 0.55, neck_weights))
	# wing stubs lost in the coat
	for side, s in SIDES.items():
		ww = {f"Wing{side}_Upper": 0.5, f"Wing{side}_Lower": 0.5}
		out.append(lock((s * 0.62, -0.05, 3.05), (s * 0.25, -0.3, -1.0), 0.12, 0.62, ww))
	return out


def emu_eyes(sdf):
	return [surface_point(sdf, (0, 1.24, 5.26), (s * 1.0, 0.2, 0.1), far=0.5) for s in (-1, 1)]


EMU_VARIANTS = {
	"Brown": dict(root=(156, 124, 90), band=(124, 92, 62), tip=(60, 46, 36), part=(52, 42, 36), neckf=(72, 62, 56),
		blue=(118, 150, 204), head=(62, 54, 50), beak=(58, 54, 52), thigh=(112, 104, 96), leg=(108, 100, 94), scute=(86, 80, 74),
		nail=(50, 46, 44), iris=(196, 120, 50)),
	"Grey": dict(root=(164, 160, 152), band=(126, 122, 116), tip=(74, 72, 70), part=(64, 62, 60), neckf=(80, 78, 76),
		blue=(126, 156, 206), head=(70, 68, 66), beak=(62, 60, 58), thigh=(118, 114, 108), leg=(114, 110, 104), scute=(92, 88, 84),
		nail=(54, 52, 50), iris=(190, 116, 52)),
	"Dark": dict(root=(100, 88, 78), band=(68, 60, 54), tip=(40, 36, 34), part=(32, 30, 28), neckf=(46, 42, 40),
		blue=(104, 140, 202), head=(42, 40, 38), beak=(44, 42, 40), thigh=(98, 92, 88), leg=(92, 86, 82), scute=(72, 68, 64),
		nail=(40, 38, 36), iris=(200, 112, 44)),
	"Pale": dict(root=(216, 198, 164), band=(186, 160, 122), tip=(140, 116, 88), part=(118, 98, 76), neckf=(140, 122, 102),
		blue=(140, 168, 212), head=(112, 98, 84), beak=(92, 84, 76), thigh=(138, 128, 116), leg=(132, 122, 112), scute=(110, 102, 94),
		nail=(70, 64, 58), iris=(192, 124, 56)),
}


def paint_emu(pt, v):
	p, n, lab = pt.p, pt.n, pt.label
	x, y, z = p[:, 0], p[:, 1], p[:, 2]
	up = n[:, 2]
	lit = smoothstep(-0.6, 0.85, up)
	# --- bare legs first
	col = mix(C(v["thigh"]) * 0.86, C(v["thigh"]), lit)
	leg = np.isin(lab, ["leg", "toe", "nail"])
	lc = mix(C(v["leg"]) * 0.85, C(v["leg"]), lit)
	scutes = (0.5 + 0.5 * np.cos(z * 52.0)) * smoothstep(0.1, 0.6, n[:, 1]) * (z < 1.3)
	mesh = (0.5 + 0.5 * np.cos(z * 70.0) * np.cos(y * 70.0)) * (z < 1.3) * smoothstep(0.4, -0.2, n[:, 1])
	toe_sc = (0.5 + 0.5 * np.cos(np.hypot(x * 0, y) * 52.0)) * smoothstep(0.2, 0.8, up) * (lab == "toe")
	lc = mix(lc, C(v["scute"]), np.clip(scutes * 0.5 + toe_sc * 0.4 + mesh * 0.2, 0, 1))
	col = mix(col, lc, leg)
	col = mix(col, C(v["nail"]) * (0.9 + 0.15 * lit[:, None]), lab == "nail")
	# --- shaggy coat, painted along each hanging clump: pale base, warm band, dark tip
	shag = pt.soft_mask(["shag"], 0.03)
	t = np.where(pt.has_strand, pt.t, 0.2 - (z - 3.0) * 1.5)
	base = mix(C(v["root"]), C(v["band"]), smoothstep(-1.0, 0.0, t) * 0.8 + smoothstep(3.3, 2.6, z) * 0.2)
	base = mix(base, C(v["tip"]), smoothstep(0.3, 1.0, t) * 0.5)
	# continuous hanging streaks around the body (blend the locks into one shaggy coat)
	ang = np.arctan2(x, y + 0.15)
	streak = 0.5 + 0.5 * np.sin(ang * 46.0 + np.sin(z * 3.0) * 0.8)
	streak2 = 0.5 + 0.5 * np.sin(ang * 19.0 + 1.7 + z * 0.6)
	strands = 0.5 + 0.5 * np.sin(pt.u * 95.0 + np.sin(t * 2.5) * 1.2)
	sc = base * (0.80 + 0.10 * strands[:, None] + 0.10 * streak[:, None] + 0.06 * streak2[:, None])
	sc = sc * (0.9 + 0.14 * lit[:, None])
	# dark parting line down the middle of the back
	part = smoothstep(0.06, 0.0, np.abs(x)) * smoothstep(0.6, 0.9, up) * (z > 3.2)
	sc = mix(sc, C(v["part"]), part * 0.8)
	col = mix(col, sc, shag)
	# --- neck: sparse dark feathers over blue throat skin
	neck = pt.soft_mask(["neck"], 0.03) * (1 - shag)
	front = smoothstep(-0.2, 0.5, n[:, 1]) + smoothstep(0.5, 0.95, np.abs(n[:, 0])) * 0.6
	blue = np.clip(front, 0, 1) * smoothstep(3.9, 4.6, z) * smoothstep(-0.5, 0.3, n[:, 1])
	speck = 0.5 + 0.5 * np.sin(z * 38.0 + np.sin(x * 20.0) * 2.0) * np.sin(y * 30.0 + z * 9.0)
	nc = mix(C(v["neckf"]), C(v["neckf"]) * 1.25, speck * 0.5)
	nc = mix(nc, C(v["blue"]) * (0.9 + 0.12 * lit[:, None]), blue * (0.55 + 0.35 * (1 - speck)))
	nc = nc * (0.9 + 0.12 * lit[:, None])
	col = mix(col, nc, neck)
	# --- head: dark crown and nape, blue face skin around the ear and eye
	head = np.isin(lab, ["head", "eye"])
	face = smoothstep(0.4, 0.85, np.abs(n[:, 0])) * smoothstep(5.36, 5.2, z)
	hc = mix(C(v["head"]), C(v["blue"]) * 0.9, face * 0.75)
	hc = hc * (0.9 + 0.14 * lit[:, None])
	col = mix(col, hc, head)
	bk = pt.soft_mask(["beak"], 0.01)
	col = mix(col, C(v["beak"]) * (0.88 + 0.2 * lit[:, None]), bk)
	mouth = smoothstep(0.012, 0.0, np.abs(z - (5.142 - (y - 1.3) * 0.03))) * smoothstep(1.28, 1.34, y) * bk
	col = mix(col, C(v["beak"]) * 0.45, mouth * 0.8)
	for s in (-1, 1):
		d = np.linalg.norm((p - np.array([s * 0.05, 1.46, 5.215])) * np.array([1.4, 0.7, 1.4]), axis=1)
		col = mix(col, C(v["beak"]) * 0.5, smoothstep(0.022, 0.011, d) * bk)
	col = O.Painter.eye(pt, col, v, r=0.052)
	return pt.finish(col)


EMU = dict(
	species="Emu",
	voxel=0.027,
	target_tris=3050,
	bounds=((-1.25, -1.95, -0.05), (1.25, 1.85, 5.6)),
	body_w=(0.30, 0.75, 0.25, 0.70),
	neck_pts=NECK,
	bones=emu_bones,
	prims=emu_prims,
	feathers=emu_feathers,
	eyes=emu_eyes,
	eye_r=0.052,
	scale=0.72,
	paint=paint_emu,
	variants=EMU_VARIANTS,
	check_variant="Brown",
	squint_variants=("Pale", "Dark"),
	# eyelids (see ostrich.py add_lids): same squint shape as the ostrich
	lid_refine=O.OSTRICH["lid_refine"],
	lid_rs=O.OSTRICH["lid_rs"],
	lid_socket=O.OSTRICH["lid_socket"],
	lids=dict(O.OSTRICH["lids"], cover=-0.12, low=0.5),  # the emu's painted pupil sits low: the slit runs through its centre
	lid_shape=O.OSTRICH["lid_shape"],
	head_sel=lambda c: c.z > 4.85,
	back_y=-0.15,
	beak_y=1.25,
	head_z=5.2,
	height=5.4,
	size_ok=((5.1, 5.75), (2.7, 3.9), (1.3, 2.1)),
	clip=dict(
		scale=0.69,
		walk_speed=3.0,
		walk_g=dict(reach=0.92, heel=28, toe_off=22, lift=0.26, flex=70, curl=50, peak=0.42),
		walk_neck=(-5.0, 3.0, 0.0, 0.0),
		idle_neck=(0.0, 0.0, 0.0, 0.0),
		run_speed=14.0, run_frames=13, run_duty=0.30,
		run_g=dict(reach=1.05, heel=40, toe_off=34, lift=0.62, flex=105, curl=65, peak=0.38),
		run_pose=dict(pitch=-8, roll=3, yaw=3, tail=-6, neck=(-24, -6, 12, 16), spread=10, lift=6, flap=6, dz0=0.08, bob=0.12),
		flee_speed=20.0, flee_frames=12, flee_duty=0.27,
		flee_g=dict(reach=1.30, heel=46, toe_off=40, lift=0.72, flex=115, curl=75, peak=0.36),
		flee_pose=dict(pitch=-12, roll=3, yaw=4, tail=-12, neck=(-38, -14, 18, 26), spread=18, lift=10, flap=10, dz0=0.06, bob=0.15, jaw=-8),
		peck_z=0.03, hover_z=0.6, graze_pitch=40, graze_dz=0.55, graze_split=(0.27, 0.36, 0.30), peck_pitch=-72,
		startle_frames=30, kick_leg="R", startle_up=(10, 4, -6, 14),
		tired_neck=(-30, -56, -52, 72), tired_dz=0.20,
	),
	preview=dict(gap=4.0, action_frames=dict(Startle=(3, 7, 12, 15, 21), Flee=(0, 3, 6, 9), Struggle=(0, 5, 10, 17), Exhausted=(0, 9, 18, 40))),
)


if __name__ == "__main__":
	O.run(EMU)
