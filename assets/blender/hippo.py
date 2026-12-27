"""Farmerville hippo generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/hippo.py --draft      # quick model and previews in /tmp/lagoon/Hippo
    /tmp/bvenv/bin/python assets/blender/hippo.py --preview    # textures + models + clips + checks + previews

Follows assets/blender/ANIMAL_SPEC.md and is built with lagoon_kit.py (soft SDF parts, surface nets, a texture
painted from each texel's rest position, skinning from the parts, 3D leg IK; eyeballs, eyelids and Squint) and
lagoon_skin.py (bodies lofted from profiles, folds and wrinkles shaded into the texture).

Shaped after a real river hippo: a long barrel on very short legs with the belly close to the ground, an almost
straight back, and a head a third as long as the body, carried low. The skull is narrow in the middle and widens
into a square muzzle that hangs over the lower jaw; nostrils, eyes and ears all sit on top, for looking out of
the water. Deep jowls, folds round the neck and over the legs, four spread toes. About 4.4 studs at the back,
9.9 long, 3.7 wide. (The game stands it 1.35 times as big: `scale` in Animals.SPECIES.) The mouth is a real slit with a pink cavity and ivory tusks and front teeth in both jaws (Jaw, Head).

Variants: Grey (purple-grey, pink-brown below and round the eyes and ears), Brown (mud brown), Pink (a pale,
leucistic one with grey freckles), Spotted (dark slate, its pink underside breaking up into mottles).

Clips (24 fps): Idle 72 (one wide yawn), Walk 24, Run 13 (thundering trot), Graze 96, Startle 32 (once: head
thrown up, jaws wide, a short heavy hop), Flee 11 (charge), Struggle 24, Exhausted 72, Squint 48 (lids only).
Ground speeds: Walk 2.0, Run 8, Flee 13.5 studs/s.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402  (bpy first)
import lagoon_skin as K  # noqa: E402
import numpy as np  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, TAU, Part, Rx, Ry, Rz, V, chain_w, const_w, mix, pulse, rgb, rot_y, rot_z, sd_ellipsoid,
	sd_roundbox, sd_roundcone, seg_t, smoothstep, soft_ell, spline, union_parts,
)

LEG_X = 1.02
FRONT = dict(top=(0.7, 2.1), knee=(0.82, 1.1), ankle=(0.72, 0.34), toe=(1.1, 0.06))
BACK = dict(top=(-2.75, 2.2), knee=(-2.6, 1.15), ankle=(-2.85, 0.34), toe=(-2.48, 0.06))
LIP = 0.042  # half thickness of the closed mouth's line
CORNER = 3.0  # y of the corner of the mouth
CUT = 3.3  # the lips part from here on; the cheek between CORNER and this stretches
ROOF = 0.62  # how far the palate arches over the lip line: clear of the tusks, so that they never fuse with it

# y, half width, top, bottom, squareness
BODY = K.Loft([
	(-4.42, 0.25, 3.1, 2.5), (-4.2, 0.95, 3.7, 1.9), (-3.6, 1.42, 4.16, 1.45), (-2.6, 1.68, 4.38, 1.05, 2.1),
	(-1.3, 1.82, 4.3, 0.82, 2.15), (0.0, 1.72, 4.2, 0.92, 2.1), (1.0, 1.5, 4.24, 1.2), (1.9, 1.24, 4.08, 1.38), (2.7, 0.9, 3.75, 1.6)])
HEAD = K.Loft([
	(1.7, 0.7, 3.7, 1.9), (2.3, 0.93, 3.84, 1.75, 2.2), (2.9, 0.84, 3.72, 1.8, 2.3), (3.5, 0.72, 3.42, 1.85, 2.3),
	(4.0, 0.84, 3.2, 1.85, 2.4), (4.5, 1.14, 3.14, 1.74, 2.7), (4.95, 1.2, 3.06, 1.74, 2.8), (5.25, 1.04, 2.86, 1.83, 2.7), (5.45, 0.6, 2.5, 2.05, 2.4)])
JAW = K.Loft([
	(2.0, 0.6, 2.4, 1.5), (2.7, 0.88, 2.4, 1.1, 2.2), (3.5, 0.82, 2.2, 1.06, 2.4), (4.3, 0.9, 2.1, 1.14, 2.8),
	(4.9, 0.94, 2.1, 1.32, 3.0), (5.2, 0.78, 2.05, 1.45, 2.6), (5.32, 0.4, 1.95, 1.65)])


def mouth_z(y):
	"""The lip line: the heavy upper lip hangs lowest over the tusks, then the line climbs into the cheek."""
	return 1.93 - 0.1 * np.exp(-((y - 4.55) / 0.45) ** 2) + 0.06 * smoothstep(4.9, 5.4, y) + 0.36 * smoothstep(4.1, 2.95, y)


def cavity(P):
	"""0 at the lips .. 1 well inside the mouth."""
	y = P[:, 1]
	side = np.abs(P[:, 0]) - (np.minimum(HEAD.at(y)[0], JAW.at(y)[0]) - 0.13 - 0.13 * smoothstep(4.3, 3.8, y))  # thicker cheeks at the back
	return smoothstep(0.0, -0.13, np.maximum(np.maximum(side, y - 5.12), CORNER + 0.45 - y))


def tongue(P):
	return smoothstep(0.42, 0.24, np.abs(P[:, 0])) * smoothstep(4.62, 4.34, P[:, 1])


def mouth_sdf(P):
	dz = P[:, 2] - mouth_z(P[:, 1])
	c = cavity(P)
	x = np.abs(P[:, 0])
	high = LIP + ROOF * c
	low = -(LIP + 0.07 * c) + 0.3 * tongue(P) * c
	back = CUT + 0.2 * smoothstep(0.78, 0.55, x)  # cheeks: between them the mouth ends sooner
	return np.maximum(np.maximum(dz - high, low - dz), back - P[:, 1])


def build_mesh(sp, parts, make=L.kit.build_mesh):
	"""The kit's mesh, with any vertex the decimation threw off a flat face put back on the surface."""
	ob = make(sp, parts)
	P = np.array([v.co for v in ob.data.vertices])
	d = L.kit.full_sdf(parts, P)
	lost = np.nonzero(d > 0.06)[0]
	near = {}
	for e in ob.data.edges:
		for a, b in (e.vertices, tuple(e.vertices)[::-1]):
			near.setdefault(a, []).append(b)
	for i in lost:
		q = P[[j for j in near[i] if j not in lost] or [i]].mean(0)
		for _ in range(6):
			g = np.array([L.kit.full_sdf(parts, (q + h)[None])[0] - L.kit.full_sdf(parts, (q - h)[None])[0] for h in np.eye(3) * 0.01]) / 0.02
			q = q - g * L.kit.full_sdf(parts, q[None])[0] / max(g @ g, 0.25)
		ob.data.vertices[i].co = q
	print(f"put back {len(lost)} stray vertices")
	P = np.array([v.co for v in ob.data.vertices])
	each = upper_each(P, 3)
	for i in np.nonzero((each.min(0) < 0.05) & (P[:, 2] < UPPER_ROOT) & (P[:, 2] > 1.95))[0]:
		_, _, _, short, long = UPPER[each[:, i].argmin()]
		ob.data.vertices[i].co.z = UPPER_ROOT - (UPPER_ROOT - P[i, 2]) * (UPPER_ROOT - long) / (UPPER_ROOT - short)
	# The voxels need a gap of two cells between the lips; now that they are apart, bring them nearly together.
	for v in ob.data.vertices:
		q = np.array(v.co)[None]
		dz = q[0, 2] - mouth_z(q[0, 1])
		if is_upper(q)[0]:
			continue
		near = smoothstep(0.16, 0.05, abs(dz)) * smoothstep(CUT, CUT + 0.3, q[0, 1]) * (1 - cavity(q)[0])
		v.co.z -= math.copysign(0.026, dz) * near
	return ob


L.kit.build_mesh = build_mesh

TEETH = ((0.56, 4.66, 0.34, 0.12), (0.19, 4.84, 0.17, 0.09))  # x, y, height, radius: tusk, front tooth
TOOTH_Z = 1.72
# The upper teeth hang from the palate: x, y, radius, z of the tip as meshed (clear of the floor and the lower teeth,
# or the voxels would fuse them) and at last (build_mesh draws them out to it), down past the lip.
UPPER = ((0.56, 4.3, 0.13, 2.02, 1.79), (0.4, 4.87, 0.085, 2.2, 1.85), (0.19, 4.58, 0.085, 2.16, 1.84))  # tusk, two front teeth
UPPER_ROOT = 2.42  # where they come out of the palate
UPPER_Z = 2.56  # their roots, in the palate


def teeth_sdf(P):
	q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
	return np.min([sd_roundcone(q, (x, y, TOOTH_Z), (x + 0.03, y + 0.06, TOOTH_Z + 0.1 + h), r, r * 0.62) for x, y, h, r in TEETH], 0)


def upper_each(P, tip):
	"""Distance to each upper tooth; tip: 3 as meshed, 4 drawn out."""
	q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
	return np.array([sd_roundcone(q, (t[0], t[1], UPPER_Z), (t[0], t[1] + 0.03, t[tip] + t[2] * 0.6), t[2], t[2] * 0.6) for t in UPPER])


def is_upper(P):
	"""Is a point of the finished mesh on an upper tooth (and not on the floor of the mouth just under its tip)?"""
	return (upper_each(P, 4).min(0) < 0.035) & (P[:, 2] < UPPER_ROOT) & (P[:, 2] > 1.77)


def by_side(fn):
	return [(s, sx, fn(sx)) for s, sx in SIDES.items()]


def folds(P):
	"""0..1: the deep folds of the hide, round the neck, behind the jowl and where the legs leave the body."""
	x, y, z = P.T
	ax = np.abs(x)
	out = np.zeros(len(P))
	sag = 0.16 * np.sin(z * 2.1 + 0.4)
	for y0, lean, low, high, k in ((1.12, 0.10, 1.2, 3.5, 0.8), (1.6, 0.14, 1.2, 3.75, 1.0), (2.06, 0.2, 1.2, 3.5, 0.9)):
		line = y - (y0 + lean * (2.6 - z) + sag)
		out = np.maximum(out, k * K.groove(line, 0.075) * smoothstep(high, high - 0.7, z))
	for sy, g in ((1, FRONT), (-1, BACK)):  # the crease of the armpit and the groin
		yk = g["knee"][0]
		arc = np.hypot((y - yk) / 0.86, (z - 1.0) / 1.0)
		out = np.maximum(out, 0.6 * K.groove(arc - 1, 0.075) * (ax > 0.9) * smoothstep(1.0, 1.3, z) * smoothstep(0.2, 0.45, -sy * (y - yk)))
	for z0 in (0.52, 0.72):  # rings above the feet
		out = np.maximum(out, 0.55 * K.groove(z - z0 - 0.03 * np.sin(y * 9), 0.04) * (ax > 0.4) * (y < 1.7))
	return out


class Hippo(L.Quad):
	SPECIES = "Hippo"
	VARIANTS = ["Grey", "Brown", "Pink", "Spotted"]
	VOXEL = 0.045
	TARGET_TRIS = 3850
	SIZE_RANGE = ((3.4, 4.0), (9.4, 10.4), (4.1, 4.8))
	GRID_LO = (-2.1, -4.95, -0.1)
	GRID_HI = (2.1, 5.65, 4.75)
	ROUGHNESS = 0.72
	SPECULAR = 0.28
	SHIFT_MAX = 0.32
	AIR_BLEND = 0.3
	CLEAR = 0.02
	STARTLE_AIR = 0.2
	CONTACT = {"F": (-0.42, 0.5), "B": (-0.42, 0.5)}
	MAXANG = {"F": 42, "B": 42}
	PROTECT_FACTOR = 1.0
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR"] + L.Quad.LEG_BONES + ["Tail1", "Tail2", "Tail3"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 32, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=2.0, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.66, "B": 0.66},
			lift={"F": 0.28, "B": 0.25}, flex={"F": 28, "B": 24}),
		"Run": dict(v=8.0, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.36, "B": 0.36},
			lift={"F": 0.48, "B": 0.4}, flex={"F": 55, "B": 45}),
		"Flee": dict(v=13.5, phase={"BL": 0.0, "BR": 0.12, "FL": 0.42, "FR": 0.54}, duty={"F": 0.27, "B": 0.27},
			lift={"F": 0.6, "B": 0.5}, flex={"F": 70, "B": 60}),
	}
	VIEW = dict(size=9.2, mid=2.1, gap=1.1, eye_at=(0, 3.7, 2.75), eye_size=4.2,
		action=dict(Startle=(4, 9, 13, 17, 21), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 1.75, 2.75), axis=(0, 1, 0.0), reach=2.0)
	LOOK = {
		"Grey": dict(iris=(104, 62, 38), pupil_r=0.55),
		"Brown": dict(iris=(140, 86, 40), pupil_r=0.55),
		"Pink": dict(iris=(110, 124, 146), white=(96, 60, 66)),
		"Spotted": dict(iris=(120, 76, 40), pupil_r=0.55),
	}
	LID = {"Grey": (172, 126, 128), "Brown": (176, 124, 100), "Pink": (232, 164, 164), "Spotted": (150, 108, 112)}
	SQUINT_COVER = (0.45, 0.3, 18.0)  # lagoon_kit.squint_amounts: upper lid down 45 % of the eye, lower up 30 %, tilted (slit through the pupil centre)
	LID_TOP = {"Grey": (236, 196, 196), "Brown": (236, 196, 170), "Pink": (228, 140, 150), "Spotted": (232, 190, 194)}  # the upper lid where it is under the skin at rest: lighter, it shows as the lid comes down
	LID_MESH = {"up": (13, (0.23, 0.5, 0.95)), "low": (10, (0.33, 0.66, 1.0))}  # smooth lids: 336 triangles (was 360)
	LID_LIP_K = False  # no dark streaks across the lids

	def eye(self, sdf):
		d = (0.9, 0.4, 0.14)
		return L.seat_eye(sdf, (0.4, 3.0, 3.74), d, 0.185, 0.45), 0.185, d

	# -- skeleton --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.8, 0), None),
			"Hips": ((0, -2.6, 2.75), (0, -1.5, 2.8), "Root"),
			"Spine": ((0, -1.5, 2.8), (0, 0.0, 2.8), "Hips"),
			"Chest": ((0, 0.0, 2.8), (0, 1.1, 2.85), "Spine"),
			"Neck": ((0, 1.1, 2.85), (0, 2.2, 2.95), "Chest"),
			"Head": ((0, 2.2, 2.95), (0, 5.2, 2.5), "Neck"),
			"Jaw": ((0, 2.9, 2.2), (0, 5.1, 1.7), "Head"),
			"Tail1": ((0, -4.25, 3.35), (0, -4.56, 3.1), "Hips"),
			"Tail2": ((0, -4.56, 3.1), (0, -4.66, 2.72), "Tail1"),
			"Tail3": ((0, -4.66, 2.72), (0, -4.68, 2.3), "Tail2"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.6, 2.3, 3.6), (sx * 0.86, 2.26, 4.1), "Head")
			for fb, g, par in (("F", FRONT, "Chest"), ("B", BACK, "Hips")):
				n, x = f"Leg{fb}{s}_", sx * LEG_X
				at = {k: (x, *g[k]) for k in g}
				B[n + "Upper"] = (at["top"], at["knee"], par)
				B[n + "Lower"] = (at["knee"], at["ankle"], n + "Upper")
				B[n + "Hoof"] = (at["ankle"], at["toe"], n + "Lower")
		return B

	# -- body --
	def build_parts(self):
		B = self.bones()
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))

		def trunk_w(P):
			y = P[:, 1] + 0.1 * (P[:, 2] - 2.7)
			wh, wc = smoothstep(-0.9, -2.3, y), smoothstep(-0.9, 0.5, y)
			hd = smoothstep(1.8, 2.75, y)
			nk = smoothstep(0.75, 1.75, y) * (1 - hd)
			return {"Hips": wh, "Spine": np.maximum(1 - wh - wc, 0), "Chest": np.maximum(wc - nk - hd, 0), "Neck": nk, "Head": hd}

		def head_w(P):
			y, dz = P[:, 1], P[:, 2] - mouth_z(P[:, 1])
			jaw = smoothstep(0.0, -0.01, dz - 0.3 * tongue(P) * cavity(P)) * smoothstep(CORNER - 0.15, CORNER + 0.3, y)
			# Cheeks behind the corner of the mouth stretch between the two jaws.
			jaw = np.maximum(jaw, 0.5 * smoothstep(0.35, -0.5, dz) * smoothstep(2.35, 2.95, y) * smoothstep(CORNER + 0.3, CORNER, y))
			neck = 0.5 * smoothstep(2.7, 2.0, y) * (1 - jaw)
			return {"Head": np.maximum(1 - jaw - neck, 0), "Jaw": jaw, "Neck": neck}

		ell = lambda c, r, R=None: lambda P: sd_ellipsoid(P, c, r, R)
		add("body", lambda P: BODY(P) + 0.055 * folds(P), 0, trunk_w, "torso")
		add("throat", ell((0, 2.2, 1.75), (0.75, 0.9, 0.42)), 0.3, trunk_w, "torso")
		# Big soft muscles that break up the barrel.
		for s, sx, _ in by_side(lambda sx: 0):
			add("haunch" + s, ell((sx * 0.88, -2.7, 2.35), (0.82, 1.15, 1.35)), 0.35, trunk_w, "torso")
			add("shoulder" + s, ell((sx * 0.85, 0.65, 2.25), (0.75, 0.85, 1.25)), 0.35, trunk_w, "torso")
		add("head", HEAD, 0.35, head_w, "head")
		add("jaw", JAW, 0.1, head_w, "head")
		for s, sx, _ in by_side(lambda sx: 0):
			add("jowl" + s, ell((sx * 0.62, 2.62, 2.2), (0.46, 0.66, 0.72)), 0.25, head_w, "head")
			add("flew" + s, ell((sx * 0.78, 4.68, 2.3), (0.46, 0.62, 0.52)), 0.2, const_w(Head=1), "head")  # the lip over the tusk
			add("orbit" + s, ell((sx * 0.52, 2.98, 3.7), (0.27, 0.4, 0.3)), 0.2, const_w(Head=1), "head")
			add("ridge" + s, lambda P, sx=sx: sd_roundcone(P, (sx * 0.42, 3.2, 3.5), (sx * 0.46, 4.4, 2.95), 0.13, 0.12), 0.22, const_w(Head=1), "head")
			add("nose" + s, ell((sx * 0.5, 4.82, 2.98), (0.27, 0.4, 0.22)), 0.18, const_w(Head=1), "head")
			add("nostril" + s, ell((sx * 0.56, 4.94, 3.18), (0.065, 0.19, 0.13), rot_z(sx * -28)), 0.05, None, "nostril", op="sub")
		# Small round ears on short stalks, cupped forward.
		for s, sx in SIDES.items():
			a, b = B["Ear" + s][0], B["Ear" + s][1]
			c = np.array(b) * 0.72 + np.array(a) * 0.28
			R = rot_z(sx * -20) @ rot_y(sx * 30)

			def ear_w(P, a=a, b=b, s=s):
				k = smoothstep(0.0, 0.45, seg_t(P, a, b))
				return {"Ear" + s: k, "Head": 1 - k}
			add("ear" + s, ell(c, (0.19, 0.11, 0.26), R), 0.08, ear_w, "ear", tau=0.015)
			add("cup" + s, ell(c + np.array([sx * 0.02, 0.11, 0.04]), (0.12, 0.09, 0.17), R), 0.03, None, "cup", op="sub")
		add("mouth", mouth_sdf, 0.02, None, "mouth", op="sub")
		add("teeth", teeth_sdf, 0.02, const_w(Jaw=1), "tooth", tau=0.01)
		add("upper teeth", lambda P: upper_each(P, 3).min(0), 0.02, const_w(Head=1), "tooth", tau=0.01)
		# A short flat tail with a brush of bristles at the end.
		t0, t1, t2, t3 = (np.array(q) for q in (B["Tail1"][0], B["Tail2"][0], B["Tail3"][0], B["Tail3"][1]))

		def tail_sdf(P):
			k = np.array([0.72, 1, 1])
			q = P * k
			return np.minimum(np.minimum(sd_roundcone(q, t0, t1, 0.18, 0.12), sd_roundcone(q, t1, t2, 0.12, 0.09)), sd_roundcone(q, t2, t3, 0.09, 0.075))

		def tail_w(P):
			z = P[:, 2]
			w3 = smoothstep(2.82, 2.62, z)
			w2 = smoothstep(3.2, 3.0, z) * (1 - w3)
			wh = 0.8 * smoothstep(3.12, 3.35, z)
			return {"Hips": wh, "Tail1": np.maximum(1 - w2 - w3 - wh, 0), "Tail2": w2, "Tail3": w3}
		add("tail", tail_sdf, 0.06, tail_w, "tail")
		# Short pillars, a little waisted above broad feet with four spread toes.
		for s, sx in SIDES.items():
			for fb, g, par, r0, r1 in (("F", FRONT, "Chest", 0.66, 0.47), ("B", BACK, "Hips", 0.78, 0.5)):
				n, x = f"Leg{fb}{s}_", sx * LEG_X
				up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
				top, kn, an = ((x, *g[k]) for k in ("top", "knee", "ankle"))

				def upper_w(P, kn=kn, par=par, up=up, lo=lo):
					z = P[:, 2]
					wp = smoothstep(1.15, 2.2, z)
					wl = 0.5 * smoothstep(kn[2] + 0.3, kn[2] - 0.05, z)
					return {par: wp, up: np.maximum(1 - wp - wl, 0), lo: wl}
				add("thigh" + fb + s, lambda P, a=top, b=kn, p=r0, q=r1: sd_roundcone(P, a, b, p, q), 0.3, upper_w, "leg")
				add("shin" + fb + s, lambda P, a=kn, b=an, p=r1: sd_roundcone(P, a, b, p, 0.4), 0.12,
					chain_w(kn, an, lo, parent=up, child=ho, top=0.35, bottom=0.3), "leg")
				y = g["ankle"][0]

				def foot_w(P, lo=lo, ho=ho):
					k = smoothstep(0.55, 0.3, P[:, 2])
					return {ho: k, lo: 1 - k}
				add("foot" + fb + s, ell((x, y + 0.02, 0.2), (0.47, 0.48, 0.28)), 0.12, foot_w, "leg")
				for a in (-66, -23, 23, 66):
					a = math.radians(a)
					c = (x + 0.45 * math.sin(a), y + 0.45 * math.cos(a) + 0.02, 0.14)
					add("toe" + fb + s, ell(c, (0.155, 0.19, 0.17)), 0.04, foot_w, "toe")
		return parts

	def weight_fix(self, P, W):
		"""Past the corner of the mouth a point belongs to one jaw and nothing else: what is under the gap (the lower lip,
		the floor of the mouth, the tongue) and the teeth to Jaw, what is over it to Head. The parts alone get this wrong
		here and there (the flews and the bigger head part reach over the lower lip), and a few such points stretch the
		skin like a curtain between the lips when the mouth opens. Only the throat, at the back, stretches."""
		y, dz = P[:, 1], P[:, 2] - mouth_z(P[:, 1])
		c = cavity(P)
		front = smoothstep(CUT - 0.25, CUT + 0.05, y)
		jaw = smoothstep(0.005, -0.005, dz - 0.3 * tongue(P) * c)
		throat = (np.abs(P[:, 0]) < 0.8) * (y < CORNER + 0.62) * (np.abs(mouth_sdf(P)) < 0.06)
		jaw = np.where(throat, smoothstep(0.5, -0.05, dz), jaw)
		jaw = np.where((teeth_sdf(P) < 0.04) & (P[:, 2] < TOOTH_Z + 0.62), 1.0, jaw)
		total = np.maximum(sum(W.values()), 1e-9)
		jaw = np.where(is_upper(P), 0.0, jaw)
		for b in W:
			own = jaw if b == "Jaw" else 1 - jaw if b == "Head" else 0.0
			W[b] = W[b] / total * (1 - front) + own * front

	def protect(self, P):
		near = smoothstep(0.1, 0.0, np.abs(mouth_sdf(P))) * smoothstep(2.8, 3.1, P[:, 1])
		face = 0.45 * smoothstep(2.5, 2.9, P[:, 1])
		ear = 0.6 * (P[:, 2] > 3.85) * (P[:, 1] > 1.9)
		tooth = 0.75 * (teeth_sdf(P) < 0.03) * (P[:, 2] > TOOTH_Z + 0.05) * (P[:, 2] < TOOTH_Z + 0.6)
		tooth = np.maximum(tooth, 0.75 * (upper_each(P, 3).min(0) < 0.03) * (P[:, 2] < UPPER_Z))
		return np.clip(np.max([0.6 * near, face, ear, tooth, 0.25 * folds(P)], 0), 0, 1)

	def uv_boost(self, c):
		if c[1] > 2.3 and c[2] > 1.2:
			return 1.7
		if c[2] < 0.45:
			return 1.2
		return None

	# -- hide --
	def relief(self, parts, P, N):
		"""Folds, soft wrinkles that run round the neck and legs, and a faint unevenness."""
		x, y, z = P.T
		q = P + 0.12 * np.stack([K.noise(P, 1.7, 3), K.noise(P, 1.7, 4), K.noise(P, 1.7, 5)], 1)
		neck = smoothstep(0.4, 1.3, y) * smoothstep(3.0, 2.2, y)
		legs = smoothstep(1.35, 0.9, z) * (y < 1.7)
		body = 1 - np.maximum(neck, legs)
		h = -0.028 * folds(P)
		h -= 0.007 * neck * K.lines(q[:, 1] + 0.12 * q[:, 2], 0.3, 0.06)
		h -= 0.009 * legs * K.lines(q[:, 2], 0.26, 0.05)
		# On the flanks the skin only creases here and there, across the barrel.
		h -= 0.004 * body * smoothstep(0.0, 0.5, K.noise(P, 0.7, 9)) * K.lines(q[:, 1] + 0.25 * q[:, 2], 0.42, 0.06) * (y < 2.6)
		return h + 0.008 * K.fbm(P, 3.0, 2, 2)

	def paint(self, parts, P, N, variant):
		n = len(P)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		up = union_parts(parts)
		D = np.stack([p.sdf(P) for p in up], 1)
		region = np.array([p.region for p in up])[np.argmin(D, 1)]
		pal = {
			"Grey": dict(skin=(116, 101, 103), top=(132, 118, 118), low=(204, 148, 138), dark=(78, 64, 68), nail=(70, 60, 64)),
			"Brown": dict(skin=(124, 92, 74), top=(144, 110, 88), low=(210, 160, 130), dark=(82, 58, 48), nail=(68, 50, 42)),
			"Pink": dict(skin=(226, 168, 166), top=(236, 184, 180), low=(246, 206, 196), dark=(176, 112, 114), nail=(150, 108, 108)),
			"Spotted": dict(skin=(78, 80, 92), top=(94, 98, 110), low=(214, 158, 158), dark=(50, 50, 62), nail=(48, 46, 54)),
		}[variant]
		c = {k: rgb(*v) for k, v in pal.items()}
		wob = 0.5 * K.fbm(P, 1.1, 3, 21)
		col = mix(c["skin"], c["top"], np.clip(0.6 * smoothstep(0.0, 0.9, nz) + 0.5 * wob, 0, 1))
		col = mix(col, c["skin"] * 0.84, 0.55 * smoothstep(0.1, 0.55, K.fbm(P, 0.8, 3, 33)))
		# Pink skin: the belly, throat and lips, inside the legs, and round the eyes and ears.
		legs = np.isin(region, ["leg", "toe"]) * smoothstep(1.4, 1.0, z)
		edge = 1.0 if variant == "Spotted" else 0.45
		under = smoothstep(1.75, 1.0, z + edge * wob + 0.35 * nz) * (1 - legs)
		inner = legs * smoothstep(0.2, -0.7, N[:, 0] * np.sign(x)) * 0.6
		chin = smoothstep(2.05, 1.5, z + 0.3 * wob) * smoothstep(1.8, 2.6, y)
		lips = smoothstep(0.34, 0.05, np.abs(z - mouth_z(y)) + 0.1 * wob) * smoothstep(CORNER - 0.3, CORNER + 0.5, y)
		eyes = np.zeros(n)
		for e in self.eyes:
			eyes = np.maximum(eyes, soft_ell(P, self.unwarp(e.c), (0.36, 0.42, 0.34), 0.5))
		ears = (region == "ear") * smoothstep(0.1, 0.6, N[:, 1])
		pink = np.clip(np.max([0.85 * under, inner, 0.8 * chin, 0.6 * lips, 0.7 * eyes, 0.85 * ears], 0), 0, 1)
		if variant == "Spotted":  # the pink breaks up into mottles as it climbs the flanks and muzzle
			f = K.fbm(P, 1.5, 3, 41)
			high = smoothstep(3.3, 1.5, z)
			pink = np.maximum(pink, 0.85 * smoothstep(0.5, 0.62, f + 0.42 * high) * (1 - legs))
			pink = np.maximum(pink, 0.8 * smoothstep(0.05, 0.2, K.fbm(P, 2.2, 3, 43)) * smoothstep(3.7, 4.6, y))
		col = mix(col, c["low"], pink)
		if variant == "Pink":  # grey freckles, thick on the back and thin on the sides
			b, r, m = K.cells(P, 1.9, 51, 0.95)
			col = mix(col, rgb(128, 112, 122), 0.6 * smoothstep(0.42, 0.26, m + 0.12 * K.noise(P, 5, 52)) * (r > 0.62) * smoothstep(1.6, 3.2, z))
		col = mix(col, c["dark"], 0.35 * smoothstep(0.9, 0.2, z) * (y < 1.8))  # muddy feet
		# Whisker pits on the upper lip.
		b, r, m = K.cells(P, (4.4, 4.4, 4.4), 61, 0.6)
		pits = smoothstep(0.24, 0.12, m) * smoothstep(4.0, 4.4, y) * smoothstep(2.0, 2.15, z) * smoothstep(2.85, 2.6, z)
		col = mix(col, c["dark"], 0.6 * pits)
		col = K.shade(self, col, c["dark"] if variant != "Pink" else rgb(190, 110, 116))
		for sx in (-1, 1):  # nostrils
			q = np.array([sx * 0.56, 4.94, 3.17])
			col = mix(col, c["dark"] * 0.35, soft_ell(P, q, (0.15, 0.24, 0.14), 0.45))
		nail = (region == "toe") * smoothstep(0.45, 0.75, np.hypot(N[:, 0], N[:, 1])) * smoothstep(0.02, 0.06, z) * smoothstep(0.25, 0.19, z)
		col = mix(col, c["nail"], 0.9 * nail)
		col = mix(col, c["dark"] * 0.6, 0.8 * (region == "tail") * smoothstep(2.65, 2.4, z))
		# Inside of the mouth: deep pink, darker at the back, the tongue's pad paler on the floor.
		dz = z - mouth_z(y)
		c_in = cavity(P)
		hull = np.minimum(HEAD(P), JAW(P))  # how deep a point is under the outer skin: the lining of the mouth is, the lips aren't
		inside = (mouth_sdf(P) < 0.13) & (hull < -0.1) & (np.abs(dz) < 0.14 + ROOF * c_in) & (y > CUT)
		flesh = mix(np.tile(rgb(206, 104, 112), (n, 1)), rgb(118, 44, 56), smoothstep(4.4, 3.3, y))
		flesh = mix(flesh, rgb(226, 138, 140), 0.8 * smoothstep(0.55, 0.38, ax) * smoothstep(4.72, 4.5, y) * (dz < 0))
		flesh = mix(np.tile(rgb(104, 40, 50), (n, 1)), flesh, smoothstep(0.1, 0.6, c_in))
		col = np.where(inside[:, None], flesh, col)
		line = smoothstep(LIP + 0.05, LIP, np.abs(dz)) * smoothstep(CUT - 0.1, CUT + 0.04, y) * ~inside * (region == "head")
		col = mix(col, mix(c["dark"] * 0.45, rgb(88, 40, 46), 0.5), 0.9 * line)
		tooth = (teeth_sdf(P) < 0.035) & (z > TOOTH_Z + 0.08) & (z < TOOTH_Z + 0.6)
		ivory = mix(rgb(206, 176, 118), rgb(244, 232, 200), smoothstep(TOOTH_Z + 0.1, TOOTH_Z + 0.4, z))
		col = np.where(tooth[:, None], ivory, col)
		upper = is_upper(P)
		ivory = mix(rgb(244, 232, 200), rgb(206, 176, 118), smoothstep(2.15, UPPER_ROOT, z))
		return np.clip(np.where(upper[:, None], ivory, col), 0, 1)

	# -- motion --
	def planted_shift(self, clip, t, key):
		if clip == "Exhausted":  # stands wide
			return SIDES[key[1]] * 0.12, 0.1 if key[0] == "F" else -0.06
		return 0.0, 0.0

	def air(self, clip, f, key):
		front = key[0] == "F"
		if clip == "Startle":
			k = lambda pts: spline(f, pts)
			up = k([(0, 0), (9, 0), (12, 1), (15, 1), (17.5, 0), (32, 0)])
			# One front foot stamps after the landing.
			stamp = k([(0, 0), (21, 0), (23, 0.42), (25, 0), (32, 0)]) if key == "FR" else 0.0
			return 0.0, (0.18 if front else -0.16) * up, 0.05 * up + stamp, (-28 if front else 24) * up - 40 * stamp
		n = self.CLIPS["Struggle"]
		k = lambda pts: spline(f - {"FL": 0, "BR": 3, "FR": 12, "BL": 15}[key], pts, n)
		step = k([(0, 0), (3, 1), (6, 0), (12, 0), (18, 0)])
		return SIDES[key[1]] * 0.12 * step, (0.2 if front else -0.18) * step, 0.42 * step, (-32 if front else 26) * step

	def motion(self, clip, t):
		b = {}
		s = lambda k=1, p=0.0: math.sin(TAU * (t * k + p))
		getattr(self, "m_" + clip.lower())(b, t, t * self.CLIPS.get(clip, 1), s)
		return b

	@staticmethod
	def ears(b, left, right, twist=0.0):
		b["EarL"] = (Rz(-twist) @ Rx(left) @ Ry(-0.25 * left), None)
		b["EarR"] = (Rz(twist) @ Rx(right) @ Ry(0.25 * right), None)

	def tail(self, b, lift, side):
		b["Tail1"] = (Rz(side) @ Rx(-lift), None)
		b["Tail2"] = (Rz(0.8 * side) @ Rx(-0.4 * lift), None)
		b["Tail3"] = (Rz(0.6 * side) @ Rx(-0.3 * lift), None)

	def m_idle(self, b, t, f, s):
		br = s(2)
		b["Hips"] = (Ry(0.6 * s()), V(0.03 * s(), 0, 0.012 * br))
		b["Spine"] = (Rx(0.5 * br), V(0, 0, 0.02 * br))
		b["Chest"] = (Rx(0.4 * br), V(0, 0, 0.018 * br))
		y = spline(f, [(0, 0), (20, 0), (30, 1), (39, 1), (47, 0), (72, 0)])  # the yawn
		look = s(1, 0.05) * (1 - y)
		b["Neck"] = (Rz(4 * look) @ Rx(5 * y + 0.8 * s(2, 0.2)), None)
		b["Head"] = (Rz(5 * look) @ Ry(2.5 * s(1, 0.3)) @ Rx(17 * y + 1.2 * s(2, 0.35)), None)
		b["Jaw"] = (Ry(2.5 * y * s(3)) @ Rx(-41 * y - 1.0 * s(3) * (1 - y) + 0.8 * (1 - y)), None)
		tw = sum(pulse(t, c, 0.07) for c in (0.08, 0.75)) * math.sin(TAU * f / 3)
		self.ears(b, 22 * tw + 14 * y, 22 * tw * 0.9 + 14 * y, 26 * tw)
		fl = pulse(t, 0.86, 0.12) + 0.8 * pulse(t, 0.25, 0.09)
		self.tail(b, 22 * fl, 34 * fl * math.sin(TAU * f / 6))

	def m_walk(self, b, t, f, s):
		b["Hips"] = (Rz(1.5 * s()) @ Ry(2.6 * s(1, 0.05)) @ Rx(0.9 * s(2)), V(0.05 * s(1, 0.05), 0, -0.05 - 0.035 * math.cos(TAU * 2 * t)))
		b["Spine"] = (Rz(-1.2 * s()) @ Ry(-1.6 * s(1, 0.05)), None)
		b["Chest"] = (Rz(-1.2 * s()) @ Ry(-1.6 * s(1, 0.0)), None)
		b["Neck"] = (Rz(-2 * s()) @ Rx(-2 + 2.4 * s(2, 0.1)), None)
		b["Head"] = (Rz(-1.5 * s(1, -0.05)) @ Rx(-1.5 + 2 * s(2, 0.0)), None)
		b["Jaw"] = (Rx(-0.4 - 1.2 * s(2, 0.3)), None)
		self.ears(b, 7 * s(2, 0.2), 7 * s(2, 0.3))
		self.tail(b, 4 + 3 * s(2), 9 * s(1, -0.1))

	def m_run(self, b, t, f, s):
		bob = math.cos(TAU * 2 * (t - 0.44))
		b["Hips"] = (Ry(3.0 * s(1, 0.1)) @ Rx(1.5 * s(2, 0.1)), V(0, 0, -0.03 + 0.11 * bob))
		b["Spine"] = (Rx(-1.2 * s(2, 0.05)) @ Ry(-1.5 * s(1, 0.1)), None)
		b["Chest"] = (Rx(-1.2 * s(2, 0.0)) @ Ry(-1.5 * s(1, 0.1)), None)
		b["Neck"] = (Rx(-2 + 4 * s(2, -0.05)), None)
		b["Head"] = (Rx(3 + 3.5 * s(2, -0.17)), None)
		b["Jaw"] = (Rx(-5 - 3 * s(2, -0.3)), None)
		self.ears(b, 16 + 13 * s(2, -0.2), 16 + 13 * s(2, -0.25))
		self.tail(b, 24 + 7 * s(2, -0.2), 12 * s())

	def m_flee(self, b, t, f, s):
		b["Hips"] = (Rx(5.5 * math.cos(TAU * (t - 0.24))), V(0, 0, -0.08 + 0.13 * math.cos(TAU * (t - 0.86))))
		b["Spine"] = (Rx(-2.6 * math.cos(TAU * (t - 0.12))), None)
		b["Chest"] = (Rx(-2.6 * math.cos(TAU * (t - 0.16))), None)
		b["Neck"] = (Rx(-11 - 4 * math.cos(TAU * (t - 0.22))), None)
		b["Head"] = (Rx(4 + 4 * math.cos(TAU * (t - 0.36))), None)
		b["Jaw"] = (Rx(-11 - 5 * math.cos(TAU * (t - 0.4))), None)
		self.ears(b, 48 + 8 * s(2), 48 + 8 * s(2, 0.1))
		self.tail(b, 30 + 8 * s(), 10 * s(2))

	def m_graze(self, b, t, f, s):
		k = lambda pts: spline(f, pts, 96)
		up = k([(0, 0), (56, 0), (65, 1), (78, 1), (88, 0)])  # lifts the head a little to chew
		tear = (0.5 + 0.5 * s(8)) * (1 - up)
		b["Hips"] = (Rx(-1.5), V(0, 0, 0.012 * s(3)))
		b["Spine"] = (Rx(-1.0 + 0.4 * s(3)), None)
		b["Chest"] = (Rx(-2.0 + 1.0 * up), V(0, 0, -0.05 + 0.03 * up))
		b["Neck"] = (Rz(7 * s(2) * (1 - up)) @ Rx(-4 + 2 * up + 1.2 * tear), None)
		b["Head"] = (Rz(4 * s(2, 0.1)) @ Ry(3 * s(4) * (1 - up)) @ Rx(-2 + 4 * up + 2 * tear), None)
		b["Jaw"] = (Ry(3.5 * s(8, 0.2) * up) @ Rx(-3 - 9 * (0.5 - 0.5 * s(8, 0.1)) * (1 - up) - 3 * (1 + s(8)) * up), None)
		tw = (pulse(t, 0.2, 0.05) + pulse(t, 0.72, 0.05)) * math.sin(TAU * f / 3)
		self.ears(b, 8 + 24 * tw, 8 + 20 * tw, 20 * tw)
		self.tail(b, 6 + 14 * pulse(t, 0.4, 0.1), 7 * s(2) + 26 * pulse(t, 0.4, 0.1) * math.sin(TAU * f / 6))

	def m_startle(self, b, t, f, s):
		k = lambda pts: spline(f, pts)
		rise = k([(0, 0), (3, 0.05), (8, -0.22), (10, -0.05), (12, 0.42), (14, 0.52), (16, 0.22), (17.5, -0.05), (19.5, -0.25), (23, 0.03), (27, -0.03), (32, 0)])
		b["Hips"] = (Rx(k([(0, 0), (4, 2), (8, -1), (12, 5), (15, 1), (18, -3), (22, 1), (32, 0)])), V(0, 0, rise))
		arch = k([(0, 0), (4, 2.5), (8, 0), (13, 3), (18, -2.5), (23, 1), (32, 0)])
		b["Spine"] = (Rx(arch), None)
		b["Chest"] = (Rx(arch), None)
		sh = k([(0, 0), (18, 0), (20, 8), (22.5, -8), (25, 5), (27.5, -2), (32, 0)])
		b["Neck"] = (Rz(0.6 * sh) @ Rx(k([(0, 0), (3, 7), (8, 4), (12, 12), (16, 9), (19, -1.5), (23, 3), (32, 0)])), None)
		b["Head"] = (Rz(sh) @ Rx(k([(0, 0), (3, 9), (7, 12), (12, 22), (16, 18), (19.5, 1), (23, 5), (32, 0)])), None)
		b["Jaw"] = (Rx(-k([(0, 0), (3, 8), (7, 26), (12, 44), (16, 40), (19, 10), (22, 16), (26, 5), (32, 0)])), None)
		e = k([(0, 0), (3, -18), (9, -12), (14, 38), (18, -20), (21, 24), (25, -8), (32, 0)])
		self.ears(b, e, e)
		self.tail(b, k([(0, 0), (6, 25), (14, 48), (19, 5), (24, 14), (32, 0)]), k([(0, 0), (18, 0), (21, 26), (24, -22), (27, 10), (32, 0)]))

	def m_struggle(self, b, t, f, s):
		b["Hips"] = (Rz(3.5 * s()) @ Ry(4 * s(1, 0.12)) @ Rx(3 * s(2, 0.1)), V(0.14 * s(), -0.12 + 0.12 * s(2), -0.08 + 0.1 * s(2, 0.3)))
		b["Spine"] = (Rz(-3 * s()) @ Rx(2.2 * s(2, 0.35)), None)
		b["Chest"] = (Rz(-3 * s(1, 0.05)) @ Rx(2.2 * s(2, 0.45)), None)
		b["Neck"] = (Rz(15 * s(1, 0.2)) @ Rx(3 + 7 * s(2, 0.1)), None)
		b["Head"] = (Rz(13 * s(1, 0.12)) @ Ry(-9 * s(1, 0.12)) @ Rx(8 + 8 * s(2, 0.0)), None)
		b["Jaw"] = (Rx(-22 - 13 * s(2, 0.1)), None)
		self.ears(b, 30 + 22 * s(3), 30 + 22 * s(3, 0.3))
		self.tail(b, 24, 34 * s(3))

	def m_exhausted(self, b, t, f, s):
		br = s(4) + 0.25 * s(8)
		sway = s()
		b["Hips"] = (Ry(1.6 * sway) @ Rx(-1.0 + 0.4 * br), V(0.07 * sway, 0, -0.18 + 0.025 * br))
		b["Spine"] = (Rx(-1.0 + 1.1 * br), V(0, 0, 0.065 * br))
		b["Chest"] = (Rx(-1.5 + 0.8 * br), V(0, 0, 0.05 * br))
		b["Neck"] = (Rz(3 * s(1, -0.1)) @ Rx(0.5 + 1.2 * s(4, -0.12)), None)
		b["Head"] = (Rz(2.5 * s(1, -0.2)) @ Ry(3 * sway) @ Rx(-1 + 1.5 * s(4, -0.2)), None)
		b["Jaw"] = (Rx(-6 - 2.5 * s(4, -0.05)), None)
		self.ears(b, 40 + 3 * br, 40 + 3 * br - 26 * pulse(t, 0.55, 0.05))
		self.tail(b, -3, 4 * s(1, -0.2))


if __name__ == "__main__":
	L.run_quad(Hippo())
