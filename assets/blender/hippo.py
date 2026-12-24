"""Farmerville hippo generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/hippo.py --draft      # quick model and previews in /tmp/lagoon/Hippo
    /tmp/bvenv/bin/python assets/blender/hippo.py --preview    # textures + models + clips + checks + previews

Follows assets/blender/ANIMAL_SPEC.md and is built with lagoon_kit.py (soft SDF parts, surface nets, a texture
painted from each texel's rest position, skinning from the parts, 3D leg IK; eyeballs, eyelids and Squint).

Size (rest pose): about 4.9 studs at the back, 9 long, 3.6 wide. A huge barrel with a low belly, stout legs
with four blunt toes, a thick folded neck, a massive head with a broad square muzzle, nostrils on top of it,
eyes on bumps, small round ears and a little flat tail. The mouth is a real slit with a pink cavity behind
it and soft ivory tusks on the lower jaw, so it opens wide (Jaw).

Variants: Grey (purple-grey, pink belly and eye rings), Brown (warm brown, peach belly), Pink (rosy, grey
freckles), Spotted (slate with pale pink patches).

Clips (24 fps): Idle 72 (one wide yawn), Walk 24, Run 13 (thundering trot), Graze 96, Startle 32 (once: head
thrown up, jaws wide, a short heavy hop), Flee 11 (charge), Struggle 24, Exhausted 72, Squint 48 (lids only).
Ground speeds: Walk 2.0, Run 8, Flee 13.5 studs/s.
"""

from __future__ import annotations

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagoon_kit as L  # noqa: E402  (bpy first)
import numpy as np  # noqa: E402
from rabbit import (  # noqa: E402
	SIDES, TAU, Part, Rx, Ry, Rz, V, _len, chain_w, const_w, mix, pulse, rgb, rot_x, rot_y, sd_ellipsoid, sd_roundbox,
	sd_roundcone, seg_t, smoothstep, soft_ell, spline, union_parts,
)

LEG_X = 0.98
FRONT = dict(top=(0.75, 2.35), knee=(0.88, 1.2), ankle=(0.78, 0.34), toe=(1.15, 0.06))
BACK = dict(top=(-2.75, 2.45), knee=(-2.6, 1.25), ankle=(-2.85, 0.34), toe=(-2.48, 0.06))
LIP = 0.04  # half thickness of the closed mouth's line


def mouth_z(y):
	"""Height of the mouth line: level along the muzzle, curling up into the cheeks."""
	return 2.62 + 0.22 * smoothstep(3.35, 2.6, y)


def cavity(P):
	"""0 at the lips .. 1 well inside the mouth."""
	d = sd_roundbox(np.stack([P[:, 0], P[:, 1], np.zeros(len(P))], 1), (0, 3.62, 0), (1.0, 0.8, 1.0), 0.4)
	return smoothstep(0.0, -0.13, d)


def mouth_sdf(P):
	dz = P[:, 2] - mouth_z(P[:, 1])
	c = cavity(P)
	half = np.where(dz > 0, LIP + 0.42 * c, LIP + 0.07 * c)
	return np.maximum(np.abs(dz) - half, 2.68 - P[:, 1])


def muzzle_sdf(P):
	"""Broad and square, every face bowed a little (the decimation leaves slivers on dead flat ones)."""
	x, y, z = P.T
	q = np.stack([x * (1 + 0.09 * (y - 3.65) ** 2 + 0.16 * (z - 2.95) ** 2), y + 0.04 * x ** 2 + 0.1 * (z - 2.95) ** 2, z + 0.05 * x ** 2], 1)
	return sd_roundbox(q, (0, 3.8, 2.99), (1.3, 0.83, 0.64), 0.52)


def jaw_sdf(P):
	"""As broad as the muzzle, its front bowed a little."""
	q = np.stack([P[:, 0] * (1 + 0.07 * (P[:, 1] - 3.5) ** 2 + 0.16 * (P[:, 2] - 2.4) ** 2), P[:, 1] + 0.1 * P[:, 0] ** 2, P[:, 2]], 1)
	return sd_roundbox(q, (0, 3.52, 2.27), (1.14, 1.0, 0.42), 0.38)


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
	return ob


L.kit.build_mesh = build_mesh


TEETH = ((0.64, 3.95, 0.34, 0.14), (0.23, 4.08, 0.18, 0.11))  # x, y, height, radius: tusk, front tooth


def teeth_sdf(P):
	q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
	return np.min([sd_roundcone(q, (x, y, 2.45), (x + 0.02, y + 0.05, 2.5 + h), r, r * 0.72) for x, y, h, r in TEETH], 0)


def by_side(fn):
	return [(s, sx, fn(sx)) for s, sx in SIDES.items()]


class Hippo(L.Quad):
	SPECIES = "Hippo"
	VARIANTS = ["Grey", "Brown", "Pink", "Spotted"]
	VOXEL = 0.045
	TARGET_TRIS = 3700
	SIZE_RANGE = ((3.3, 4.0), (8.5, 9.6), (4.6, 5.3))
	GRID_LO = (-2.1, -4.9, -0.1)
	GRID_HI = (2.1, 5.0, 5.2)
	ROUGHNESS = 0.8
	SPECULAR = 0.22
	SHIFT_MAX = 0.32
	AIR_BLEND = 0.3
	CLEAR = 0.04
	STARTLE_AIR = 0.25
	CONTACT = {"F": (-0.42, 0.5), "B": (-0.42, 0.5)}
	MAXANG = {"F": 38, "B": 38}
	PROTECT_FACTOR = 1.0
	BONE_ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "EarL", "EarR"] + L.Quad.LEG_BONES + ["Tail1", "Tail2", "Tail3"]
	CLIPS = {"Idle": 72, "Walk": 24, "Run": 13, "Graze": 96, "Startle": 32, "Flee": 11, "Struggle": 24, "Exhausted": 72}
	GAITS = {
		"Walk": dict(v=2.0, phase={"BL": 0.0, "FL": 0.25, "BR": 0.5, "FR": 0.75}, duty={"F": 0.66, "B": 0.66},
			lift={"F": 0.32, "B": 0.28}, flex={"F": 28, "B": 24}),
		"Run": dict(v=8.0, phase={"BL": 0.0, "FR": 0.04, "BR": 0.5, "FL": 0.54}, duty={"F": 0.38, "B": 0.38},
			lift={"F": 0.55, "B": 0.45}, flex={"F": 55, "B": 45}),
		"Flee": dict(v=13.5, phase={"BL": 0.0, "BR": 0.12, "FL": 0.42, "FR": 0.54}, duty={"F": 0.29, "B": 0.29},
			lift={"F": 0.7, "B": 0.6}, flex={"F": 70, "B": 60}),
	}
	VIEW = dict(size=8.6, mid=2.4, gap=0.98, eye_at=(0, 3.1, 3.5), eye_size=4.0,
		action=dict(Startle=(4, 9, 13, 17, 21), Struggle=(2, 7, 12, 16, 21), Exhausted=(0, 9, 24, 45, 60)))
	NECK = dict(at=(0, 1.72, 3.2), axis=(0, 1, 0.08), reach=2.0)
	LOOK = {
		"Grey": dict(iris=(112, 70, 42)),
		"Brown": dict(iris=(150, 92, 40)),
		"Pink": dict(iris=(92, 116, 150), white=(96, 60, 66)),
		"Spotted": dict(iris=(176, 122, 48)),
	}
	LID = {"Grey": (206, 146, 156), "Brown": (222, 158, 122), "Pink": (238, 160, 166), "Spotted": (92, 100, 120)}

	def eye(self, sdf):
		d = (0.86, 0.5, 0.18)
		return L.seat_eye(sdf, (0.5, 2.8, 4.05), d, 0.22, 0.5), 0.22, d

	# -- skeleton --
	def bones(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.8, 0), None),
			"Hips": ((0, -2.6, 3.1), (0, -1.5, 3.15), "Root"),
			"Spine": ((0, -1.5, 3.15), (0, 0.0, 3.15), "Hips"),
			"Chest": ((0, 0.0, 3.15), (0, 1.1, 3.15), "Spine"),
			"Neck": ((0, 1.1, 3.15), (0, 2.05, 3.3), "Chest"),
			"Head": ((0, 2.05, 3.3), (0, 4.4, 3.0), "Neck"),
			"Jaw": ((0, 2.6, 2.72), (0, 4.3, 2.35), "Head"),
			"Tail1": ((0, -4.0, 3.85), (0, -4.36, 3.55), "Hips"),
			"Tail2": ((0, -4.36, 3.55), (0, -4.5, 3.15), "Tail1"),
			"Tail3": ((0, -4.5, 3.15), (0, -4.54, 2.75), "Tail2"),
		}
		for s, sx in SIDES.items():
			B["Ear" + s] = ((sx * 0.66, 2.12, 4.12), (sx * 0.86, 2.06, 4.5), "Head")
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

		def torso_w(P):
			y = P[:, 1]
			wh = smoothstep(-0.9, -2.3, y)
			wc = smoothstep(-0.9, 0.6, y)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}

		def neck_w(P):
			y = P[:, 1] + 0.12 * (P[:, 2] - 3.2)
			wc = smoothstep(1.7, 0.6, y)
			wh = smoothstep(1.5, 2.5, y)
			return {"Chest": wc, "Head": wh, "Neck": np.maximum(1 - wc - wh, 0)}

		def head_w(P):
			y, dz = P[:, 1], P[:, 2] - mouth_z(P[:, 1])
			jaw = smoothstep(0.02, -0.02, dz) * smoothstep(2.5, 3.0, y)
			# Cheeks behind the corner of the mouth stretch between the two jaws.
			jaw = np.maximum(jaw, 0.5 * smoothstep(0.35, -0.5, dz) * smoothstep(2.2, 2.65, y) * smoothstep(2.95, 2.7, y))
			neck = 0.5 * smoothstep(2.4, 1.8, y) * (1 - jaw)
			return {"Head": np.maximum(1 - jaw - neck, 0), "Jaw": jaw, "Neck": neck}

		# A barrel: round back, a belly that hangs low, big soft rump and shoulders.
		add("barrel", lambda P: sd_ellipsoid(P, (0, -1.35, 3.1), (1.74, 2.85, 1.78)), 0, torso_w, "torso")
		add("belly", lambda P: sd_ellipsoid(P, (0, -1.0, 2.35), (1.7, 2.3, 1.25)), 0.5, torso_w, "torso")
		add("rump", lambda P: sd_ellipsoid(P, (0, -2.75, 3.0), (1.55, 1.35, 1.65)), 0.4, torso_w, "torso")
		add("chest", lambda P: sd_ellipsoid(P, (0, 0.45, 2.95), (1.58, 1.4, 1.6)), 0.4, torso_w, "torso")
		# Thick neck with two soft folds.
		add("neck", lambda P: sd_roundcone(P, (0, 0.8, 3.1), (0, 2.0, 3.2), 1.42, 1.08), 0.35, neck_w, "torso")
		for y, z, r in ((1.35, 2.35, 0.95), (1.85, 2.45, 0.8)):
			add("fold", (lambda y, z, r: lambda P: sd_ellipsoid(P, (0, y, z), (r, 0.3, 0.62)))(y, z, r), 0.13, neck_w, "torso")
		# Head: a broad skull, a narrower bridge, then the huge square muzzle and a jaw as wide.
		add("skull", lambda P: sd_ellipsoid(P, (0, 2.45, 3.35), (0.98, 0.95, 0.85)), 0.3, head_w, "head")
		add("bridge", lambda P: sd_roundcone(P, (0, 2.6, 3.4), (0, 3.7, 3.15), 0.78, 0.68), 0.25, head_w, "head")
		add("muzzle", muzzle_sdf, 0.35, head_w, "muzzle")
		add("jaw", jaw_sdf, 0.12, head_w, "muzzle")
		for s, sx, c in by_side(lambda sx: (sx * 0.7, 2.6, 2.7)):
			add("cheek" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.42, 0.62, 0.6)))(c), 0.25, head_w, "head")
		for s, sx, c in by_side(lambda sx: (sx * 0.52, 2.84, 4.02)):
			add("brow" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.29, 0.37, 0.29)))(c), 0.18, const_w(Head=1), "head")
		for s, sx, c in by_side(lambda sx: (sx * 0.56, 4.12, 3.5)):
			add("nose" + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.3, 0.34, 0.24)))(c), 0.16, const_w(Head=1), "muzzle")
		for s, sx, c in by_side(lambda sx: (sx * 0.6, 4.2, 3.74)):
			add("nostril" + s, (lambda c, R: lambda P: sd_ellipsoid(P, c, (0.1, 0.17, 0.13), R))(c, rot_y(sx * 20)), 0.05, None, "nostril", op="sub")
		# Small round ears, cupped at the front.
		for s, sx in SIDES.items():
			a, b = B["Ear" + s][0], B["Ear" + s][1]
			c = np.array(b) * 0.75 + np.array(a) * 0.25
			R = rot_y(sx * 26)

			def ear_w(P, a=a, b=b, s=s):
				k = smoothstep(0.0, 0.45, seg_t(P, a, b))
				return {"Ear" + s: k, "Head": 1 - k}
			add("ear" + s, (lambda c, R: lambda P: sd_ellipsoid(P, c, (0.21, 0.13, 0.29), R))(c, R), 0.09, ear_w, "ear", tau=0.015)
			add("cup" + s, (lambda c, R: lambda P: sd_ellipsoid(P, c, (0.12, 0.09, 0.18), R))(c + np.array([0, 0.13, 0.04]), R), 0.03, None, "cup", op="sub")
		# The mouth, then the lower tusks and front teeth standing in it.
		add("mouth", mouth_sdf, 0.02, None, "mouth", op="sub")
		add("teeth", teeth_sdf, 0.02, const_w(Jaw=1), "tooth", tau=0.01)
		# A little flat tail.
		t0, t1, t2, t3 = (np.array(B[n][0]) for n in ("Tail1", "Tail2", "Tail3", "Tail3"))
		t3 = np.array(B["Tail3"][1])

		def tail_sdf(P):
			q = P * np.array([0.62, 1, 1])
			return np.minimum(np.minimum(sd_roundcone(q, t0, t1, 0.17, 0.13), sd_roundcone(q, t1, t2, 0.13, 0.12)), sd_roundcone(q, t2, t3, 0.12, 0.1))

		def tail_w(P):
			z = P[:, 2]
			w3 = smoothstep(3.25, 3.05, z)
			w2 = smoothstep(3.65, 3.45, z) * (1 - w3)
			wh = 0.8 * smoothstep(3.6, 3.85, z)
			return {"Hips": wh, "Tail1": np.maximum(1 - w2 - w3 - wh, 0), "Tail2": w2, "Tail3": w3}
		add("tail", tail_sdf, 0.06, tail_w, "tail")
		# Stout legs like tree stumps, four blunt toes each.
		for s, sx in SIDES.items():
			for fb, g, par, r0, r1 in (("F", FRONT, "Chest", 0.72, 0.5), ("B", BACK, "Hips", 0.84, 0.52)):
				n, x = f"Leg{fb}{s}_", sx * LEG_X
				up, lo, ho = n + "Upper", n + "Lower", n + "Hoof"
				top, kn, an = ((x, *g[k]) for k in ("top", "knee", "ankle"))

				def upper_w(P, top=top, kn=kn, par=par, up=up, lo=lo):
					z = P[:, 2]
					wp = smoothstep(1.35, 2.5, z)
					wl = 0.5 * smoothstep(kn[2] + 0.3, kn[2] - 0.05, z)
					return {par: wp, up: np.maximum(1 - wp - wl, 0), lo: wl}
				add("thigh" + fb + s, (lambda a, b, p, q: lambda P: sd_roundcone(P, a, b, p, q))(top, kn, r0, r1), 0.35, upper_w, "leg")
				add("shin" + fb + s, (lambda a, b, p: lambda P: sd_roundcone(P, a, b, p, 0.45))(kn, an, r1), 0.12,
					chain_w(kn, an, lo, parent=up, child=ho, top=0.35, bottom=0.3), "leg")
				y = g["ankle"][0]

				def foot_w(P, lo=lo, ho=ho):
					k = smoothstep(0.55, 0.3, P[:, 2])
					return {ho: k, lo: 1 - k}
				add("foot" + fb + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.53, 0.54, 0.32)))((x, y, 0.2)), 0.12, foot_w, "leg")
				for i, a in enumerate((-66, -23, 23, 66)):
					a = math.radians(a)
					c = (x + 0.44 * math.sin(a), y + 0.42 * math.cos(a) + 0.02, 0.15)
					add("toe" + fb + s, (lambda c: lambda P: sd_ellipsoid(P, c, (0.17, 0.2, 0.18)))(c), 0.05, foot_w, "toe")
		return parts

	def weight_fix(self, P, W):
		"""The teeth stand inside the uncarved muzzle, so the parts alone would give them to the head."""
		t = (teeth_sdf(P) < 0.045) & (P[:, 2] > 2.45) & (P[:, 2] < 2.98)
		for b in W:
			W[b] = np.where(t, float(b == "Jaw"), W[b])

	def protect(self, P):
		near = smoothstep(0.1, 0.0, np.abs(mouth_sdf(P))) * smoothstep(2.6, 2.9, P[:, 1])
		face = 0.45 * smoothstep(2.4, 2.8, P[:, 1])
		ear = 0.6 * (P[:, 2] > 4.15) * (P[:, 1] > 1.7)
		tooth = 0.75 * (teeth_sdf(P) < 0.03) * (P[:, 2] > 2.5) * (P[:, 2] < 2.98)
		return np.clip(np.max([0.65 * near, face, ear, tooth], 0), 0, 1)

	def uv_boost(self, c):
		if c[1] > 2.2 and c[2] > 1.8:
			return 1.75
		if c[2] < 0.45:
			return 1.2
		return None

	# -- paint --
	def paint(self, parts, P, N, variant):
		n = len(P)
		x, y, z = P.T
		ax, nz = np.abs(x), N[:, 2]
		up = union_parts(parts)
		D = np.stack([p.sdf(P) for p in up], 1)
		region = np.array([p.region for p in up])[np.argmin(D, 1)]
		se = lambda c, r, e=0.3: soft_ell(P, c, r, e)
		pal = {
			"Grey": dict(skin=(136, 122, 146), top=(158, 144, 168), low=(230, 164, 168), muz=(204, 146, 160), ring=(226, 158, 164), toe=(92, 80, 100), ear=(230, 156, 164)),
			"Brown": dict(skin=(138, 94, 70), top=(164, 116, 86), low=(238, 186, 144), muz=(196, 138, 104), ring=(230, 168, 130), toe=(84, 56, 44), ear=(236, 164, 134)),
			"Pink": dict(skin=(236, 164, 168), top=(248, 190, 190), low=(252, 212, 204), muz=(242, 176, 178), ring=(226, 134, 146), toe=(168, 112, 122), ear=(222, 124, 138)),
			"Spotted": dict(skin=(88, 98, 118), top=(112, 124, 144), low=(150, 150, 166), muz=(116, 116, 136), ring=(70, 76, 96), toe=(54, 58, 72), ear=(214, 158, 166)),
		}[variant]
		c = {k: rgb(*v) for k, v in pal.items()}
		col = np.tile(c["skin"], (n, 1))
		col = mix(col, c["top"], 0.75 * smoothstep(0.1, 0.95, nz) * smoothstep(1.8, 3.6, z))
		legs = np.isin(region, ["leg", "toe"]) * smoothstep(1.55, 1.15, z)
		wave = 0.12 * np.sin(1.9 * y + 0.6) + 0.07 * np.sin(4.1 * y)
		under = smoothstep(2.15 + wave, 1.6 + wave, z) * smoothstep(0.35, -0.35, nz) * smoothstep(1.55, 1.0, ax + 0.4 * (z - 1.3))
		belly = np.maximum(under * smoothstep(-3.6, -2.9, y) * smoothstep(2.4, 1.6, y) * (1 - legs), 0)
		rng = random.Random({"Grey": 1, "Brown": 2, "Pink": 5, "Spotted": 8}[variant])
		body = np.isin(region, ["torso", "leg", "head"])
		cand = np.nonzero(body & (z > (1.9 if variant == "Spotted" else 2.4)))[0]

		def blobs(count, lo, hi, gap):
			"""Round-ish patches spread over the skin, at least `gap` apart."""
			f, took = np.full(n, -9.0), []
			for _ in range(4000):
				p = P[cand[rng.randrange(len(cand))]]
				if all(np.linalg.norm(p - q) > gap for q in took):
					took.append(p)
					r = rng.uniform(lo, hi)
					q = (P - p) / np.array([r, r * rng.uniform(1.0, 1.4), r])
					f = np.maximum(f, 1 - _len(q) * (1 + 0.1 * np.sin(3 * np.arctan2(P[:, 2] - p[2], P[:, 1] - p[1]) + p[0] * 9)))
				if len(took) >= count:
					break
			return f
		if variant == "Pink":
			f = blobs(70, 0.07, 0.17, 0.42)
			col = mix(col, rgb(158, 140, 156), 0.75 * smoothstep(0.0, 0.25, f))
		elif variant == "Spotted":
			f = blobs(19, 0.36, 0.68, 1.25)
			col = mix(col, rgb(240, 194, 196), smoothstep(0.0, 0.1, f))
		else:
			f = blobs(26, 0.16, 0.34, 0.7)
			col = mix(col, c["skin"] * 0.86, 0.45 * smoothstep(0.0, 0.5, f))
		col = mix(col, c["low"], 0.92 * belly)
		# Legs darken a little towards the feet.
		col = mix(col, c["skin"] * 0.84, 0.45 * smoothstep(1.3, 0.3, z))
		# Muzzle, jaw and cheeks.
		muz = smoothstep(2.75, 3.45, y + 0.35 * (2.9 - z)) * (z > 1.6)
		col = mix(col, c["muz"], muz * (0.45 if variant == "Spotted" else 0.8))
		chin = smoothstep(2.45, 2.0, z) * smoothstep(2.0, 2.8, y)
		col = mix(col, c["low"], 0.75 * chin)
		# Bristle dots on the upper lip.
		for sx in (-1, 1):
			for i in range(8):
				row, k = divmod(i, 4)
				col = mix(col, col * 0.72, 0.8 * smoothstep(1.2, 0.7, _len((np.stack([y, z], 1) - np.array([3.55 + 0.24 * k + 0.1 * row, 3.02 - 0.17 * row])) / 0.045)) * (sx * x > 0.85))
		# Soft folds round the neck and behind the cheeks.
		for y0, bend in ((1.08, 0.16), (1.6, 0.2), (2.05, 0.24)):
			line = np.abs(y - (y0 + bend * (3.1 - z) * 0.5))
			fold = smoothstep(0.085, 0.0, line) * smoothstep(3.95, 3.2, z) * (z > 1.7) * (y < 2.6)
			col = mix(col, col * 0.72, 0.6 * fold)
		shade = 0.93 + 0.1 * smoothstep(-0.2, 0.9, nz) - 0.09 * smoothstep(0.0, -0.8, nz)
		col = col * shade[:, None]
		# Eye rings.
		for e in self.eyes:
			ring = soft_ell(P, self.unwarp(e.c), (0.4, 0.4, 0.36), 0.2)
			col = mix(col, c["ring"], 0.85 * ring)
		# Ears: inside.
		ear = region == "ear"
		col = mix(col, c["ear"], 0.9 * ear * smoothstep(0.2, 0.6, N[:, 1]) * smoothstep(4.12, 4.25, z))
		# Nostrils: dark holes with a soft rim.
		for sx in (-1, 1):
			q = se((sx * 0.6, 4.2, 3.72), (0.17, 0.25, 0.2), 0.25)
			col = mix(col, col * 0.75, 0.7 * q)
			q = se((sx * 0.6, 4.2, 3.7), (0.11, 0.18, 0.17), 0.2)
			col = mix(col, c["toe"] * 0.45, q)
		# Toenails.
		nail = (region == "toe") * smoothstep(0.35, 0.6, _len(N[:, :2])) * smoothstep(0.02, 0.06, z) * smoothstep(0.3, 0.22, z)
		col = mix(col, c["toe"], nail)
		# Inside of the mouth: deep pink, darker at the back, the tongue's pad paler on the floor.
		dz = z - mouth_z(y)
		c_in = cavity(P)
		depth = 0.02 + 0.3 * c_in
		inside = (np.abs(mouth_sdf(P)) < 0.05) & (np.abs(dz) < depth + 0.04) & (c_in > 0.02) & (y > 2.6)
		pink = mix(np.tile(rgb(226, 112, 124), (n, 1)), np.tile(rgb(140, 52, 68), (n, 1)), smoothstep(3.7, 2.8, y))
		tongue = smoothstep(0.62, 0.42, ax) * smoothstep(4.12, 3.95, y) * (dz < 0)
		pink = mix(pink, rgb(244, 154, 160), 0.8 * tongue)
		pink = mix(np.tile(rgb(120, 44, 56), (n, 1)), pink, smoothstep(0.15, 0.7, c_in))  # dark behind the lips
		col = np.where(inside[:, None], pink, col)
		lipline = smoothstep(LIP + 0.05, LIP, np.abs(dz)) * (y > 2.65) * ~inside * (np.isin(region, ["muzzle", "head"]))
		col = mix(col, mix(c["skin"] * 0.42, rgb(120, 44, 56), 0.4), 0.85 * lipline)
		tooth = (teeth_sdf(P) < 0.035) & (z > 2.53) & (z < 2.99)
		col = np.where(tooth[:, None], mix(rgb(244, 226, 184), rgb(255, 250, 232), smoothstep(2.55, 2.85, z)), col)
		return np.clip(col, 0, 1)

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
		b["Spine"] = (Rx(-1.5 + 0.4 * s(3)), None)
		b["Chest"] = (Rx(-3.0 + 1.5 * up), V(0, 0, -0.12 + 0.06 * up))
		b["Neck"] = (Rz(7 * s(2) * (1 - up)) @ Rx(-14 + 3 * up + 1.6 * tear), None)
		b["Head"] = (Rz(4 * s(2, 0.1)) @ Ry(3 * s(4) * (1 - up)) @ Rx(-13 + 6 * up + 3.5 * tear), None)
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
		b["Neck"] = (Rz(0.6 * sh) @ Rx(k([(0, 0), (3, 7), (8, 4), (12, 12), (16, 9), (19, -6), (23, 3), (32, 0)])), None)
		b["Head"] = (Rz(sh) @ Rx(k([(0, 0), (3, 9), (7, 12), (12, 22), (16, 18), (19.5, -4), (23, 5), (32, 0)])), None)
		b["Jaw"] = (Rx(-k([(0, 0), (3, 8), (7, 26), (12, 44), (16, 40), (19, 14), (22, 20), (26, 5), (32, 0)])), None)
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
		b["Hips"] = (Ry(1.6 * sway) @ Rx(-1.0 + 0.4 * br), V(0.07 * sway, 0, -0.24 + 0.025 * br))
		b["Spine"] = (Rx(-1.0 + 1.1 * br), V(0, 0, 0.065 * br))
		b["Chest"] = (Rx(-2.5 + 0.9 * br), V(0, 0, 0.05 * br))
		b["Neck"] = (Rz(3 * s(1, -0.1)) @ Rx(-7 + 1.8 * s(4, -0.12)), None)
		b["Head"] = (Rz(2.5 * s(1, -0.2)) @ Ry(3 * sway) @ Rx(-8 + 2.2 * s(4, -0.2)), None)
		b["Jaw"] = (Rx(-9 - 3.5 * s(4, -0.05)), None)
		self.ears(b, 40 + 3 * br, 40 + 3 * br - 26 * pulse(t, 0.55, 0.05))
		self.tail(b, -3, 4 * s(1, -0.2))


if __name__ == "__main__":
	L.run_quad(Hippo())
