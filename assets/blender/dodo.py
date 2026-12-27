"""Farmerville dodo (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/dodo.py              # textures, models, clips, checks, Luau fields
    /tmp/bvenv/bin/python assets/blender/dodo.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/dodo.py --draft --views side,front --face 0   # quick look in /tmp/z6/Dodo

World 2, Gem Tunnels. Follows assets/blender/ANIMAL_SPEC.md (bird armature). The mesh, eyes, lids, export and checks come from
zone6_common.py (through gem_common.py), the bird's clips and leg and neck solving from bird_common.py (DodoAnimator tunes them).

Raphus cucullatus as today's science sees it: a sturdy, upright, pigeon-like ground bird, not the fat cartoon. 3.3 studs to the top
of the head. As shares of that height (skeletons and life restorations): hip 0.48, hock 0.2, body depth 0.37, body length 0.57,
bill 0.21 (longer than the head behind it), whole head with the bill 0.36, middle toe 0.16.

The plumage is real feathers of geometry: soft round-tipped vanes that hug the body in overlapping rows, longer and looser on the
rump, belly and thighs, short on the neck and the hood; pale flight feathers on the stubby wings and a tuft of curled plumes for a
tail. Each takes its picture (shaft and barbs) from a strip along the top of the texture. The bill is two shells, with a hollow
palate and a tongue between them. The face is bare to behind the eye.

Variants (colour only): Grey (the classic blue-grey), Brown, Dark, White (the pale one).

Clips (24 fps): Idle 72, Walk 26, Run 14, Graze 96, Startle 30 (once), Flee 12, Struggle 24, Exhausted 72, Squint 48 (once, lids only).
Ground speeds are printed at the end of a run (speeds() below).
"""

from __future__ import annotations

import math
import os
import sys
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import bird_common as bc  # noqa: E402
import fur_locks  # noqa: E402
import fur_tufts  # noqa: E402
import skin_detail as sk  # noqa: E402
import zone6_common as Z  # noqa: E402
from bird_common import Rx, Ry, Rz, chain_w, const_w, mix, pulse, rgb, rot_x, sd_ellipsoid, sd_roundcone, sd_sphere, smin, smoothstep, soft_ell, spline  # noqa: E402
from gem_common import SIDES, TAU, GemAnimal, main  # noqa: E402
from zone6_common import BODY, EYE, Part  # noqa: E402

UPPER, LOWER, TONGUE, WING = 4, 5, 6, 7  # kinds of vertices besides those in zone6_common
unit = fur_tufts._unit

LX = 0.285
HIP, KNEE, ANKLE, BALL = (-0.16, 1.58), (0.16, 1.22), (-0.20, 0.66), (0.04, 0.085)
NECK = [(0, 0.34, 1.96), (0, 0.63, 2.36), (0, 0.60, 2.88)]
HINGE = (0, 0.80, 2.93)  # of the lower bill
TIP = (0, 1.635, 2.70)  # the hook of the bill
# The bill: top and bottom (y, z) and half the width of each slice.
BILL = [((0.80, 3.16), (0.80, 2.93), 0.125), ((0.95, 3.14), (0.95, 2.925), 0.140), ((1.08, 3.095), (1.08, 2.905), 0.127), ((1.21, 3.055), (1.21, 2.885), 0.110),
	((1.33, 3.04), (1.325, 2.872), 0.104), ((1.45, 3.043), (1.42, 2.868), 0.107), ((1.565, 3.008), (1.49, 2.862), 0.102), ((1.645, 2.935), (1.535, 2.832), 0.084),
	((1.675, 2.845), (1.568, 2.775), 0.058), ((1.666, 2.765), (1.592, 2.73), 0.034), ((1.645, 2.71), (1.612, 2.70), 0.014)]
UNDER = [((0.82, 2.937), (0.82, 2.82), 0.112), ((0.96, 2.937), (0.96, 2.785), 0.131), ((1.09, 2.917), (1.09, 2.766), 0.119), ((1.21, 2.898), (1.21, 2.763), 0.104),
	((1.32, 2.885), (1.32, 2.767), 0.098), ((1.40, 2.881), (1.40, 2.773), 0.095), ((1.455, 2.877), (1.455, 2.785), 0.082), ((1.495, 2.862), (1.49, 2.803), 0.056),
	((1.512, 2.845), (1.51, 2.822), 0.022)]


def torso_sdf(P):
	d = sd_ellipsoid(P, (0, -0.13, 1.64), (0.54, 0.84, 0.56), rot_x(16))
	d = smin(d, sd_ellipsoid(P, (0, 0.27, 1.78), (0.45, 0.42, 0.50)), 0.25)
	d = smin(d, sd_ellipsoid(P, (0, -0.10, 1.32), (0.43, 0.52, 0.32)), 0.22)
	return smin(d, sd_ellipsoid(P, (0, -0.72, 1.62), (0.33, 0.33, 0.32)), 0.22)


def side_x(y, z):
	"""How wide the trunk is there."""
	x = np.linspace(0, 1, 2001)
	d = torso_sdf(np.stack([x, np.full(2001, y), np.full(2001, z)], 1))
	return float(x[np.argmax(d > 0)])


WING_LINE = [(0.38, 1.94), (0.08, 1.80), (-0.24, 1.70)]  # shoulder, wrist, tip of the hand (y, z)
WING_LINE = [np.array([side_x(y, z) + o, y, z]) for (y, z), o in zip(WING_LINE, (0.0, 0.06, 0.085))]


def loft(rings):
	"""A closed shell through rings of points, and its faces, outwards."""
	n = len(rings[0])
	V = np.concatenate(rings)
	F = []
	for i in range(len(rings) - 1):
		for j in range(n):
			k = (j + 1) % n
			F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
	F += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
	vol = 0.0
	for f in F:
		for a, b in zip(f[1:], f[2:]):
			vol += np.dot(V[f[0]], np.cross(V[a], V[b]))
	return V, F if vol > 0 else [f[::-1] for f in F]


def bill_rings(slices, up):
	"""up: the upper bill, domed above and hollow below (the palate); else the lower one, a trough."""
	out = []
	for (ty, tz), (by, bz), w in slices:
		T, B = np.array([0, ty, tz]), np.array([0, by, bz])
		edge, crown = (B, T) if up else (T, B)
		D = crown - edge
		a = np.linspace(-1, 1, 9 if up else 7) * math.pi / 2
		x = w * np.sign(a) * np.abs(np.sin(a)) ** (0.85 if up else 0.8)
		h = np.cos(a) ** (0.72 if up else 0.62)
		ring = [edge + np.array([xx, 0, 0]) + D * hh for xx, hh in zip(x, h)]
		for xx, hh in ((0.72, 0.18), (0.0, 0.34), (-0.72, 0.18)):  # the inside
			ring.append(edge + np.array([xx * w, 0, 0]) + D * hh)
		out.append(np.array(ring))
	return out


def neck_t(P):
	"""0 at the foot of the neck, 1 at the skull."""
	a, b = bc.seg_t(P, NECK[0], NECK[1]), bc.seg_t(P, NECK[1], NECK[2])
	return 0.45 * a + 0.55 * b


# ---------------------------------------------------------------------------
# Motion
# ---------------------------------------------------------------------------

class DodoAnimator(bc.Animator):
	JAW = 19.0  # degrees, the widest the bill opens
	DROOP = 30.0  # degrees the toes may hang from the shank; any further and the hind claw runs into it

	def solve_leg(self, basis, P, s, leg, F, theta):
		super().solve_leg(basis, P, s, leg, F, theta)
		a = math.degrees(basis[leg["toe"]].to_euler().x)
		self.droop = min(getattr(self, "droop", 0.0), a)
		if a < -self.DROOP:
			basis[leg["toe"]] = Rx(-self.DROOP - 0.15 * min(-a - self.DROOP, 40.0)).to_4x4()

	def body(self, clip, f):
		b, h, legs = super().body(clip, f)
		if clip != "Graze":  # the kit's birds open their small beaks up to 32 degrees
			h["jaw"] = -self.JAW * min(1.0, max(0.0, -h["jaw"]) / 30) ** 0.8
		return b, h, legs

	def clip_idle(self, b, h, t, f):
		super().clip_idle(b, h, t, f)
		h["roll"] *= 0.8
		s = math.sin(TAU * t)
		R, v = b["Hips"]
		b["Hips"] = (Ry(1.6 * s) @ R, v)  # eases its weight from foot to foot

	def clip_walk(self, b, h, t, f):
		super().clip_walk(b, h, t, f)
		h["pitch"] = 4 + 1.5 * math.cos(TAU * 2 * (t - 0.1))

	def taller(self, b, up):
		"""Runs on longer legs than the kit's birds, which crouch."""
		R, v = b["Hips"]
		b["Hips"] = (R, v + Vector((0, 0, up * self.leglen)))

	def small_wings(self, b, open_, beat, t):
		"""Held out from the sides, stiff and small; the hands flutter behind the arms."""
		fl = math.sin(TAU * 2 * t)
		self.wings(b, dict(lift=52 * open_, unfold=30 * open_, flap=beat * fl, droop=-6 * open_), lowerL=8 * open_ + 0.7 * beat * math.sin(TAU * 2 * t - 1.0))

	def clip_run(self, b, h, t, f):
		super().clip_run(b, h, t, f)
		self.taller(b, 0.06)
		self.small_wings(b, 0.9, 12, t)
		h["jaw"] = -4

	def clip_flee(self, b, h, t, f):
		super().clip_flee(b, h, t, f)
		self.taller(b, 0.08)
		self.small_wings(b, 1.15, 26, t)
		h["jaw"] = -13 - 5 * math.cos(TAU * 2 * t)

	def clip_graze(self, b, h, t, f):
		"""Finds a fallen fruit, eyes it with one eye, picks it up in the hook of the bill, tosses its head back and swallows. Twice."""
		A = self.A
		k = lambda pts: spline(f, pts, 96)
		down = k([(0, 0), (5, 0.03), (13, 0.8), (19, 0.8), (22, 1.0), (24, 1.0), (30, 0.42), (35, 0.1), (46, 0.06), (52, 0.12), (60, 0.82), (66, 0.82),
			(69, 1.0), (71, 1.0), (77, 0.4), (82, 0.06), (92, 0.0)])
		down = min(max(down, 0.0), 1.0)
		lean = min(max(k([(0, 0), (4, 0.04), (13, 0.95), (24, 1.0), (33, 0.35), (40, 0.12), (50, 0.15), (60, 0.95), (71, 1.0), (80, 0.3), (88, 0.03), (94, 0)]), 0), 1)
		toss = k([(0, 0), (30, 0), (36, 1), (42, 0.75), (47, 0), (76, 0), (83, 1), (88, 0.75), (93, 0)])
		gulp = pulse(t, 41 / 96, 0.035) + pulse(t, 87.5 / 96, 0.035)
		b["Hips"] = (Rx(A["graze_pitch"] * lean), (0, 0, -A["graze_drop"] * self.leglen * lean))
		b["Chest"] = (Rx(0.3 * A["graze_pitch"] * lean), None)
		tip = self.bird.TIP0
		ty = tip.y + (A["peck_y"] - tip.y) * down - 0.16 * toss
		tz = tip.z + (A["peck_z"] - tip.z) * down + 0.26 * toss - 0.03 * gulp
		cock = k([(0, 0), (10, 0), (15, 17), (18, 17), (21, 0), (58, 0), (62, -17), (65, -17), (68, 0)])
		look = k([(0, 0), (46, 0), (50, 16), (55, 16), (59, 0)])
		jaw = k([(0, 0), (18, 0), (21, 13), (23, 13), (25, 3.5), (32, 3.5), (35, 15), (38, 6), (40, 0), (42, 4), (44, 0), (65, 0), (68, 13), (70, 13), (72, 3.5), (79, 3.5),
			(82, 15), (85, 6), (87, 0), (89, 4), (91, 0)])
		h.update(abs=(ty, tz), pitch=A["peck_pitch"] * down + 24 * toss, yaw=0.4 * look, hyaw=0.6 * look, roll=cock, jaw=-max(jaw, 0))
		self.wings(b, dict(lift=5 * lean, droop=-4 * lean))
		self.tail(b, 12 * lean + 8 * gulp, 5 * lean, yaw=7 * pulse(t, 0.5, 0.07) * math.sin(TAU * f / 5))
		return {}

	def clip_startle(self, b, h, t, f):
		super().clip_startle(b, h, t, f)
		for s in ("WingL", "WingR"):  # stubby wings can't swing as high as a hen's
			R, v = b[s + "_Upper"]
			b[s + "_Upper"] = (Matrix.Identity(3).lerp(R, 0.8).to_quaternion().to_matrix(), v)
		# A heavy bird: a deep crouch and one low, short hop with the feet hanging under the body.
		k = lambda pts: spline(f, pts, 30)
		rise = k([(0, 0), (2, 0.02), (7, -0.15), (9, -0.13), (11, 0.08), (13, 0.30), (15, 0.37), (17, 0.29), (19, 0.05), (20, -0.02), (22, -0.13), (26, 0.01), (30, 0)])
		b["Hips"] = (b["Hips"][0], Vector((0, 0, rise)))
		air = k([(0, 0), (10, 0), (13, 1), (16, 1), (19, 0.1), (20, 0), (30, 0)])
		return {"air": dict(dy=-0.01 * air, dz=0.13 * air, th=-30 * air)}


# ---------------------------------------------------------------------------
# The bird
# ---------------------------------------------------------------------------

class Dodo(GemAnimal):
	SPECIES = "Dodo"
	VARIANTS = ["Grey", "Brown", "Dark", "White"]
	CLIPS = {"Idle": 72, "Walk": 26, "Run": 14, "Graze": 96, "Startle": 30, "Flee": 12, "Struggle": 24, "Exhausted": 72}
	WALK = dict(duty=0.62, exc=0.72, lift=0.17, curl=45)
	RUN = dict(duty=0.40, exc=1.05, lift=0.26, curl=55)
	FLEE = dict(duty=0.34, exc=1.25, lift=0.30, curl=60)
	GAITS = {"Walk": WALK, "Run": RUN, "Flee": FLEE}
	LEGS = {s: (f"Leg{s}_Lower", f"Leg{s}_Foot", f"Leg{s}_Toe") for s in SIDES}
	SOLE = 0.6
	VOXEL = 0.02
	TRIS = 2050
	MAX_TRIS = 9000
	TEX_RES, MAX_KB = 1024, 3072
	LO, HI = (-0.95, -1.45, -0.06), (0.95, 2.05, 4.2)
	SIZE = ((1.0, 1.6), (2.4, 3.2), (3.15, 3.45))
	EYE = dict(r=0.062, sink=0.62, origin=(0.03, 0.80, 3.065), aim=(1, 0.12, 0.06), gaze=(0.86, 0.5, 0.05))
	LID = dict(open=46, low=-48, close=40, low_close=18, angry=12)
	LID_KIT = dict(cover=0.44, rise=0.3, angry=12, thick=(1.11, 1.045), strip=0.6)  # the upper lid closes over the lower one
	IRIS = 60
	SQUINT_COVER = (0.36, 0.72)  # the slit runs through the pupil, so it stays in view
	NECK = dict(at=(0, 0.63, 2.55), axis=(0, 0.0, 1.0), reach=0.6)
	SNOUT_Y, SNOUT_MAX = 1.6, 0.12
	START_AIR = 0.2
	HEAD_LOOK = (0, 0.2, -0.12, 1.45)
	A = dict(bc.Bird.A)
	A.update(bob=0.72, bob_hold=0.58, waddle=6.0, waddle_yaw=4.0, sway=0.045, hop=0.62, scratch=False, peck_y=1.2, peck_pitch=-58.0, peck_z=0.03,
		graze_pitch=-34.0, graze_drop=0.16, neck_walk=(0.03, 0.0), tail_up=0.8, run_pitch=0.0, flee_pitch=-3.0,
		run_head=(0.08, -0.05, 4.0), flee_head=(0.15, -0.11, 4.0))

	COATS = {
		"Grey": dict(mantle=rgb(104, 114, 130), mantle_e=rgb(150, 160, 174), breast=rgb(134, 142, 154), breast_e=rgb(178, 184, 192), down=rgb(164, 168, 174), down_e=rgb(204, 206, 208),
			hood=rgb(84, 92, 106), hood_e=rgb(120, 128, 142), plume=rgb(236, 230, 214), skin=rgb(186, 164, 142), fold=rgb(140, 118, 104), bill=rgb(214, 196, 150), blush=rgb(196, 150, 116),
			horn=rgb(74, 62, 54), leg=rgb(216, 166, 66), claw=rgb(62, 52, 46), iris=rgb(232, 210, 140), lid=rgb(194, 172, 146)),
		"Brown": dict(mantle=rgb(116, 84, 58), mantle_e=rgb(168, 130, 92), breast=rgb(150, 114, 80), breast_e=rgb(198, 162, 122), down=rgb(186, 154, 118), down_e=rgb(222, 198, 166),
			hood=rgb(92, 66, 48), hood_e=rgb(134, 100, 72), plume=rgb(242, 228, 200), skin=rgb(190, 158, 128), fold=rgb(142, 108, 86), bill=rgb(206, 180, 122), blush=rgb(190, 132, 90),
			horn=rgb(70, 50, 38), leg=rgb(222, 158, 62), claw=rgb(58, 44, 36), iris=rgb(240, 196, 92), lid=rgb(228, 200, 164)),
		"Dark": dict(mantle=rgb(50, 50, 60), mantle_e=rgb(88, 90, 104), breast=rgb(66, 66, 76), breast_e=rgb(108, 108, 120), down=rgb(88, 86, 94), down_e=rgb(132, 130, 138),
			hood=rgb(40, 40, 48), hood_e=rgb(72, 72, 84), plume=rgb(212, 206, 196), skin=rgb(132, 120, 114), fold=rgb(92, 80, 78), bill=rgb(178, 164, 130), blush=rgb(150, 116, 98),
			horn=rgb(42, 36, 36), leg=rgb(196, 154, 74), claw=rgb(40, 34, 32), iris=rgb(240, 214, 116), lid=rgb(190, 176, 160)),
		"White": dict(mantle=rgb(208, 194, 168), mantle_e=rgb(236, 226, 206), breast=rgb(222, 210, 188), breast_e=rgb(243, 235, 219), down=rgb(232, 223, 206), down_e=rgb(248, 243, 232),
			hood=rgb(200, 182, 152), hood_e=rgb(230, 216, 192), plume=rgb(255, 251, 240), skin=rgb(224, 190, 164), fold=rgb(186, 142, 120), bill=rgb(238, 214, 158), blush=rgb(226, 166, 128),
			horn=rgb(118, 88, 64), leg=rgb(236, 180, 88), claw=rgb(108, 84, 66), iris=rgb(222, 178, 82), lid=rgb(196, 152, 126)),
	}

	# -- skeleton --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.4, 0), None),
			"Hips": ((0, -0.28, 1.56), (0, 0.02, 1.66), "Root"),
			"Spine": ((0, 0.02, 1.66), (0, 0.2, 1.78), "Hips"),
			"Chest": ((0, 0.2, 1.78), (0, 0.36, 1.92), "Spine"),
			"Neck": (NECK[0], NECK[1], "Chest"),
			"Neck2": (NECK[1], NECK[2], "Neck"),
			"Head": (NECK[2], (0, 0.95, 3.02), "Neck2"),
			"Jaw": (HINGE, (0, 1.4, 2.84), "Head"),
		}
		a, w, t = WING_LINE
		for s, sx in SIDES.items():
			m = np.array([sx, 1, 1])
			B[f"Wing{s}_Upper"] = (tuple(a * m), tuple(w * m), "Chest")
			B[f"Wing{s}_Lower"] = (tuple(w * m), tuple(t * m), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.2, *HIP), (x, *KNEE), "Hips")
			B[f"Leg{s}_Lower"] = ((x, *KNEE), (x, *ANKLE), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, *ANKLE), (x, *BALL), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, *BALL), (x, 0.5, 0.06), f"Leg{s}_Foot")
		B["Tail1"] = ((0, -0.86, 1.70), (0, -1.02, 1.80), "Hips")
		B["Tail2"] = ((0, -1.02, 1.80), (0, -1.2, 1.86), "Tail1")
		return B

	# -- shape --
	def parts(self):
		parts = []
		self.claws = []  # where each claw begins, and the way it points

		def add(name, sdf, k, w, region, tau=0.02):
			parts.append(Part(name, sdf, k, w, region, tau))

		def torso_w(P):
			y = P[:, 1] + 0.35 * (P[:, 2] - 1.65)
			wh, wc = smoothstep(0.08, -0.35, y), smoothstep(-0.02, 0.32, y)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}
		add("torso", torso_sdf, 0, torso_w, "torso", 0.05)
		nw = chain_w([*NECK, (0, 0.72, 3.02)], ["Neck", "Neck2", "Head"], blend=0.4, start="Chest")
		n0, n1, n2 = NECK
		add("neck", lambda P: smin(sd_roundcone(P, n0, n1, 0.29, 0.195), sd_roundcone(P, n1, n2, 0.195, 0.158), 0.1), 0.16, nw, "neck", 0.04)
		H = const_w(Head=1)
		add("skull", lambda P: sd_ellipsoid(P, (0, 0.70, 3.035), (0.178, 0.25, 0.212), rot_x(-6)), 0.09, H, "head")
		add("face", lambda P: sd_ellipsoid(P, (0, 0.85, 2.972), (0.160, 0.185, 0.208)), 0.06, H, "head")

		def cuff(P):
			"""The skin ends in a soft rim round the root of the bill."""
			q = (np.abs(P[:, 0]) / 0.158) ** 2.4 + (np.abs(P[:, 2] - 2.962 + 0.12 * (P[:, 1] - 0.95)) / 0.184) ** 2.4
			return bc.smax((q ** (1 / 2.4) - 1) * 0.15, np.abs(P[:, 1] - 0.88) - 0.105, 0.05)
		add("cuff", cuff, 0.09, H, "head")
		for sx in SIDES.values():  # a low brow
			add("brow", (lambda sx: lambda P: sd_roundcone(P, (sx * 0.105, 0.70, 3.165), (sx * 0.098, 0.88, 3.15), 0.045, 0.034))(sx), 0.05, H, "head")
		for s, sx in SIDES.items():
			x = sx * LX
			lo, ft, toe = (f"Leg{s}_{n}" for n in ("Lower", "Foot", "Toe"))
			knee, ank, ball = (x, 0.10, 1.16), (x, *ANKLE), (x, *BALL)
			lw = chain_w([knee, ank, ball], [lo, ft], blend=0.25)
			add("thigh", (lambda x: lambda P: sd_ellipsoid(P, (x, 0.0, 1.27), (0.21, 0.30, 0.32), rot_x(-14)))(x), 0.14, const_w(**{lo: 0.6, "Hips": 0.4}), "leg", 0.05)
			add("drum", (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.17, 0.094))(knee, ank), 0.08, lw, "leg")
			add("hock", (lambda b: lambda P: sd_ellipsoid(P, b, (0.088, 0.10, 0.10)))(ank), 0.05, const_w(**{lo: 0.5, ft: 0.5}), "scale")
			add("shank", (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.078, 0.074))(ank, ball), 0.04, lw, "scale")
			add("pad", (lambda x: lambda P: sd_ellipsoid(P, (x, 0.05, 0.07), (0.095, 0.115, 0.082)))(x), 0.05, const_w(**{ft: 0.45, toe: 0.55}), "scale")
			for ang, L in ((0, 0.44), (35 * sx, 0.36), (-25 * sx, 0.34), (180 - 12 * sx, 0.20)):
				a = math.radians(ang)
				d = np.array([math.sin(a), math.cos(a), 0])
				p0 = np.array([x, 0.05, 0.066]) + d * 0.03
				p1, p2, p3 = p0 + d * L * 0.5 + (0, 0, 0.004), p0 + d * L + (0, 0, -0.012), p0 + d * (L + 0.11) + (0, 0, -0.045)
				self.claws.append((p2 + d * 0.012, unit(p3 - p2)))
				w = const_w(**{toe: 1})  # (the hind toe too: it stays flat on the ground with the others)
				tw = chain_w([tuple(p0), tuple(p2)], [toe], blend=0.3, start=ft) if abs(ang) < 90 else w

				def toe_sdf(P, p0=p0, p1=p1, p2=p2):  # a knuckle in the middle, a fleshy pad at the end
					return smin(sd_roundcone(P, p0, p1, 0.062, 0.054), sd_roundcone(P, p1, p2, 0.050, 0.048), 0.02)
				add("toe", toe_sdf, 0.03, tw, "scale", 0.012)
				add("claw", (lambda a, b: lambda P: sd_roundcone(P, a, b, 0.038, 0.016))(p2 + (0, 0, 0.014), p3 + (0, 0, 0.014)), 0.006, w, "claw", 0.01)
		return parts

	def shells(self):
		"""The bill, the tongue and the wings: (kind, vertices, faces, weights)."""
		out = [(UPPER, *loft(bill_rings(BILL, True)), const_w(Head=1)), (LOWER, *loft(bill_rings(UNDER, False)), const_w(Jaw=1))]
		rings = []
		for y, z, w, h in ((0.90, 2.884, 0.052, 0.02), (1.02, 2.886, 0.062, 0.024), (1.16, 2.876, 0.056, 0.022), (1.28, 2.868, 0.042, 0.018), (1.36, 2.862, 0.018, 0.010)):
			a = np.arange(8) * TAU / 8
			rings.append(np.stack([w * np.cos(a), np.full(8, y), z + h * np.sin(a) - 0.012 * (np.abs(np.cos(a)) < 0.1) * (np.sin(a) > 0)], 1))
		out.append((TONGUE, *loft(rings), const_w(Jaw=1)))
		a, w, t = WING_LINE
		for s, sx in SIDES.items():
			m = np.array([sx, 1, 1])
			pts = [a + (a - w) * 0.12 - (0.05, 0, 0), a, (a + w) / 2 + (0.02, 0, 0), w, (w + t) / 2, t + (t - w) * 0.1]
			rings = []
			for p, wide, thick in zip(pts, (0.05, 0.125, 0.16, 0.16, 0.115, 0.03), (0.03, 0.055, 0.05, 0.042, 0.032, 0.014)):
				up = unit(np.array([-0.16, 0.5, 0.86]))
				out_ = unit(np.cross(unit(w - a), up))
				out_ = out_ * np.sign(out_[0])
				q = np.arange(10) * TAU / 10
				rings.append((p + np.outer(np.cos(q) * wide, up) + np.outer(np.sin(q) * thick, out_)) * m)
			out.append((WING, *loft(rings), self.wing_w(s)))
		return out

	def wing_w(self, s):
		m = np.array([SIDES[s], 1, 1])
		return chain_w([p * m for p in WING_LINE], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

	def build_mesh(self):
		ob = super().build_mesh()
		me = ob.data
		V = [v.co[:] for v in me.vertices]
		F = [tuple(p.vertices) for p in me.polygons]
		for e in self.eyes.values():
			V, F = self.eye_rim(e, V, F)
		self.fixed = []  # (first, last vertex, weights) of what isn't skinned from the distance field
		for kind, v, f, w in self.shells():
			n = len(V)
			V += [tuple(map(float, q)) for q in v]
			F += [tuple(n + i for i in q) for q in f]
			self.fixed.append((n, len(V), w))
			self.kind = np.append(self.kind, np.full(len(v), kind))
			self.side = np.append(self.side, np.full(len(v), ""))
		new = bpy.data.meshes.new("Body")
		new.from_pydata(V, [], F)
		new.shade_smooth()
		ob.data = new
		bpy.data.meshes.remove(me)
		new.name = "Body"
		return ob

	def eye_mesh(self, e):
		"""The lids' turned-in edge stops just short of the ball, so that its facets don't cut through the lash line."""
		V, F, K = super().eye_mesh(e)
		r = e["r"]
		for i, k in enumerate(K):
			q = V[i] - e["c"]
			if k in (Z.LID_UP, Z.LID_LOW) and np.linalg.norm(q) < 1.02 * r:
				V[i] = e["c"] + q * 1.027 / 1.005
		return V, F, K

	def eye_rim(self, e, V, F):
		"""A round fleshy rim of skin about the eye in place of the coarse faces there. The lids slide out from under it."""
		r, c, n = e["r"], e["c"], 18
		aim = unit(np.array(self.EYE["aim"]) * (e["sx"], 1, 1))
		s = unit(np.cross((0, 0, 1.0), aim))
		up = np.cross(aim, s)
		q = np.array(V) - c
		flat = np.stack([q @ s, q @ up], 1) / r
		near = (q @ aim > -2.2 * r) & (np.linalg.norm(q, axis=1) < 12 * r)

		def far(T):
			"""How far a flat triangle is from the middle."""
			d, inside = [], []
			for a, b in zip(T, np.roll(T, -1, 0)):
				t = np.clip(-a @ (b - a) / max((b - a) @ (b - a), 1e-12), 0, 1)
				d.append(np.linalg.norm(a + t * (b - a)))
				inside.append(a[0] * b[1] - a[1] * b[0] > 0)
			return 0.0 if len(set(inside)) == 1 else min(d)
		out = [self.kind[f[0]] == BODY and all(near[i] for i in f) and far(flat[list(f)]) < 1.42 for f in F]
		tree = BVHTree.FromPolygons([tuple(map(float, v)) for v in V], [f for f, o in zip(F, out) if o])
		edges = {(f[i], f[(i + 1) % len(f)]) for f, o in zip(F, out) if o for i in range(len(f))}
		after = {a: b for a, b in edges if (b, a) not in edges}
		loop = [next(iter(after))]
		while after[loop[-1]] != loop[0]:
			loop.append(after[loop[-1]])
		assert len(loop) == len(after), "the hole round the eye isn't one loop"
		F = [f for f, o in zip(F, out) if not o]
		phi = np.arange(n) * TAU / n
		rings = []
		for d, lift in ((1.36, 0.0), (1.05, 0.06), (0.80, 0.06), (0.775, None)):
			ring = []
			for a in phi:
				o = c + r * d * (math.cos(a) * s + math.sin(a) * up)
				hit = tree.ray_cast(Vector(o + 4 * r * aim), Vector(-aim))[0]
				top = (np.array(hit) - o) @ aim / r
				top = 0.42 if lift is None else max(top + lift, math.sqrt(max(1.15 ** 2 - d * d, 0)))
				ring.append(len(V))
				V.append(tuple(map(float, o + r * top * aim)))
			rings.append(ring)
		self.kind = np.append(self.kind, np.zeros(4 * n, int))
		self.side = np.append(self.side, np.full(4 * n, ""))
		for A, B in zip(rings, rings[1:]):
			F += [(A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]) for i in range(n)]
		# The hole's edge to the outer ring: triangles between the two, whichever is behind steps on.
		ang = lambda i: math.atan2(flat[i][1], flat[i][0])
		if sum((ang(b) - ang(a) + math.pi) % TAU - math.pi for a, b in zip(loop, loop[1:] + loop[:1])) < 0:
			loop = loop[::-1]
		k = min(range(len(loop)), key=lambda i: abs((ang(loop[i]) + math.pi) % TAU - math.pi))
		loop = loop[k:] + loop[:k]
		turn = [ang(loop[0])]
		for a, b in zip(loop, loop[1:] + loop[:1]):
			turn.append(turn[-1] + (ang(b) - ang(a) + math.pi) % TAU - math.pi)
		i = j = 0
		while i < len(loop) or j < n:
			a, b = loop[i % len(loop)], rings[0][j % n]
			c1, c2 = (np.linalg.norm(np.subtract(V[loop[(i + 1) % len(loop)]], V[b])), np.linalg.norm(np.subtract(V[a], V[rings[0][(j + 1) % n]])))
			ahead = turn[min(i + 1, len(loop))] - (j + 1) * TAU / n  # the shorter edge, as long as neither side runs far ahead
			if j == n or (i < len(loop) and ahead < 0.9 and (c1 < c2 or ahead < -0.9)):
				i += 1
				F.append((a, loop[i % len(loop)], b))
			else:
				j += 1
				F.append((a, rings[0][j % n], b))
		used = np.zeros(len(V), bool)
		used[[i for f in F for i in f]] = True
		new = np.cumsum(used) - 1
		self.kind, self.side = self.kind[used], self.side[used]
		return [v for v, u in zip(V, used) if u], [tuple(int(new[i]) for i in f) for f in F]

	def unwrap(self, ob):
		"""The lids' thin turned-in edge takes the colour of the lash line beside it: too thin for texels of its own."""
		super().unwrap(ob)
		me = ob.data
		uv = me.uv_layers.active.data
		lids = np.isin(self.kind, (Z.LID_UP, Z.LID_LOW))
		co = np.array([v.co[:] for v in me.vertices])
		lip = np.zeros(len(co), bool)
		for s, e in self.eyes.items():
			mine = lids & (self.side == s)
			lip |= mine & (np.linalg.norm(co - e["c"], axis=1) < 1.035 * e["r"])
		at = {}  # for each edge of the shells: where its two ends lie in the texture, a little inside the shell's face
		for p in me.polygons:
			if lids[p.vertices[0]] and not lip[list(p.vertices)].any():
				mid = sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / len(p.loop_indices)
				ends = [(v, uv[i].uv.lerp(mid, 0.06)) for v, i in zip(p.vertices, p.loop_indices)]
				for (v, q), (w, t) in zip(ends, ends[1:] + ends[:1]):
					at[frozenset((v, w))] = {v: q, w: t}
		for p in me.polygons:
			if lids[p.vertices[0]] and lip[list(p.vertices)].any():
				outer = [v for v in p.vertices if not lip[v]]
				ends = at[frozenset(outer)]
				for v, i in zip(p.vertices, p.loop_indices):
					uv[i].uv = ends[v] if v in ends else ends[min(outer, key=lambda o: (co[o] - co[v]) @ (co[o] - co[v]))]

	def uv_scale(self, c):
		if c[1] > 0.55 and c[2] > 2.7:
			return 1.9
		return 1.15 if c[2] < 0.85 else 0.6  # the trunk is hidden under its feathers

	# -- plumage --
	STRIP = 0.80  # the body's share of the texture's height; the feathers' pictures lie above it
	ROWS = ("mantle", "breast", "down", "hood", "plume", "flank")  # flank: between the mantle and the down
	CELLS = 8  # differently drawn feathers in each row

	def flow(self, P):
		"""The way the feathers lie: back and down over the body, down the neck, back over the crown."""
		x, y, z = P.T
		o = np.ones(len(P))
		back = np.stack([0.25 * x, -o, -0.42 * o], 1)
		breast = np.stack([0.5 * x, -0.3 * o, -o], 1)
		d = mix(back, breast, smoothstep(0.1, 0.55, y - 0.25 * (z - 1.9)))
		d = mix(d, np.stack([0.4 * x, -0.45 * o, -o], 1), smoothstep(1.45, 1.1, z))
		t = neck_t(P)
		neck = mix(np.stack([0 * o, -0.55 * o, -o], 1), np.stack([0 * o, -0.02 * o, -o], 1), smoothstep(0.3, 0.6, t))
		d = mix(unit(d), unit(neck), smoothstep(0.02, 0.25, t))
		crown = np.stack([0 * o, -o, -0.75 * o], 1)
		return unit(mix(unit(d), unit(crown), smoothstep(2.88, 3.05, z)))

	@staticmethod
	def hood_edge(z):
		"""Where the bare face begins: behind the eye, then forward under the corner of the bill."""
		bend = lambda v: 0.05 * np.logaddexp(0, v / 0.05)
		return 0.645 + 0.22 * bend(z - 3.0) + 1.05 * bend(2.95 - z)

	def feathered(self, P, region):
		"""1 where feathers grow: not on the face, the feet or under the folded wings."""
		y, z = P[:, 1], P[:, 2]
		face = np.isin(region, ["head", "neck"]) & (z > 2.72) & (y > self.hood_edge(z) + 0.04 * (sk.noise(P, 18) - 0.5))
		return ~face & ~np.isin(region, ["scale", "claw"]) & (z > 0.80)

	def sites(self, P, N):
		"""(chance, length, lie), and the row of pictures, how far the tips stand off and how untidy they are, per point."""
		x, y, z = P.T
		region = self.regions(P)
		t = neck_t(P)
		n = len(P)
		length, row, lift, stray = np.full(n, 0.22), np.zeros(n, int), np.full(n, 0.10), np.full(n, 0.13)

		mess = 0.22 * (sk.noise(P, 6.5) - 0.5) + 0.16 * (sk.noise(P, 31, 2) - 0.5)  # one colour runs into the next feather by feather

		def put(m, L, up, s):
			length[m], lift[m], stray[m] = L, up, s
		trunk = region == "torso"
		put(trunk & (y + 0.9 * (1.75 - z) > 0.5), 0.19, 0.12, 0.15)
		put(trunk & (z < 1.44), 0.25, 0.24, 0.26)
		put(trunk & (y < -0.62), 0.26, 0.20, 0.26)
		put(trunk & (y < -0.55) & (z < 1.62), 0.28, 0.27, 0.30)
		put(region == "leg", 0.21, 0.22, 0.26)
		neck = region == "neck"
		put(neck, 0.155, 0.12, 0.14)
		put(neck & (t > 0.35), 0.13, 0.12, 0.14)
		put(region == "head", 0.10, 0.13, 0.10)
		put(np.isin(region, ["head", "neck"]) & (z > 2.72) & (y > self.hood_edge(z) - 0.07), 0.085, 0.13, 0.22)  # small and soft where the face begins
		row[(y + 1.1 * (1.78 - z) + 1.2 * mess > 0.46) & (N[:, 1] > -0.35)] = 1
		low = z - 0.10 * np.minimum(y, 0) + 0.7 * mess
		row[(row == 0) & (low < 1.58)] = 5
		row[low < 1.40] = 2
		row[t + 1.3 * mess > np.where(N[:, 1] > 0.2, 0.36, 0.22)] = 3
		length = length * np.where((region == "leg") & (z < 1.0), 0.75, 1.0)
		ok = self.feathered(P, region).astype(float)
		m = np.stack([np.abs(x), y, z], 1)
		a, w, tip = WING_LINE
		d = np.minimum(np.linalg.norm(m - (a + bc.seg_t(m, a, w)[:, None] * (w - a)), axis=1), np.linalg.norm(m - (w + bc.seg_t(m, w, tip)[:, None] * (tip - w)), axis=1))
		ok *= d > 0.13
		return ok, length, self.flow(P), row, lift, stray

	def rasterize(self, ob, res):
		"""The feathers grow once the body has its UVs."""
		me = ob.data
		for c in me.uv_layers.active.data:  # frees the strip along the top
			c.uv = (c.uv[0], c.uv[1] * self.STRIP)
		raster = super().rasterize(ob, res)
		self.feathers = Feathers(self, me)
		self.feathers.body()
		self.feathers.wings()
		self.feathers.tail()
		ob.data = self.feathers.mesh()
		return raster

	def paint_all(self, raster, variant):
		K, M = raster[3], raster[2]
		self.kinds = K[M][K[M] != EYE]
		img = super().paint_all(raster, variant)
		C, res = dict(self.COATS[variant]), len(img)
		for e in ("", "_e"):
			C["flank" + e] = 0.5 * (C["mantle" + e] + C["down" + e])
		y0 = int(res * self.STRIP) + 1
		X, Y = np.meshgrid((np.arange(res) + 0.5) / res * self.CELLS, (np.arange(y0, res) + 0.5 - y0) / (res - y0) * len(self.ROWS))
		cell, r = np.floor(X).astype(int), np.minimum(np.floor(Y).astype(int), len(self.ROWS) - 1)
		u, v = X % 1.0, (Y % 1.0) * 2 - 1
		rng = np.random.default_rng(5)
		tone = rng.uniform(0.92, 1.07, (len(self.ROWS), self.CELLS))[r, cell]
		bow = rng.uniform(-0.12, 0.12, (len(self.ROWS), self.CELLS))[r, cell]
		w = v / 0.86 - bow * np.sin(math.pi * u)  # the shaft bends a little
		slant = u - 0.30 * np.abs(w)  # barbs run out and forward from the shaft
		seed = 13.7 * cell + 5.1 * r + 40 * (w > 0)
		q = np.stack([slant * 58 + seed, np.abs(w) * 1.1, seed], -1).reshape(-1, 3)
		barb = (0.6 * sk.noise(q, 1.0) + 0.4 * sk.noise(q * [2.3, 1, 1], 1.0, 3)).reshape(u.shape) - 0.5
		base = np.stack([C[n] for n in self.ROWS])[r]
		tip = np.stack([C.get(n + "_e", np.minimum(C["plume"] * 1.06, 1)) for n in self.ROWS])[r]
		soft = np.where(r == 2, 0.6, np.where(r == 4, 0.35, 1.0))
		c = base * (1 - 0.24 * soft * smoothstep(0.6, 0.1, u))[..., None]  # in the shade of the feather over it
		c = mix(c, tip, np.clip(0.38 * smoothstep(0.30, 1.05, np.hypot(np.clip(u - 0.12, 0, 1) * 0.98, 0.62 * np.abs(w)) + 0.25 * barb), 0, 1))
		c = c * (1 + np.where(r == 4, 0.42, 0.24) * barb)[..., None]
		shaft = smoothstep(0.11, 0.04, np.abs(w)) * smoothstep(1.0, 0.8, u)
		c = mix(c, base * 0.62, 0.12 * soft * shaft)
		img[y0:] = np.clip(c * tone[..., None], 0, 1)
		return img

	def skin(self, ob, arm):
		"""Each feather moves with the skin at its root."""
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices], np.float32)
		F = self.feathers
		roots = np.concatenate([co[:F.base], F.roots])
		kind, side = self.kind, self.side
		self.kind = np.append(np.where(kind > 3, EYE, kind), np.zeros(len(F.roots), int))
		self.side = np.append(np.where(kind > 3, "L", side), np.full(len(F.roots), ""))
		me.vertices.foreach_set("co", roots.astype(np.float32).ravel())
		super().skin(ob, arm)
		for i, j, w in self.fixed + F.fixed:
			ids = list(range(i, j))
			for g in ob.vertex_groups:
				g.remove(ids)
			W = w(roots[i:j].astype(float))
			total = sum(W.values())
			for b, a in W.items():
				for k in np.nonzero(a / total > 0.02)[0]:
					ob.vertex_groups[b].add([i + int(k)], float(a[k] / total[k]), "REPLACE")
		me.vertices.foreach_set("co", co.ravel())
		me.update()

	# -- paint --
	def paint(self, P, N, region, variant):
		C = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		nz = N[:, 2]
		K = self.kinds if len(getattr(self, "kinds", ())) == n else np.zeros(n, int)
		body = K == BODY
		tile = lambda c: np.tile(c, (n, 1))
		# Under the feathers of geometry: painted feathers in their shade.
		T = self.flow(P)
		side = np.arctan2(x, z - 1.5) * 0.5
		t, across, pick, under = sk.feathers(-y * 0.9 - 0.45 * z + 9, side + 9, 0.10, 0.12)
		base = mix(tile(C["mantle"]), C["breast"], smoothstep(0.2, 0.7, y - 0.6 * (z - 1.7)))
		base = mix(base, C["down"], smoothstep(1.62, 1.3, z))
		base = mix(base, C["hood"], smoothstep(0.25, 0.5, neck_t(P)))
		hair = sk.fur(P, N, T, 34, 0.16)
		col = base * (0.76 + 0.12 * pick + 0.22 * hair - 0.16 * under)[:, None]
		# Bare skin of the face: soft folds round the eye and the corner of the bill, a blush towards the bill.
		bare = body & np.isin(region, ["head", "neck"]) & (z > 2.70) & (y > self.hood_edge(z) - 0.08)
		skin = tile(C["skin"]) * (0.86 + 0.28 * sk.fbm(P, 5, 3))[:, None]
		e = np.linalg.norm((np.stack([np.abs(x), y, z], 1) - self.eyes["R"]["c"]) * (0.5, 1, 1), axis=1)
		wave = 0.012 * (sk.noise(P, 9) - 0.5)
		for r0, a in ((0.088, 0.35), (0.118, 0.16)):
			skin = mix(skin, C["fold"], a * smoothstep(0.013, 0.003, np.abs(e + wave - r0)) * smoothstep(0.02, -0.05, z - 3.06 + 0.3 * (y - 0.8)))
		skin = mix(skin, C["fold"], 0.35 * sk.folds(P, (0, 1.0, 0.25), 9) * smoothstep(3.02, 2.9, z))
		root = mix(C["skin"], C["blush"], 0.45)  # the same colour on both sides of the bill's root
		skin = mix(skin, root, smoothstep(0.84, 0.98, y))
		skin = mix(skin, C["hood"] * 0.92, smoothstep(0.035, -0.02, y - self.hood_edge(z) + 0.05 * (hair - 0.5)))  # thin down at the edge of the hood
		gape = smoothstep(0.012, 0.003, np.abs(z - 2.917 - 0.9 * np.clip(0.985 - y, 0, 1) ** 1.5 * (y < 0.985))) * smoothstep(0.885, 0.97, y)
		skin = mix(skin, C["fold"] * 0.6, 0.8 * gape)
		mouth = rgb(126, 52, 52)
		skin = mix(skin, mouth, smoothstep(0.972, 0.982, y) * smoothstep(0.086, 0.076, np.abs(z - 2.896)) * smoothstep(0.108, 0.098, np.abs(x) + 0.35 * np.maximum(2.865 - z, 0)))
		col = np.where(bare[:, None], skin, col)
		# Scaly legs: broad plates down the front, fine scales behind and on the toes.
		scale = body & (np.isin(region, ["scale", "claw"]) | ((region == "leg") & (z <= 0.80)))
		leg = tile(C["leg"])
		front = (0.35 + 0.65 * smoothstep(-0.2, 0.5, N[:, 1])) * smoothstep(0.12, 0.2, z)
		plate = (z / 0.062) % 1.0
		line = smoothstep(0.12, 0.0, np.minimum(plate, 1 - plate)) * front
		foot = z < 0.16
		r = np.hypot(np.abs(x) - LX, y - 0.05)
		q = (r / 0.055) % 1.0
		line = np.maximum(line, smoothstep(0.13, 0.0, np.minimum(q, 1 - q)) * foot * smoothstep(0.2, 0.6, nz) * (r > 0.09))
		border, tone = sk.cells(P, (22, 22, 17), 4)
		leg = leg * (0.94 + 0.05 * tone + 0.025 * smoothstep(0.0, 0.3, border))[:, None]  # (faint: no net of dots)
		leg = mix(leg, C["leg"] * 0.62, 0.55 * line)
		leg = mix(leg, C["leg"] * 0.72, 0.5 * smoothstep(0.0, -0.8, nz))
		col = np.where(scale[:, None], leg, col)
		claw = np.zeros(n, bool)
		for q, d in self.claws:
			o = P - q
			along = o @ d
			claw |= body & (along > 0) & (np.linalg.norm(o - along[:, None] * d, axis=1) < 0.07) & (along < 0.2)
		col = np.where(claw[:, None], tile(C["claw"]) * (0.9 + 0.35 * smoothstep(0.0, 0.9, nz))[:, None], col)
		# The bill: smooth and pale at the root, a heavy dark horny tip with a soft edge, fine growth lines.
		s = np.where(K == LOWER, y + 0.13, y) + 0.10 * (3.0 - z) * (K == UPPER)
		grain = sk.fur(P, N, (0, 1, -0.05), 26, 0.3, 3)
		bill = mix(tile(root), C["bill"], smoothstep(0.98, 1.16, y))
		bill = bill * (0.92 + 0.14 * grain)[:, None] * (0.93 + 0.10 * smoothstep(-0.4, 0.8, nz))[:, None]
		horn = mix(tile(C["horn"]), C["horn"] * 0.62 + C["bill"] * 0.38, 0.55 * smoothstep(1.62, 1.42, s)) * (0.86 + 0.28 * grain)[:, None]
		bill = mix(bill, horn, smoothstep(1.375, 1.435, s + 0.02 * (grain - 0.5)))
		bill = mix(bill, C["fold"], 0.22 * smoothstep(0.03, 0.0, np.abs(s - 1.10 - 0.25 * (3.0 - z))) * (K == UPPER) * smoothstep(2.93, 3.0, z))  # the old edge of the sheath
		slot = np.stack([np.abs(x), y, z], 1) - (0.098, 1.285, 2.945)  # nostril: a slanting oval slit far forward
		along = slot[:, 1] * 0.94 + slot[:, 2] * 0.34
		off = slot[:, 2] * 0.94 - slot[:, 1] * 0.34
		bill = mix(bill, C["horn"] * 0.45, 0.95 * smoothstep(1.15, 0.85, np.hypot(along / 0.052, off / 0.0145)) * (K == UPPER))
		inside = np.where(K == UPPER, nz < -0.35, nz > 0.35) & (y < np.where(K == UPPER, 1.52, 1.41)) & (np.abs(x) < 0.8 * np.interp(y, [b[0] for b, _, _ in BILL[:8]], [w for _, _, w in BILL[:8]]) - 0.006)
		col = np.where(((K == UPPER) | (K == LOWER))[:, None], bill, col)
		flesh = mix(tile(rgb(206, 124, 112)), mouth, smoothstep(1.2, 0.95, y))
		col = np.where((((K == UPPER) | (K == LOWER)) & inside)[:, None], flesh * (0.9 + 0.12 * grain)[:, None], col)
		tongue = mix(tile(rgb(222, 132, 122)), rgb(170, 78, 76), 0.6 * smoothstep(0.012, 0.003, np.abs(x)) * (nz > 0.3))
		col = np.where((K == TONGUE)[:, None], tongue, col)
		wing = K == WING
		col = np.where(wing[:, None], mix(tile(C["mantle"]), C["down"], smoothstep(0.3, -0.5, N[:, 0] * np.sign(x))) * (0.72 + 0.25 * hair)[:, None], col)
		occ = np.where(body, self.occlusion(P, N), 0)
		return col * ((0.95 + 0.07 * smoothstep(-0.3, 0.8, nz)) * (1 - 0.34 * occ))[:, None]

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=31, ring=62, ball=rgb(96, 74, 52), lid_rgb=self.COATS[variant]["lid"])

	# -- motion --
	def setup_animator(self):
		B = self.B
		legs = {}
		for s, sx in SIDES.items():
			ball, tip = Vector(B[f"Leg{s}_Foot"][1]), Vector(B[f"Leg{s}_Toe"][1])
			legs[s] = dict(sx=sx, up=f"Leg{s}_Upper", lo=f"Leg{s}_Lower", ft=f"Leg{s}_Foot", toe=f"Leg{s}_Toe", ball=ball, tip=Vector((tip.x, 0.60, 0.035)), g=ball.y)
		bird = SimpleNamespace(A=self.A, CLIPS=self.CLIPS, WALK=self.WALK, RUN=self.RUN, FLEE=self.FLEE, LEGS=legs, B=B, TIP0=Vector(TIP))
		self.anim = DodoAnimator(bird, bc.Rig(self.arm))

	def pose(self, clip, f):
		if clip == "Squint":
			return super().pose(clip, f)
		if getattr(self, "anim_of", None) is not self.arm:
			self.setup_animator()
			self.anim_of = self.arm
		return self.anim.pose(clip, f)

	def sheet(self, shots, w, h, cols, out, poser):
		def pose(clip, f):
			if clip == "Squint":  # it keys only the lids: put the rest of the body back first
				poser("Idle", 0)
			poser(clip, f)
		super().sheet(shots, w, h, cols, out, pose)

	def load(self, path, loc, yaw):
		if yaw:  # the lineup: keep all four in the frame
			loc = (loc[0] * 0.93 - 0.15, *loc[1:])
		arm, acts = super().load(path, loc, yaw)
		one_sided()
		return arm, acts

	def draft(self, args):
		build = self.build

		def build_one_sided(*a):
			build(*a)
			one_sided()
		self.build = build_one_sided
		super().draft(args)

	ACTION = (("Startle", (3, 7, 12, 16, 23), "side"), ("Flee", (0, 2, 5, 7, 9), "side"), ("Struggle", (3, 7, 12, 16, 20), "q"), ("Exhausted", (0, 9, 18, 36, 54), "q"))


def one_sided():
	"""Pictures only: draw the faces from the front alone, as Roblox does."""
	for m in bpy.data.materials:
		if m.node_tree and "one_sided" not in m and any(n.type == "TEX_IMAGE" for n in m.node_tree.nodes):
			m["one_sided"] = 1
			fur_locks.cull(m)


class Feathers:
	"""Grows the plumage on a finished, unwrapped body."""

	# A vane: (share of its length, share of its half width), from the sunk quill to the round tip.
	VANE = ((0.0, 0.0), (0.42, 1.0), (0.80, 0.70), (1.0, 0.04), (0.83, -0.64), (0.46, -1.0))

	def __init__(self, sp, me):
		self.sp, self.me = sp, me
		self.base = len(me.vertices)
		self.V, self.F, self.UV, self.N, self.roots, self.fixed = [], [], [], [], [], []
		self.count = 0
		self.rng = np.random.default_rng(12)

	def cell(self, row, u, w):
		"""UV of a point u along and w (-1..1) across a feather of that row."""
		sp = self.sp
		c = self.pick
		pad = 0.03
		return ((c + pad + (1 - 2 * pad) * u) / sp.CELLS, sp.STRIP + 0.003 + (0.997 - sp.STRIP) * (row + 0.5 + 0.43 * w) / len(sp.ROWS))

	def add(self, V, faces, uv, N, root):
		b = self.base + sum(len(v) for v in self.V)
		self.V.append(np.asarray(V))
		self.roots.append(np.broadcast_to(np.asarray(root, float), (len(V), 3)))
		for f in faces:
			self.F.append(tuple(b + i for i in f))
			self.UV += [uv[i] for i in f]
			self.N += [N[i] for i in f]
		self.count += len(faces)
		return b, b + len(V)

	def tree(self, keep):
		me = self.me
		polys = [tuple(p.vertices) for p in me.polygons if keep[p.vertices[0]]]
		return BVHTree.FromPolygons([v.co[:] for v in me.vertices], polys)

	# A downy one: three soft tips.
	DOWN = ((0.0, 0.0), (0.42, 0.95), (0.86, 0.88), (0.76, 0.38), (1.04, 0.08), (0.74, -0.34), (0.90, -0.84), (0.46, -0.95))
	VANE_FACES = ((0, 5, 1), (1, 5, 4), (1, 4, 2), (2, 4, 3))
	DOWN_FACES = ((0, 7, 1), (1, 7, 5), (1, 5, 3), (1, 3, 2), (3, 5, 4), (7, 6, 5))

	def vane(self, tree, P, N, T, L, wide, lift, row, soft=0.95, down=False):
		"""One soft feather lying on the surface: every point sits over the skin beneath it, higher towards the tip."""
		rng = self.rng
		self.pick = rng.integers(self.sp.CELLS)
		B = np.cross(N, T)
		bend = rng.normal(0, 0.10)
		V, NN = [], []
		form = [(u + rng.normal(0, 0.03) * (u > 0), w * rng.uniform(0.88, 1.12)) for u, w in (self.DOWN if down else self.VANE)]
		for u, w in form:
			p = P + T * (L * u) + B * (L * (wide * w + bend * u * u))
			loc, nrm, _, _ = tree.find_nearest(Vector(p))
			loc, nrm = np.array(loc), np.array(nrm)
			h = -0.012 if u == 0 else 0.010 + L * lift * (0.35 + 0.65 * u) * (1.0 if u < 1 else 0.92) - 0.10 * L * abs(w) * wide * 2 * (u < 0.7)
			on = np.linalg.norm(p - loc) < L * 0.6 and nrm @ N > 0.3
			V.append(loc + nrm * h if on else p + N * h)
			nrm = nrm if on else N
			NN.append(unit(nrm * soft + N * 0.15 + B * w * 0.22 + T * 0.22 * u))
		V = np.array(V)
		faces = list(self.DOWN_FACES if down else self.VANE_FACES)
		n = np.cross(V[faces[0][1]] - V[0], V[1] - V[0])
		if n @ N < 0:
			faces = [f[::-1] for f in faces]
		uv = [self.cell(row, min(u, 1), max(-1, min(1, w))) for u, w in form]
		return self.add(V, faces, uv, NN, P)

	def body(self):
		sp, rng, me = self.sp, self.rng, self.me
		mask = sp.kind == BODY
		extra = {}

		def sites(P, N):
			ok, length, lie, row, lift, stray = sp.sites(P, N)
			extra.update(P=P, row=row, lift=lift, stray=stray)
			return ok, length, lie
		S = fur_tufts.spread(me, mask, 1500, sites, rng, 0.398)
		at = {tuple(p): i for i, p in enumerate(extra["P"])}
		tree = self.tree(mask)
		for P, N, L, T in zip(S["P"], S["N"], S["length"], S["lie"]):
			i = at[tuple(P)]
			T = T + rng.normal(0, extra["stray"][i], 3)
			T = unit(T - (T @ N) * N)
			row = extra["row"][i]
			loose = extra["lift"][i] > 0.2
			self.vane(tree, P, N, T, L * rng.uniform(0.88, 1.18), rng.uniform(0.25, 0.31) if loose else rng.uniform(0.30, 0.36), extra["lift"][i] * rng.uniform(0.7, 1.35), row, down=loose)
		self.fringe(tree)
		print(f"Dodo: {len(S['P'])} body feathers", flush=True)

	def fringe(self, tree):
		"""Two rows of small feathers along the edge of the bare face, so the plumage laps over the skin in a soft line."""
		sp = self.sp
		reach = np.linspace(0.45, 0, 901)[:, None]
		for sx in SIDES.values():
			rng = self.rng = np.random.default_rng(21)  # the same on both sides
			for off, L, first in ((-0.045, 0.10, 0.5), (0.008, 0.078, 0.0)):
				last = None
				for a in np.radians(np.arange(2, 172, 1.0)):
					d = np.array([sx * math.sin(a), 0, math.cos(a)])
					p = np.array([0, 0.7, 2.96])
					for _ in range(4):
						line = p * (0, 1, 0) + (0, 0, 2.96) + reach * d
						p = line[int(np.argmax(sp.sdf(line) < 0))]
						p[1] = sp.hood_edge(p[2]) + off
					if p[2] < 2.76:
						break
					if last is not None and np.linalg.norm(p - last) < 0.043:
						continue
					if last is None and a < math.radians(2 + 12 * first):
						continue
					last = p
					q = p + (0, rng.normal(0, 0.007), 0)
					loc, nrm, _, _ = tree.find_nearest(Vector(q))
					N = np.array(nrm)
					T = sp.flow(np.array(loc)[None])[0] + rng.normal(0, 0.12, 3)
					T = unit(T - (T @ N) * N)
					self.vane(tree, np.array(loc), N, T, L * rng.uniform(0.88, 1.15), 0.36, 0.13 * rng.uniform(0.8, 1.3), 3)

	def blade(self, line, side, wide, row, weights, root, both=True):
		"""A free feather, seen from both sides: a ribbon along `line` that is `wide` across, along `side`."""
		self.pick = self.rng.integers(self.sp.CELLS)
		line, side = np.asarray(line), np.asarray(side)
		n = len(line)
		tang = unit(np.gradient(line, axis=0))
		up = unit(np.cross(side, tang))
		t = np.linspace(0, 1, n)
		V, uv, NN = [], [], []
		for i in range(n):
			for w in (-1, 0, 1):
				V.append(line[i] + side[i] * wide[i] * w + up[i] * 0.22 * wide[i] * (w == 0))
				uv.append(self.cell(row, t[i], w))
				NN.append(unit(up[i] + 0.35 * w * side[i]))
		faces = []
		for i in range(n - 1):
			for j in range(2):
				a, b, c, d = 3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3
				faces += [(a, b, c), (a, c, d)]
		V = np.array(V)
		f = faces[2 * (n // 2) * 2 - 4]
		if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]) @ up[n // 2] < 0:
			faces = [g[::-1] for g in faces]
		pos = V if root is None else np.broadcast_to(root, V.shape)
		for flip in (False, True) if both else (False,):
			i, j = self.add(V - (0.004 * np.repeat(up, 3, 0) if flip else 0), [g[::-1] for g in faces] if flip else faces, uv, [-q for q in NN] if flip else NN, root if root is not None else (0, 0, 0))
			self.roots[-1] = pos
			self.fixed.append((i, j, weights))

	def wings(self):
		"""Small coverts over the arm and a few short pale flight feathers beyond the hand."""
		sp, rng, me = self.sp, self.rng, self.me
		a, w, tip = WING_LINE
		sides = np.array([sp.kind[i] == WING for i in range(self.base)])
		co = np.array([v.co[:] for v in me.vertices])
		for s, sx in SIDES.items():
			rng = self.rng = np.random.default_rng(30)  # the same on both sides
			m = np.array([sx, 1, 1])
			mask = sides & (co[:, 0] * sx > 0)
			tree = self.tree(mask)
			fwd, W = unit(w - a), sp.wing_w(s)
			up = unit(np.array([-0.16, 0.5, 0.86]))
			out = unit(np.cross(fwd, up))
			out = out * np.sign(out[0])
			for r, (u0, n) in enumerate(((0.84, 5), (0.62, 6), (0.40, 6), (0.18, 5), (-0.04, 4))):
				for i in range(n):
					v = (i / (n - 1) - 0.5) * 2 * 0.88
					u = u0 + 0.03 * (i % 2)
					p = (a + (w - a) * u * 2 if u < 0.5 else w + (tip - w) * (u * 2 - 1)) + up * 0.15 * v * (1 - 0.3 * u)
					loc, nrm, _, _ = tree.find_nearest(Vector((p + out * 0.2) * m))
					N = np.array(nrm)
					T = unit((fwd + np.array([0, -0.2, -0.22]) + up * 0.10 * v) * m)
					T = unit(T - (T @ N) * N)
					i0, i1 = self.vane(tree, np.array(loc), N, T, 0.21 * rng.uniform(0.92, 1.1), 0.36, 0.09, 0)
					self.fixed.append((i0, i1, W))
			for i in range(5):  # flight feathers, the lowest the longest
				f = i / 4
				p = w + (tip - w) * (0.95 - 0.50 * f) - up * (0.02 + 0.085 * f) + out * (0.012 - 0.012 * f)
				d = unit(fwd * (1 - 0.1 * f) + np.array([0, -0.10, -0.12]) * (0.5 + f))
				L = 0.40 - 0.07 * abs(f - 0.3) * 2
				t = np.linspace(0, 1, 5)
				line = p + np.outer(t * L, d) + np.outer(-0.05 * t * t, up) + np.outer(0.015 * t, out)
				wide = np.interp(t, (0, 0.25, 0.7, 0.92, 1), (0.018, 0.042, 0.048, 0.034, 0.012))
				self.blade(line * m, np.tile(up * m, (5, 1)), wide, 4, sp.wing_w(s), None)

	def tail(self):
		"""A soft tuft of curled plumes, high on the rump."""
		rng = self.rng = np.random.default_rng(8)
		tree = self.tree(self.sp.kind == BODY)

		def weights(P):
			t = smoothstep(-0.92, -1.12, P[:, 1])
			return {"Tail1": 1 - t, "Tail2": t}
		plumes = [(0, 80, 0.56, 0.9), (20, 74, 0.52, 1.0), (-20, 74, 0.52, 1.0), (44, 62, 0.46, 0.9), (-44, 62, 0.46, 0.9), (10, 54, 0.54, 1.0), (-10, 54, 0.54, 1.0), (68, 48, 0.36, 0.8),
			(-68, 48, 0.36, 0.8), (32, 40, 0.46, 0.9), (-32, 40, 0.46, 0.9), (0, 32, 0.48, 1.0), (54, 26, 0.36, 0.8), (-54, 26, 0.36, 0.8), (18, 14, 0.38, 0.9), (-18, 14, 0.38, 0.9)]
		for az, el, L, k in plumes:
			az, el, L = az + rng.normal(0, 6), el + rng.normal(0, 6), L * rng.uniform(0.82, 1.12)
			a = math.radians(az)
			h = np.array([math.sin(a), -math.cos(a), 0.0])  # the way it leans
			p = np.array([0.10 * math.sin(a), -0.86, 1.70 + 0.10 * math.sin(math.radians(el))])
			loc, nrm, _, _ = tree.find_nearest(Vector(p))
			p = np.array(loc) - 0.02 * np.array(nrm)
			n = 6
			turn = np.linspace(0, 1, n) ** 1.25 * math.radians(rng.uniform(150, 250))
			line = [p]
			for i in range(1, n):
				e = math.radians(el) - 0.5 * (turn[i] + turn[i - 1])
				line.append(line[-1] + L / (n - 1) * (h * math.cos(e) + np.array([0, 0, math.sin(e)])))
			side = np.tile(np.array([math.cos(a), math.sin(a), 0.0]), (n, 1))
			wide = 0.062 * k * np.interp(np.linspace(0, 1, n), (0, 0.3, 0.7, 0.9, 1), (0.35, 0.9, 1.0, 0.6, 0.06))
			self.blade(line, side, wide, 4, weights, None)

	def mesh(self):
		me = self.me
		uvd = me.uv_layers.active.data
		polys = [tuple(p.vertices) for p in me.polygons]
		uvs = [tuple(uvd[i].uv) for p in me.polygons for i in p.loop_indices]
		normals = [tuple(c.vector) for c in me.corner_normals]
		V = np.concatenate(self.V)
		V[:, 2] = np.maximum(V[:, 2], 0.01)
		self.roots = np.concatenate(self.roots)
		new = bpy.data.meshes.new(me.name)
		new.from_pydata([v.co[:] for v in me.vertices] + V.tolist(), [], polys + self.F)
		new.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set("uv", np.array(uvs + self.UV, np.float32).ravel())
		new.shade_smooth()
		new.normals_split_custom_set(normals + [tuple(map(float, n)) for n in self.N])
		print(f"Dodo: {self.count} triangles of feathers", flush=True)
		return new


if __name__ == "__main__":
	main(Dodo)
