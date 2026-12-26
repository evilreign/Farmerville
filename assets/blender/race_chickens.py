"""The chickens of the rooster race: hands from the old west, monsters and royalty, all built on the ordinary chicken.

    /tmp/bvenv/bin/python assets/blender/race_chickens.py Frost            # one: texture, model, checks
    /tmp/bvenv/bin/python assets/blender/race_chickens.py --draft Frost    # quick look, written to /tmp/racedraft
Creatures: Dusty, Sheriff, Nugget, Moss, Frost, Magma, Hydra, Cosmos, and the second one of each zone: Pippin, Casey,
Bandit, Idol, Boo, Captain, Cog, Zephyr, Prism. Every run also renders assets/previews/race_chicken_<name>.png.

Each is chicken.py's body, bones and gaits with extra parts and its own paint, exported to
assets/Animals/RaceChicken_<Name>.glb. The skeleton is the chicken's own, so the Chicken_* clips play on them and there
are no new animations to import. The name keeps them apart from the farm's chickens: they never turn up in the wild.
"""
from __future__ import annotations

import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bird_common as bc  # noqa: E402
import name_animal_roots  # noqa: E402
from bird_common import (Part, SIDES, chain_w, const_w, mix, rgb, rot_x, sd_ellipsoid, sd_roundcone,  # noqa: E402
	sd_sphere, smin, smoothstep, soft_ell, paint_eyes)
from chicken import Chicken  # noqa: E402

DRAFT = "--draft" in sys.argv
if DRAFT:
	bc.OUT_ANIMALS = bc.OUT_TEX = bc.OUT_PREV = "/tmp/racedraft"


def cone(a, b, r0, r1=0.012):
	return lambda P: sd_roundcone(P, a, b, r0, r1)


def path(pts, radii):
	"""A tapering tube through pts."""
	def f(P):
		d = sd_roundcone(P, pts[0], pts[1], radii[0], radii[1])
		for i in range(1, len(pts) - 1):
			d = smin(d, sd_roundcone(P, pts[i], pts[i + 1], radii[i], radii[i + 1]), 0.015)
		return d
	return f


def noise(P, scale, seed=0):
	"""Cheap smooth noise, about -1 to 1."""
	rng = np.random.default_rng(seed)
	out = np.zeros(len(P))
	for i in range(6):
		w = rng.normal(size=3)
		w = w / np.linalg.norm(w) * scale * (1 + 0.35 * i)
		out += np.sin(P @ w + rng.uniform(0, 6.28)) / (1 + 0.5 * i)
	return out / 2.4


def cells(P, size, seed=0):
	"""Distance to the nearest and second nearest of scattered points: cracks run where they are equal."""
	rng = np.random.default_rng(seed)
	lo, hi = P.min(0) - 2 * size, P.max(0) + 2 * size
	n = np.ceil((hi - lo) / size).astype(int) + 1
	pts = lo + (np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1) + rng.uniform(0.1, 0.9, (*n, 3))) * size
	home = ((P - lo) / size).astype(int)
	d1, d2 = np.full(len(P), 9.0), np.full(len(P), 9.0)
	for i in range(27):  # only the cells next door can matter
		at = home + (i // 9 - 1, i // 3 % 3 - 1, i % 3 - 1)
		d = np.linalg.norm(P - pts[at[:, 0], at[:, 1], at[:, 2]], axis=1)
		d2 = np.minimum(d2, np.maximum(d, d1))
		d1 = np.minimum(d1, d)
	return d1, d2


class RaceChicken(Chicken):
	SPECIES = "RaceChicken"
	VOXEL = 0.022 if DRAFT else 0.014
	TARGET_TRIS = 3800
	TRIS = (2000, 5600)
	LO = (-0.75, -1.25, -0.03)
	HI = (0.75, 0.85, 2.45)
	DROP = ("comb",)  # chicken parts this one doesn't have
	EYE = (0.03, 0.03, 0.032)
	IRIS = rgb(232, 140, 40)
	# base, light, deep, neck, wing edge, tail, legs, beak, comb
	PAL = {}

	def build_parts(self):
		parts = [p for p in super().build_parts() if p.name not in self.DROP and not (p.name.startswith("wattle") and "wattle" in self.DROP)]
		return parts + self.extras()

	def extras(self):
		return []

	def shade(self, col, region, P, N, fp):
		return col

	def paint(self, parts, P, N, variant, fp):
		x, y, z, nz = P[:, 0], P[:, 1], P[:, 2], N[:, 2]
		D = np.stack([p.sdf(P) for p in parts], 1)
		region = np.array([p.region for p in parts])[np.argmin(D, 1)]
		c = self.PAL
		col = np.tile(c["base"], (len(P), 1))
		col = mix(col, c["light"], 0.6 * smoothstep(0.1, 0.9, nz))
		col = mix(col, c["deep"], 0.55 * smoothstep(0.0, -0.8, nz))
		neck = np.isin(region, ["neck", "head"]) * smoothstep(1.05, 1.35, z)
		strokes = 0.5 + 0.5 * np.sin(np.arctan2(x, y - 0.3) * 12 + z * 7)
		col = mix(col, c["neck"], neck * (0.65 + 0.3 * strokes))
		wing = region == "wing"
		e, _ = bc.scallops(y, z, 0.085, 0.07)
		col = np.where(wing[:, None], mix(mix(col, c["edge"], 0.35), c["edge"], 0.6 * e), col)
		col = np.where((region == "tail")[:, None], mix(c["tail"], c["edge"], 0.4 * (0.5 + 0.5 * np.cos(np.arctan2(y + 0.45, z - 1.1) * 26))), col)
		leg = np.isin(region, ["leg"])
		col = np.where(leg[:, None], c["leg"] * (0.9 + 0.1 * np.cos((z - 0.04) * 120))[:, None], col)
		col = np.where((region == "beak")[:, None], mix(c["beak"], c["beak"] * 0.7, smoothstep(0.57, 0.66, y)), col)
		comb = np.isin(region, ["comb", "wattle"])
		col = np.where(comb[:, None], mix(c["comb"], c["comb"] * 1.2, smoothstep(0, 0.8, nz)), col)
		col = self.shade(col, region, P, N, fp)
		return paint_eyes(P, np.clip(col, 0, 1), fp, self.EYE, self.IRIS, ring=1.7)


def cowboy_hat(col="hat", brim=0.27, top=0.0):
	"""Brim curled up at the sides, a creased crown, and a band."""
	c = np.array((0, 0.385, 1.715 + top))

	def brim_sdf(P):
		q = P - c
		r = np.sqrt((q[:, 0] / 0.92) ** 2 + (q[:, 1] / 1.12) ** 2)
		h = q[:, 2] - 1.9 * q[:, 0] ** 2 + 0.55 * q[:, 1] ** 2 + 0.12 * q[:, 1]
		return bc.smax(np.abs(h) * 0.8 - 0.018, r - brim, 0.012)

	def crown_sdf(P):
		q = P - c
		d = sd_ellipsoid(P, tuple(c + (0, 0, 0.09)), (0.135, 0.165, 0.15))
		return bc.smax(d, -sd_ellipsoid(P, tuple(c + (0, 0, 0.27)), (0.045, 0.2, 0.07)), 0.03)

	def band_sdf(P):
		q = P - c
		return bc.smax(sd_ellipsoid(P, tuple(c + (0, 0, 0.09)), (0.146, 0.176, 0.161)), np.abs(q[:, 2] - 0.055) - 0.026, 0.008)
	w = const_w(Head=1)
	return [Part("brim", brim_sdf, 0.0, w, col, tau=0.01), Part("crown", crown_sdf, 0.02, w, col, tau=0.01), Part("band", band_sdf, 0.0, w, col + "band", tau=0.006)]


def bandana():
	"""A cloth round the neck, its point on the chest and its knot behind."""
	def wrap(P):
		d = sd_roundcone(P, (0, 0.17, 0.98), (0, 0.29, 1.3), 0.235, 0.16)
		return bc.smax(d, np.abs(P[:, 2] - 1.2 + 0.5 * (P[:, 1] - 0.27)) - 0.05, 0.02)

	def point(P):
		return smin(sd_ellipsoid(P, (0, 0.435, 1.09), (0.13, 0.045, 0.07), rot_x(-14)), cone((0, 0.45, 1.07), (0, 0.47, 0.93), 0.05, 0.012)(P), 0.05)
	w = const_w(Neck=0.6, Chest=0.4)
	out = [Part("wrap", wrap, 0.0, w, "cloth", tau=0.01), Part("point", point, 0.02, w, "cloth", tau=0.01)]
	for sx in (-1, 1):
		out.append(Part("knot", cone((sx * 0.02, 0.07, 1.29), (sx * 0.12, -0.05, 1.26), 0.035, 0.022), 0.012, w, "cloth", tau=0.01))
	return out


class Dusty(RaceChicken):
	"""Dusty: a trail hand. Red-brown feathers, a felt hat and a red bandana."""
	VARIANTS = ["Dusty"]
	PAL = dict(base=rgb(182, 98, 52), light=rgb(224, 144, 80), deep=rgb(126, 62, 38), neck=rgb(236, 170, 84), edge=rgb(112, 56, 36),
		tail=rgb(52, 70, 66), leg=rgb(236, 186, 84), beak=rgb(244, 192, 88), comb=rgb(212, 58, 50))

	def extras(self):
		return cowboy_hat() + bandana()

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		felt = mix(rgb(176, 128, 78), rgb(214, 168, 112), smoothstep(-0.3, 0.9, N[:, 2]))
		col = np.where((region == "hat")[:, None], felt, col)
		col = np.where((region == "hatband")[:, None], rgb(94, 54, 38), col)
		d1, _ = cells(P, 0.075, 5)
		cloth = mix(mix(rgb(188, 40, 42), rgb(228, 70, 60), smoothstep(-0.4, 0.8, N[:, 2])), rgb(255, 240, 226), smoothstep(0.021, 0.014, d1))
		return np.where((region == "cloth")[:, None], cloth, col)


class Sheriff(RaceChicken):
	"""Sheriff Strut: black feathers, white hat, a tin star and a moustache he is proud of."""
	VARIANTS = ["Sheriff"]
	PAL = dict(base=rgb(56, 58, 72), light=rgb(92, 98, 118), deep=rgb(34, 34, 46), neck=rgb(78, 84, 108), edge=rgb(28, 30, 42),
		tail=rgb(34, 72, 82), leg=rgb(226, 176, 84), beak=rgb(244, 192, 88), comb=rgb(212, 58, 50))
	STAR = (0.125, 0.47, 1.0)

	def extras(self):
		out = cowboy_hat(brim=0.285)
		sx0, sy0, sz0 = self.STAR

		def star(P):
			q = P - np.array(self.STAR)
			a = np.arctan2(q[:, 0], q[:, 2])
			tri = np.abs(((a * 5 / (2 * np.pi)) % 1) * 2 - 1)
			return bc.smax((np.hypot(q[:, 0], q[:, 2]) - (0.048 + 0.052 * tri)) * 0.75, np.abs(q[:, 1] + 0.45 * q[:, 0]) - 0.03, 0.008)
		out.append(Part("star", star, 0.0, const_w(Chest=1), "tin", tau=0.006))
		for sx in (-1, 1):
			pts = [(sx * 0.012, 0.6, 1.5), (sx * 0.085, 0.585, 1.47), (sx * 0.15, 0.555, 1.485), (sx * 0.18, 0.54, 1.54)]
			out.append(Part("tache", path(pts, [0.034, 0.034, 0.022, 0.01]), 0.01, const_w(Head=1), "tache", tau=0.01))

		def vest(P):  # a leather waistcoat, open at the front
			d = np.abs(self.torso_sdf(P) - 0.014) - 0.016
			d = bc.smax(d, np.abs(P[:, 1] - 0.18) - 0.17, 0.02)
			return bc.smax(d, np.where(P[:, 1] > 0.1, 0.09 - np.abs(P[:, 0]), -1.0), 0.015)
		out.append(Part("vest", vest, 0.0, const_w(Chest=0.7, Spine=0.3), "vest", tau=0.008))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		felt = mix(rgb(214, 204, 186), rgb(252, 246, 232), smoothstep(-0.3, 0.9, N[:, 2]))
		col = np.where((region == "hat")[:, None], felt, col)
		col = np.where((region == "hatband")[:, None], rgb(72, 46, 38), col)
		col = np.where((region == "tin")[:, None], mix(rgb(226, 166, 52), rgb(255, 230, 130), smoothstep(-0.1, 0.9, N[:, 2] + 0.4 * N[:, 1])), col)
		col = np.where((region == "tache")[:, None], rgb(240, 234, 224), col)
		hide = mix(rgb(132, 82, 50), rgb(172, 112, 68), 0.5 + 0.5 * noise(P, 14, 2))
		hide = mix(hide, rgb(232, 196, 140), smoothstep(0.02, 0.008, np.abs(np.abs(x) - 0.115)) * (y > 0.1))
		return np.where((region == "vest")[:, None], hide, col)


class Nugget(RaceChicken):
	"""Nugget: an old prospector gone gold all over. A lamp on the helmet, a beard, a pickaxe on the back."""
	VARIANTS = ["Nugget"]
	PAL = dict(base=rgb(234, 170, 46), light=rgb(255, 224, 112), deep=rgb(176, 110, 30), neck=rgb(255, 208, 84), edge=rgb(196, 122, 30),
		tail=rgb(212, 136, 34), leg=rgb(150, 108, 74), beak=rgb(250, 206, 120), comb=rgb(212, 58, 50))

	def extras(self):
		w = const_w(Head=1)
		dome = lambda P: bc.smax(sd_ellipsoid(P, (0, 0.39, 1.69), (0.16, 0.185, 0.17)), 1.685 - P[:, 2], 0.012)
		rim = lambda P: bc.smax(sd_ellipsoid(P, (0, 0.41, 1.69), (0.2, 0.235, 0.2)), np.abs(P[:, 2] - 1.69) - 0.018, 0.01)
		out = [Part("dome", dome, 0.0, w, "helmet", tau=0.01), Part("rim", rim, 0.01, w, "helmet", tau=0.01),
			Part("lampcase", cone((0, 0.52, 1.79), (0, 0.6, 1.8), 0.062, 0.062), 0.008, w, "iron", tau=0.008),
			Part("lamp", lambda P: sd_sphere(P, (0, 0.638, 1.805), 0.05), 0.0, w, "lamp", tau=0.006)]
		for sx, L in ((0, 0.27), (-0.055, 0.2), (0.055, 0.2)):
			out.append(Part("beard", path([(sx, 0.53, 1.475), (sx * 1.4, 0.545, 1.475 - 0.55 * L), (sx * 1.1, 0.53, 1.475 - L)], [0.05, 0.05, 0.014]), 0.02, w, "beard", tau=0.01))
		b = const_w(Spine=0.6, Hips=0.4)
		out.append(Part("handle", cone((-0.32, -0.02, 1.0), (0.24, -0.26, 1.62), 0.026, 0.026), 0.0, b, "wood", tau=0.006))
		out.append(Part("pick", path([(0.02, -0.16, 1.78), (0.13, -0.21, 1.68), (0.24, -0.26, 1.6), (0.35, -0.3, 1.47), (0.4, -0.31, 1.33)], [0.01, 0.036, 0.046, 0.036, 0.01]), 0.006, b, "iron", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		gold = np.isin(region, ["body", "wing", "neck", "drum"])
		col = mix(col, rgb(255, 250, 206), gold * smoothstep(0.62, 0.85, noise(P, 26, 6)) * 0.8)
		d1, _ = cells(P, 0.05, 3)
		for name, c0, c1 in (("helmet", rgb(150, 92, 50), rgb(204, 138, 78)), ("iron", rgb(84, 88, 102), rgb(152, 158, 174)), ("beard", rgb(206, 202, 196), rgb(255, 252, 246)),
				("wood", rgb(120, 78, 48), rgb(168, 116, 72)), ("lamp", rgb(255, 236, 150), rgb(255, 252, 214))):
			col = np.where((region == name)[:, None], mix(c0, c1, smoothstep(-0.4, 0.8, N[:, 2])), col)
		return col


class Moss(RaceChicken):
	"""Mossbeak: half hen, half forest floor. A toadstool for a comb, leaves for a tail."""
	VARIANTS = ["Moss"]
	PAL = dict(base=rgb(104, 150, 62), light=rgb(156, 196, 88), deep=rgb(66, 98, 50), neck=rgb(134, 98, 62), edge=rgb(62, 118, 58),
		tail=rgb(94, 164, 66), leg=rgb(140, 104, 70), beak=rgb(214, 168, 96), comb=rgb(214, 78, 62))

	def extras(self):
		out = []

		def shroom(at, r, h, bone, name, tilt=0.0):
			ax, ay, az = at
			top = (ax + tilt * h, ay - 0.1 * h, az + h)
			out.append(Part(name + "stem", cone(at, top, r * 0.3, r * 0.24), 0.02, const_w(**{bone: 1}), "stem"))

			def cap(P, top=top, r=r):
				d = sd_ellipsoid(P, (top[0], top[1], top[2]), (r, r, r * 0.72))
				return bc.smax(d, (top[2] - 0.12 * r) - P[:, 2], 0.012)
			out.append(Part(name + "cap", cap, 0.008, const_w(**{bone: 1}), "cap"))
		shroom((0, 0.36, 1.66), 0.27, 0.2, "Head", "crown")
		shroom((0.12, -0.12, 1.2), 0.13, 0.2, "Spine", "back1", 0.25)
		shroom((-0.13, -0.24, 1.2), 0.1, 0.26, "Hips", "back2", -0.3)
		for i, (sx, a, L) in enumerate(((0, 52, 0.62), (-1, 34, 0.56), (1, 34, 0.56), (-1, 66, 0.5), (1, 66, 0.5))):
			t = np.radians(a)
			c = (sx * 0.16, -0.5 - np.cos(t) * L * 0.55, 1.22 + np.sin(t) * L * 0.55)
			out.append(Part(f"leaf{i}", (lambda c, L, a, sx: lambda P: sd_ellipsoid(P, c, (0.13, L * 0.6, 0.026), bc.rot_y(sx * 24) @ rot_x(-a)))(c, L, a, sx),
				0.03, const_w(Tail1=0.5, Tail2=0.5), "leaf"))
		for sx in (-1, 1):
			out.append(Part("sprig", (lambda sx: lambda P: sd_ellipsoid(P, (sx * 0.17, 0.3, 1.2), (0.035, 0.11, 0.07), bc.rot_z(sx * 30)))(sx), 0.02, const_w(Neck=1), "leaf"))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		body = np.isin(region, ["body", "neck", "drum"])
		col = mix(col, rgb(86, 62, 44), body * smoothstep(0.35, 0.7, noise(P, 17, 3)) * 0.75)
		col = mix(col, rgb(196, 220, 110), body * smoothstep(0.55, 0.8, noise(P, 30, 5)) * 0.6)
		cap = region == "cap"
		d1, _ = cells(P, 0.13, 4)
		spots = smoothstep(0.045, 0.034, d1)
		red = mix(rgb(206, 62, 52), rgb(238, 104, 74), smoothstep(-0.2, 0.9, N[:, 2]))
		red = mix(red, rgb(255, 246, 226), spots)
		col = np.where(cap[:, None], np.where((N[:, 2] < -0.3)[:, None], rgb(244, 224, 188), red), col)
		col = np.where((region == "stem")[:, None], rgb(246, 232, 204), col)
		leaf = region == "leaf"
		vein = smoothstep(0.86, 0.98, np.cos((np.abs(x) * 60 + (y - z) * 26)))
		green = mix(mix(rgb(82, 158, 64), rgb(150, 206, 82), smoothstep(1.2, 1.75, z)), rgb(206, 232, 130), 0.6 * vein)
		return np.where(leaf[:, None], green, col)


class Frost(RaceChicken):
	"""Frostfeather: grown out of a glacier, spikes and all."""
	VARIANTS = ["Frost"]
	IRIS = rgb(255, 255, 255)
	PAL = dict(base=rgb(168, 214, 240), light=rgb(240, 250, 255), deep=rgb(104, 152, 210), neck=rgb(246, 252, 255), edge=rgb(96, 164, 226),
		tail=rgb(120, 190, 238), leg=rgb(86, 128, 190), beak=rgb(120, 146, 200), comb=rgb(96, 200, 246))

	def extras(self):
		out = []

		def shard(a, b, r, bones, k=0.012):
			out.append(Part("shard", cone(a, b, r * 1.15, 0.016), k, bones, "ice", tau=0.01))
		for y, h, r in ((0.52, 0.17, 0.035), (0.45, 0.3, 0.045), (0.36, 0.42, 0.055), (0.27, 0.32, 0.045), (0.2, 0.2, 0.035)):
			shard((0, y, 1.67), (0, y - 0.45 * h, 1.67 + h), r, const_w(Head=1))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for sx, a, L in ((0, 58, 0.85), (-0.5, 48, 0.75), (0.5, 48, 0.75), (-1, 34, 0.62), (1, 34, 0.62), (0, 28, 0.6)):
			t = np.radians(a)
			shard((sx * 0.08, -0.42, 1.12), (sx * 0.4, -0.42 - np.cos(t) * L, 1.12 + np.sin(t) * L), 0.075, tail)
		for y, h, b in ((0.05, 0.26, "Spine"), (-0.12, 0.34, "Hips"), (-0.28, 0.28, "Hips")):
			for sx in (-1, 1):
				shard((sx * 0.09, y, 1.2), (sx * 0.24, y - 0.16, 1.2 + h), 0.05, const_w(**{b: 1}))
		for s, sx in SIDES.items():
			for y, L in ((-0.3, 0.3), (-0.18, 0.22)):
				shard((sx * 0.33, y, 0.95), (sx * 0.44, y - L, 0.9), 0.04, const_w(**{f"Wing{s}_Lower": 1}))
			shard((sx * 0.1, 0.46, 1.5), (sx * 0.16, 0.42, 1.3), 0.03, const_w(Head=1))  # cheek icicles
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		ice = region == "ice"
		facet = 0.5 + 0.5 * np.sign(np.sin(np.arctan2(N[:, 0], N[:, 1]) * 3))
		c = mix(rgb(92, 176, 240), rgb(214, 244, 255), 0.35 + 0.5 * facet)
		c = mix(c, rgb(255, 255, 255), smoothstep(1.75, 2.05, z) * 0.6)
		col = np.where(ice[:, None], c, col)
		d1, d2 = cells(P, 0.16, 2)
		crack = smoothstep(0.012, 0.0, d2 - d1) * np.isin(region, ["body", "drum"])
		col = mix(col, rgb(255, 255, 255), 0.75 * crack)
		return mix(col, rgb(255, 255, 255), smoothstep(0.55, 0.9, N[:, 2]) * np.isin(region, ["body", "wing"]) * 0.6)


class Magma(RaceChicken):
	"""Magmaclaw: cooled lava on the outside, still molten inside, on fire at both ends."""
	VARIANTS = ["Magma"]
	IRIS = rgb(255, 240, 120)
	PAL = dict(base=rgb(66, 52, 58), light=rgb(98, 78, 80), deep=rgb(40, 30, 38), neck=rgb(84, 56, 56), edge=rgb(48, 36, 42),
		tail=rgb(255, 130, 40), leg=rgb(74, 58, 62), beak=rgb(250, 176, 66), comb=rgb(255, 110, 40))

	def extras(self):
		out = []

		def flame(a, L, r, lean, bones, side=0.0):
			ax, ay, az = a
			pts = [a, (ax + side * 0.35 * L, ay - lean * 0.45 * L, az + 0.35 * L), (ax + side * 0.25 * L, ay - lean * 0.6 * L, az + 0.68 * L), (ax + side * 0.6 * L, ay - lean * 1.0 * L, az + L)]
			out.append(Part("flame", path(pts, [r * 0.8, r, r * 0.6, 0.012]), 0.03, bones, "fire", tau=0.01))
		for y, L, r in ((0.5, 0.22, 0.05), (0.4, 0.42, 0.075), (0.28, 0.34, 0.06)):
			flame((0, y, 1.66), L, r, 0.55, const_w(Head=1))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for side, L, r, lean in ((0, 1.0, 0.13, 0.55), (-0.5, 0.8, 0.1, 0.7), (0.5, 0.8, 0.1, 0.7), (-0.9, 0.55, 0.075, 0.9), (0.9, 0.55, 0.075, 0.9)):
			flame((side * 0.12, -0.42, 1.12), L, r, lean, tail, side)
		for s, sx in SIDES.items():
			out.append(Part("horn", path([(sx * 0.08, 0.38, 1.66), (sx * 0.2, 0.36, 1.74), (sx * 0.27, 0.44, 1.86), (sx * 0.25, 0.55, 1.95)], [0.05, 0.043, 0.03, 0.008]),
				0.012, const_w(Head=1), "horn", tau=0.01))
			for y, z, r in ((0.02, 1.22, 0.1), (-0.2, 1.27, 0.09), (0.14, 1.12, 0.075)):
				out.append(Part("plate", (lambda c, r: lambda P: sd_ellipsoid(P, c, (r, r * 1.1, r * 0.75)))((sx * 0.13, y, z), r), 0.01, const_w(Spine=0.5, Hips=0.5), "body"))
		return out

	def shade(self, col, region, P, N, fp):
		z = P[:, 2]
		rock = np.isin(region, ["body", "neck", "wing", "drum", "head"])
		d1, d2 = cells(P + 0.02 * noise(P, 20, 8)[:, None], 0.17, 6)
		w = d2 - d1
		glow = rock * (region != "head")
		col = mix(col, rgb(196, 48, 26), glow * smoothstep(0.05, 0.022, w))
		col = mix(col, rgb(255, 146, 40), glow * smoothstep(0.026, 0.012, w))
		col = mix(col, rgb(255, 236, 130), glow * smoothstep(0.011, 0.003, w))
		fire = np.isin(region, ["fire", "tail"])
		h = np.where(P[:, 1] > 0, smoothstep(1.66, 2.05, z), smoothstep(1.1, 2.0, z)) + 0.12 * noise(P, 22, 9)
		c = mix(rgb(255, 238, 130), rgb(255, 158, 44), smoothstep(0.0, 0.4, h))
		c = mix(c, rgb(226, 58, 34), smoothstep(0.45, 0.95, h))
		col = np.where(fire[:, None], c, col)
		horn = region == "horn"
		return np.where(horn[:, None], mix(rgb(70, 54, 60), rgb(250, 226, 186), smoothstep(1.68, 1.9, z)), col)


class Hydra(RaceChicken):
	"""Hydracluck: three heads, one opinion. A dragon as far as the drumsticks."""
	VARIANTS = ["Hydra"]
	DROP = ("comb", "wattle", "tail")
	IRIS = rgb(255, 214, 60)
	PAL = dict(base=rgb(64, 142, 118), light=rgb(110, 190, 146), deep=rgb(38, 88, 92), neck=rgb(78, 162, 128), edge=rgb(128, 74, 160),
		tail=rgb(64, 142, 118), leg=rgb(214, 168, 78), beak=rgb(244, 196, 92), comb=rgb(150, 84, 184))
	HEADS = {-1: (-0.36, 0.44, 1.42), 1: (0.36, 0.44, 1.42)}

	def extras(self):
		out = []
		for sx, (hx, hy, hz) in self.HEADS.items():
			pts = [(sx * 0.12, 0.12, 1.02), (sx * 0.27, 0.24, 1.18), (sx * 0.34, 0.33, 1.34), (hx, hy - 0.02, hz)]
			out.append(Part("neck2", path(pts, [0.15, 0.105, 0.085, 0.085]), 0.07, chain_w(pts, ["Neck", "Neck2", "Head"], blend=0.3, start="Chest"), "neck"))
			out.append(Part("head2", (lambda c: lambda P: sd_ellipsoid(P, c, (0.105, 0.13, 0.112)))((hx, hy, hz)), 0.05, const_w(Head=1), "head"))
			out.append(Part("beak2", cone((hx, hy + 0.1, hz - 0.01), (hx, hy + 0.23, hz - 0.05), 0.048, 0.012), 0.02, const_w(Head=1), "beak"))
			for e in (-1, 1):
				out.append(Part("horn2", cone((hx + e * 0.05, hy - 0.04, hz + 0.08), (hx + e * 0.09, hy - 0.2, hz + 0.24), 0.03, 0.006), 0.01, const_w(Head=1), "horn", tau=0.01))
		for e in (-1, 1):
			out.append(Part("horn", path([(e * 0.06, 0.38, 1.67), (e * 0.11, 0.26, 1.82), (e * 0.1, 0.12, 1.93)], [0.042, 0.03, 0.007]), 0.01, const_w(Head=1), "horn", tau=0.01))
		tail = [(0, -0.4, 1.05), (0, -0.62, 1.02), (0, -0.84, 1.12), (0, -0.98, 1.34), (0, -0.96, 1.58)]
		tw = chain_w(tail, ["Hips", "Tail1", "Tail2", "Tail2"], blend=0.4)
		out.append(Part("dtail", path(tail, [0.2, 0.13, 0.09, 0.06, 0.03]), 0.08, tw, "neck2"))
		out.append(Part("spade", lambda P: smin(sd_ellipsoid(P, (0, -0.95, 1.66), (0.13, 0.035, 0.08)), sd_roundcone(P, (0, -0.95, 1.68), (0, -0.92, 1.86), 0.06, 0.008), 0.03),
			0.015, const_w(Tail2=1), "spike", tau=0.01))
		ridge = [((0, 0.2, 1.5), 0.13, "Neck2"), ((0, 0.12, 1.32), 0.15, "Neck"), ((0, 0.0, 1.22), 0.2, "Spine"), ((0, -0.15, 1.25), 0.24, "Hips"), ((0, -0.31, 1.24), 0.21, "Hips"),
			((0, -0.52, 1.12), 0.17, "Tail1"), ((0, -0.72, 1.12), 0.14, "Tail1")]
		for (rx, ry, rz), h, b in ridge:
			out.append(Part("ridge", cone((rx, ry, rz), (rx, ry - 0.45 * h, rz + h), 0.05, 0.008), 0.012, const_w(**{b: 1}), "spike", tau=0.01))
		for s, sx in SIDES.items():  # clawed, webbed wing edge
			for y, L in ((0.02, 0.24), (-0.16, 0.3), (-0.33, 0.3)):
				out.append(Part("claw", cone((sx * 0.33, y, 1.05), (sx * 0.52, y - 0.14, 1.05 + L), 0.035, 0.008), 0.012, const_w(**{f"Wing{s}_Upper": 0.5, f"Wing{s}_Lower": 0.5}), "spike", tau=0.01))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		skin = np.isin(region, ["body", "neck", "neck2", "drum", "head"])
		e, _ = bc.scallops(np.arctan2(x, z - 0.7) * 0.5 + y * 0.2, y * 0.8 + z * 0.8, 0.075, 0.06)
		col = np.where(skin[:, None], mix(col, rgb(34, 92, 88), 0.55 * e), col)
		front = np.isin(region, ["body", "neck"]) * smoothstep(0.35, 0.8, N[:, 1]) * smoothstep(1.4, 1.2, z)
		bands = 0.5 + 0.5 * np.cos(z * 62)
		col = mix(col, mix(rgb(238, 200, 104), rgb(202, 150, 66), 0.6 * bands), front)
		col = np.where((region == "spike")[:, None], mix(rgb(122, 62, 160), rgb(216, 140, 232), smoothstep(-0.2, 0.9, N[:, 2])), col)
		col = np.where((region == "horn")[:, None], rgb(248, 226, 180), col)
		for sx, c in self.HEADS.items():  # the other two pairs of eyes
			for e in (-1, 1):
				q = np.array(c) + np.array([e * 0.093, 0.035, 0.025])
				col = mix(col, self.IRIS, soft_ell(P, q, (0.045, 0.045, 0.045), 0.12))
				col = mix(col, rgb(24, 20, 26), soft_ell(P, q + np.array([e * 0.004, 0.004, 0]), (0.025, 0.02, 0.036), 0.12))
		return col


class Cosmos(RaceChicken):
	"""Cosmocluck: a galaxy that lays eggs. It has a ring, two moons and one eye too many."""
	VARIANTS = ["Cosmos"]
	IRIS = rgb(120, 255, 240)
	EYE = (0.033, 0.033, 0.036)
	PAL = dict(base=rgb(58, 36, 112), light=rgb(98, 58, 164), deep=rgb(26, 18, 62), neck=rgb(122, 60, 178), edge=rgb(66, 116, 220),
		tail=rgb(220, 90, 190), leg=rgb(120, 220, 236), beak=rgb(255, 214, 110), comb=rgb(255, 120, 200))
	MOONS = (((0.52, 0.42, 1.5), 0.085), ((-0.56, -0.5, 1.42), 0.11))

	def extras(self):
		out = []
		tilt = rot_x(-14) @ bc.rot_y(16)

		def orbit(P):
			q = (P - np.array((0, -0.06, 1.0))) @ tilt
			r = np.sqrt((q[:, 0] / 1.0) ** 2 + (q[:, 1] / 1.18) ** 2)
			return bc.smax(np.abs(r - 0.61) - 0.085, np.abs(q[:, 2]) - 0.02, 0.01)
		out.append(Part("ring", orbit, 0.0, const_w(Spine=0.5, Hips=0.5), "ring", tau=0.005))
		for c, r in self.MOONS:
			out.append(Part("moon", (lambda c, r: lambda P: sd_sphere(P, c, r))(c, r), 0.0, const_w(Spine=1), "moon", tau=0.005))
		for sx in (-1, 1):  # antennae
			pts = [(sx * 0.05, 0.42, 1.68), (sx * 0.13, 0.4, 1.86), (sx * 0.24, 0.46, 2.0)]
			out.append(Part("stalk", path(pts, [0.026, 0.018, 0.016]), 0.012, const_w(Head=1), "edge", tau=0.01))
			out.append(Part("bulb", (lambda c: lambda P: sd_sphere(P, c, 0.058))((sx * 0.25, 0.465, 2.03)), 0.01, const_w(Head=1), "bulb", tau=0.01))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for sx, a, L in ((0, 44, 0.95), (-0.6, 58, 0.75), (0.6, 58, 0.75), (-1, 26, 0.7), (1, 26, 0.7)):  # a comet's tail
			t = np.radians(a)
			p0 = (sx * 0.08, -0.42, 1.12)
			pts = [p0, (sx * 0.2, p0[1] - np.cos(t) * L * 0.5, p0[2] + np.sin(t) * L * 0.42), (sx * 0.36, p0[1] - np.cos(t) * L * 0.85, p0[2] + np.sin(t) * L)]
			out.append(Part("comet", path(pts, [0.09, 0.07, 0.01]), 0.03, tail, "comet", tau=0.01))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		sky = np.isin(region, ["body", "neck", "wing", "drum", "head"])
		n1, n2 = noise(P, 7, 11), noise(P, 10, 12)
		col = mix(col, rgb(206, 72, 176), sky * smoothstep(0.1, 0.8, n1) * 0.75)
		col = mix(col, rgb(58, 150, 236), sky * smoothstep(0.15, 0.85, n2) * 0.7)
		d1, _ = cells(P, 0.075, 7)
		d3, _ = cells(P, 0.2, 9)
		col = mix(col, rgb(255, 255, 255), sky * smoothstep(0.012, 0.006, d1))
		col = mix(col, rgb(255, 240, 180), sky * smoothstep(0.024, 0.012, d3))
		tilt = rot_x(-14) @ bc.rot_y(16)
		q = (P - np.array((0, -0.06, 1.0))) @ tilt
		r = np.sqrt(q[:, 0] ** 2 + (q[:, 1] / 1.18) ** 2)
		band = 0.5 + 0.5 * np.cos((r - 0.52) * 105)
		col = np.where((region == "ring")[:, None], mix(rgb(255, 206, 110), rgb(236, 112, 172), band), col)
		moon = region == "moon"
		m1, _ = cells(P, 0.07, 3)
		col = np.where(moon[:, None], mix(rgb(224, 226, 240), rgb(160, 164, 196), smoothstep(0.026, 0.016, m1)), col)
		comet = np.isin(region, ["comet", "tail"])
		col = np.where(comet[:, None], mix(rgb(255, 170, 226), rgb(110, 236, 255), smoothstep(1.15, 1.75, z)), col)
		col = np.where((region == "bulb")[:, None], rgb(150, 255, 240), col)
		col = np.where((region == "edge")[:, None], rgb(150, 84, 206), col)
		third = np.array((0, 0.53, 1.66))
		col = mix(col, rgb(255, 255, 255), soft_ell(P, third, (0.05, 0.05, 0.042), 0.1))
		col = mix(col, rgb(255, 80, 190), soft_ell(P, third, (0.03, 0.05, 0.032), 0.1))
		return mix(col, rgb(24, 16, 50), soft_ell(P, third, (0.013, 0.05, 0.026), 0.1))


# ---- the second rooster of each zone ----
def dress(col, region, N, looks):
	"""Paints whole parts: region -> (colour in the shade, colour in the light)."""
	for name, (c0, c1) in looks.items():
		col = np.where((region == name)[:, None], mix(c0, c1, smoothstep(-0.4, 0.8, N[:, 2])), col)
	return col


GOLD = (rgb(214, 148, 44), rgb(255, 224, 118))


def waistcoat(self, half):
	"""Cloth over the chest, open at the front by half on either side. With no opening it is a bib, clear of the wings."""
	def sdf(P):
		d = np.abs(self.torso_sdf(P) - 0.014) - 0.016
		if not half:
			return bc.smax(d, 0.19 - P[:, 1], 0.02)
		d = bc.smax(d, np.abs(P[:, 1] - 0.18) - 0.17, 0.02)
		return bc.smax(d, np.where(P[:, 1] > 0.1, half - np.abs(P[:, 0]), -1.0), 0.015)
	return Part("coat", sdf, 0.0, const_w(Chest=0.7, Spine=0.3), "coat", tau=0.008)


def collar(region, z=1.2, half=0.05, grow=0.0):
	"""A band round the neck, high at the back."""
	def sdf(P):
		d = sd_roundcone(P, (0, 0.17, 0.98), (0, 0.29, 1.3), 0.235 + grow, 0.16 + grow)
		return bc.smax(d, np.abs(P[:, 2] - z + 0.5 * (P[:, 1] - 0.27)) - half, 0.02)
	return Part("collar", sdf, 0.0, const_w(Neck=0.6, Chest=0.4), region, tau=0.01)


def gear_sdf(c, r, half, teeth, rot=None):
	"""A cog lying across x, its middle open round a hub and four spokes."""
	c = np.array(c)

	def sdf(P):
		q = P - c
		if rot is not None:
			q = q @ rot
		a, d = np.arctan2(q[:, 2], q[:, 1]), np.hypot(q[:, 1], q[:, 2])
		tooth = smoothstep(-0.25, 0.25, np.cos(a * teeth))
		disc = (d - r * (0.82 + 0.2 * tooth)) * 0.7
		rim = bc.smax(disc, 0.55 * r - d, 0.008)
		spoke = bc.smax(np.minimum(np.abs(q[:, 1]), np.abs(q[:, 2])) - 0.1 * r, d - 0.7 * r, 0.008)
		return bc.smax(np.minimum(np.minimum(rim, spoke), d - 0.24 * r), np.abs(q[:, 0]) - half, 0.008)
	return sdf


class Pippin(RaceChicken):
	"""Pippin: the orchard's own. Apple red, a straw hat, and somebody's lunch on top of it."""
	VARIANTS = ["Pippin"]
	PAL = dict(base=rgb(206, 58, 50), light=rgb(240, 104, 78), deep=rgb(150, 36, 42), neck=rgb(246, 196, 96), edge=rgb(140, 32, 40),
		tail=rgb(84, 150, 62), leg=rgb(236, 186, 84), beak=rgb(244, 192, 88), comb=rgb(212, 58, 50))

	def extras(self):
		w = const_w(Head=1)
		out = cowboy_hat(brim=0.31) + [collar("scarf")]
		out.append(Part("apple", lambda P: smin(sd_ellipsoid(P, (0.045, 0.385, 1.985), (0.085, 0.09, 0.088)), sd_ellipsoid(P, (-0.035, 0.385, 1.985), (0.08, 0.09, 0.086)), 0.02), 0.0, w, "apple", tau=0.006))
		out.append(Part("stalk", cone((0, 0.385, 2.05), (0.02, 0.36, 2.14), 0.016, 0.014), 0.0, w, "stalk", tau=0.006))
		out.append(Part("leaf", lambda P: sd_ellipsoid(P, (0.09, 0.35, 2.13), (0.085, 0.045, 0.02), bc.rot_y(-20)), 0.008, w, "leaf", tau=0.006))
		for sx in (-1, 1):
			out.append(Part("scarf2", cone((sx * 0.02, 0.45, 1.09), (sx * 0.09, 0.5, 0.95), 0.045, 0.03), 0.02, const_w(Neck=0.5, Chest=0.5), "scarf", tau=0.01))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		weave = 0.5 + 0.5 * np.cos(np.hypot(x, (y - 0.385) * 0.85) * 150)
		straw = mix(mix(rgb(206, 160, 78), rgb(250, 214, 128), smoothstep(-0.3, 0.9, N[:, 2])), rgb(186, 136, 62), 0.4 * weave)
		col = np.where((region == "hat")[:, None], straw, col)
		return dress(col, region, N, {"hatband": (rgb(60, 116, 52), rgb(98, 164, 72)), "scarf": (rgb(66, 128, 56), rgb(124, 188, 86)), "leaf": (rgb(76, 146, 58), rgb(140, 204, 84)),
			"apple": (rgb(178, 28, 36), rgb(244, 84, 66)), "stalk": (rgb(104, 72, 46), rgb(140, 100, 64))})


class Casey(RaceChicken):
	"""Casey: drives the express. A striped cap, denim, and a whistle on a chain."""
	VARIANTS = ["Casey"]
	PAL = dict(base=rgb(236, 226, 208), light=rgb(255, 250, 240), deep=rgb(186, 170, 154), neck=rgb(252, 240, 216), edge=rgb(92, 98, 116),
		tail=rgb(44, 96, 82), leg=rgb(236, 176, 76), beak=rgb(244, 186, 82), comb=rgb(212, 58, 50))

	def extras(self):
		w = const_w(Head=1)
		puff = lambda P: bc.smax(sd_ellipsoid(P, (0, 0.38, 1.79), (0.185, 0.205, 0.125)), 1.73 - P[:, 2], 0.03)
		band = lambda P: bc.smax(sd_ellipsoid(P, (0, 0.395, 1.69), (0.152, 0.18, 0.2)), np.abs(P[:, 2] - 1.71) - 0.035, 0.01)
		peak = lambda P: bc.smax(sd_ellipsoid(P, (0, 0.5, 1.69), (0.15, 0.2, 0.05), rot_x(-10)), 0.5 - P[:, 1], 0.02)
		out = [Part("puff", puff, 0.0, w, "cap", tau=0.01), Part("capband", band, 0.012, w, "capband", tau=0.008), Part("peak", peak, 0.01, w, "peak", tau=0.008), collar("scarf")]
		for sx in (-1, 1):
			out.append(Part("scarf2", cone((sx * 0.02, 0.45, 1.09), (sx * 0.08, 0.49, 0.97), 0.042, 0.026), 0.02, const_w(Neck=0.5, Chest=0.5), "scarf", tau=0.01))
		out.append(waistcoat(self, 0))
		out.append(Part("pocket", lambda P: bc.smax(np.abs(self.torso_sdf(P) - 0.03) - 0.02, np.maximum(np.abs(P[:, 0]) - 0.095, np.abs(P[:, 2] - 0.88) - 0.065) - np.where(P[:, 1] > 0.2, 0, -9), 0.012), 0.0, const_w(Chest=1), "pocket", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		stripes = smoothstep(-0.25, 0.25, np.sin(np.arctan2(x, y - 0.38) * 10))
		col = np.where((region == "cap")[:, None], mix(rgb(68, 98, 160), rgb(244, 246, 252), stripes) * (0.86 + 0.14 * smoothstep(-0.3, 0.7, N[:, 2]))[:, None], col)
		return dress(col, region, N, {"capband": (rgb(56, 80, 134), rgb(86, 116, 176)), "peak": (rgb(42, 56, 96), rgb(72, 94, 146)), "scarf": (rgb(186, 40, 42), rgb(232, 76, 62)),
			"coat": (rgb(62, 92, 150), rgb(98, 134, 196)), "pocket": (rgb(48, 74, 126), rgb(120, 154, 212))})


class Bandit(RaceChicken):
	"""Six-Peck Pete: a mask, a black hat, and a sack that isn't his."""
	VARIANTS = ["Bandit"]
	PAL = dict(base=rgb(112, 98, 96), light=rgb(158, 140, 130), deep=rgb(70, 60, 66), neck=rgb(204, 104, 62), edge=rgb(60, 50, 56),
		tail=rgb(158, 66, 46), leg=rgb(220, 160, 76), beak=rgb(240, 178, 80), comb=rgb(206, 52, 46))

	def extras(self):
		out = cowboy_hat(brim=0.3) + bandana()
		b = const_w(Spine=0.5, Hips=0.5)
		out.append(Part("sack", lambda P: smin(sd_ellipsoid(P, (0.02, -0.2, 1.38), (0.2, 0.2, 0.18)), sd_ellipsoid(P, (-0.05, -0.27, 1.34), (0.17, 0.16, 0.14)), 0.06), 0.0, b, "sack", tau=0.008))
		out.append(Part("neck of it", path([(0.02, -0.2, 1.5), (0.03, -0.2, 1.59), (0.04, -0.2, 1.69)], [0.08, 0.045, 0.075]), 0.02, b, "sack", tau=0.008))
		out.append(Part("string", lambda P: bc.smax(sd_sphere(P, (0.03, -0.2, 1.59), 0.062), np.abs(P[:, 2] - 1.59) - 0.022, 0.008), 0.0, b, "string", tau=0.006))
		for sx in (-1, 1):  # the tails of his mask
			out.append(Part("tie", path([(sx * 0.03, 0.27, 1.6), (sx * 0.08, 0.16, 1.58), (sx * 0.13, 0.08, 1.5)], [0.028, 0.03, 0.018]), 0.008, const_w(Head=1), "mask", tau=0.008))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		head = np.isin(region, ["head", "neck"]) * (np.abs(z - 1.605) < 0.052) * (z > 1.5)
		col = mix(col, rgb(34, 30, 38), head.astype(float))
		return dress(col, region, N, {"mask": (rgb(30, 26, 34), rgb(56, 50, 62)), "hat": (rgb(40, 36, 46), rgb(84, 78, 92)), "hatband": (rgb(184, 42, 40), rgb(226, 74, 58)),
			"cloth": (rgb(178, 38, 40), rgb(230, 74, 60)), "sack": (rgb(186, 148, 96), rgb(234, 204, 150)), "string": (rgb(120, 78, 48), rgb(160, 112, 70))})


class Idol(RaceChicken):
	"""Rumblebeak: carved a thousand years ago to guard a door, and bored of it."""
	VARIANTS = ["Idol"]
	IRIS = rgb(90, 255, 214)
	DROP = ("comb", "tail")
	PAL = dict(base=rgb(150, 146, 132), light=rgb(196, 192, 174), deep=rgb(98, 98, 92), neck=rgb(172, 168, 150), edge=rgb(104, 106, 98),
		tail=rgb(150, 146, 132), leg=rgb(120, 118, 108), beak=rgb(244, 190, 72), comb=rgb(236, 176, 60))

	def extras(self):
		w = const_w(Head=1)
		out = [collar("gold", 1.2, 0.055), collar("jade", 1.105, 0.032, 0.012)]
		out.append(Part("crownband", lambda P: bc.smax(sd_ellipsoid(P, (0, 0.41, 1.64), (0.142, 0.17, 0.17)), np.abs(P[:, 2] - 1.69 - 0.25 * (P[:, 1] - 0.41)) - 0.03, 0.01), 0.008, w, "gold", tau=0.008))
		for i, a in enumerate((-64, -32, 0, 32, 64)):  # a fan of tall feathers, gold and jade by turns
			t = np.radians(a)
			L = 0.44 - 0.08 * abs(a) / 64
			c = (np.sin(t) * L * 0.62, 0.36, 1.7 + np.cos(t) * L * 0.62)
			out.append(Part(f"plume{i}", (lambda c, L, a: lambda P: sd_ellipsoid(P, c, (0.062, 0.03, L * 0.52), bc.rot_y(a)))(c, L, a), 0.01, w, "jade" if i % 2 else "gold", tau=0.008))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for i, (sx, a, L) in enumerate(((0, 58, 0.66), (-1, 46, 0.58), (1, 46, 0.58))):  # three standing stones
			t = np.radians(a)
			c = np.array((sx * 0.17, -0.42 - np.cos(t) * L * 0.55, 1.1 + np.sin(t) * L * 0.55))
			R = bc.rot_y(sx * 16) @ rot_x(-a)
			out.append(Part(f"slab{i}", (lambda c, R, L: lambda P: np.max(np.abs((P - c) @ R) - np.array((0.075, L * 0.5, 0.045)), axis=1) - 0.018)(c, R, L), 0.02, tail, "slab", tau=0.01))
			out.append(Part(f"tip{i}", (lambda c, R, L: lambda P: np.max(np.abs((P - c) @ R - np.array((0, -L * 0.36, 0))) - np.array((0.088, 0.045, 0.058)), axis=1) - 0.012)(c, R, L), 0.0, tail, "gold", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		stone = np.isin(region, ["body", "neck", "drum", "head", "wing", "slab"])
		col = np.where((region == "slab")[:, None], mix(self.PAL["deep"], self.PAL["light"], smoothstep(-0.5, 0.8, N[:, 2])), col)
		col = mix(col, self.PAL["deep"], stone * 0.35 * smoothstep(0.1, 0.8, noise(P, 15, 3)))
		moss = stone * smoothstep(0.1, 0.55, N[:, 2]) * smoothstep(0.2, 0.55, noise(P, 9, 21))
		col = mix(col, rgb(106, 150, 74), 0.85 * moss)
		a = np.arctan2(x, y + 0.05)
		key = np.abs(z - 0.87 - 0.035 * np.tanh(6 * np.sin(a * 9)))  # one carved line, up and down like a wall
		body = region == "body"
		col = mix(col, rgb(70, 74, 72), body * smoothstep(0.026, 0.019, key))
		col = mix(col, rgb(96, 250, 212), body * smoothstep(0.014, 0.008, key))
		return dress(col, region, N, {"gold": GOLD, "jade": (rgb(20, 128, 112), rgb(84, 220, 180))})


class Boo(RaceChicken):
	"""Boocluck: nobody has the heart to tell him he is wearing a sheet."""
	VARIANTS = ["Boo"]
	IRIS = rgb(255, 170, 60)
	EYE = (0.038, 0.038, 0.044)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(228, 234, 252), light=rgb(255, 255, 255), deep=rgb(168, 176, 222), neck=rgb(246, 248, 255), edge=rgb(182, 190, 234),
		tail=rgb(228, 234, 252), leg=rgb(150, 142, 200), beak=rgb(246, 170, 70), comb=rgb(150, 142, 200))

	def extras(self):
		out = []

		def skirt(P):
			x, y, z = P[:, 0], P[:, 1] + 0.05, P[:, 2]
			a = np.arctan2(x, y)
			t = np.clip((0.95 - z) / 0.45, 0, 1.2)
			r = np.sqrt((x / 1.0) ** 2 + (y / 1.38) ** 2)
			ring = np.abs(r - 0.3 - 0.075 * t - 0.03 * t * np.cos(a * 7)) - 0.018
			hem = 0.5 + 0.05 * np.cos(a * 7)
			return bc.smax(bc.smax(ring * 0.85, hem - z, 0.012), z - 0.95, 0.02)
		out.append(Part("skirt", skirt, 0.05, const_w(Spine=0.5, Hips=0.5), "sheet", tau=0.02))
		tail = [(0, -0.42, 1.08), (0, -0.66, 1.12), (0, -0.86, 1.26), (0, -0.93, 1.48), (0, -0.82, 1.62), (0, -0.7, 1.56)]
		out.append(Part("wisp", path(tail, [0.19, 0.14, 0.1, 0.07, 0.045, 0.016]), 0.08, chain_w(tail, ["Hips", "Tail1", "Tail1", "Tail2", "Tail2"], blend=0.4), "sheet"))
		w = const_w(Head=1)
		out.append(Part("brim", lambda P: bc.smax(np.abs(P[:, 2] - 1.7 + 0.25 * (P[:, 1] - 0.38) + 0.5 * P[:, 0] ** 2) - 0.016, np.hypot(P[:, 0], P[:, 1] - 0.38) - 0.255, 0.01), 0.0, w, "witch", tau=0.008))
		pts = [(0, 0.38, 1.71), (0.01, 0.35, 1.9), (0.04, 0.28, 2.06), (0.12, 0.18, 2.14)]
		out.append(Part("point", path(pts, [0.14, 0.09, 0.05, 0.014]), 0.02, w, "witch", tau=0.01))
		out.append(Part("wband", lambda P: bc.smax(sd_roundcone(P, pts[0], pts[1], 0.152, 0.1), np.abs(P[:, 2] - 1.765 + 0.2 * (P[:, 1] - 0.38)) - 0.03, 0.008), 0.0, w, "wband", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		sheet = np.isin(region, ["sheet", "body", "wing", "drum"])
		col = mix(col, rgb(158, 164, 226), sheet * 0.6 * smoothstep(0.95, 0.5, z))
		for sx in (-1, 1):
			col = mix(col, rgb(255, 176, 190), 0.8 * soft_ell(P, (sx * 0.1, 0.5, 1.53), (0.035, 0.03, 0.025), 0.4))
		return dress(col, region, N, {"witch": (rgb(66, 44, 110), rgb(122, 88, 178)), "wband": (rgb(236, 120, 36), rgb(255, 172, 70))})


class Captain(RaceChicken):
	"""Captain Cluckbeard: the terror of the duck pond."""
	VARIANTS = ["Captain"]
	PAL = dict(base=rgb(34, 132, 140), light=rgb(88, 194, 188), deep=rgb(22, 84, 104), neck=rgb(74, 184, 176), edge=rgb(20, 86, 112),
		tail=rgb(214, 66, 54), leg=rgb(238, 184, 82), beak=rgb(248, 190, 84), comb=rgb(212, 58, 50))

	def extras(self):
		w = const_w(Head=1)
		c = np.array((0, 0.385, 1.715))

		def lobes(q):
			a = np.arctan2(q[:, 0], q[:, 1])
			return 0.5 + 0.5 * np.cos(3 * a + np.pi)  # pinned up on three sides, a corner to the front

		def brim(P, pad=0.0, cut=None):
			q = P - c
			r = np.hypot(q[:, 0], q[:, 1])
			h = q[:, 2] - 0.02 - 2.6 * r ** 2 * lobes(q) * 1.15 + 0.1 * r
			edge = 0.33 - 0.065 * lobes(q)
			d = bc.smax(np.abs(h) * 0.62 - 0.018 - pad, r - edge - pad, 0.012)
			return d if cut is None else bc.smax(d, edge - cut - r, 0.008)
		out = [Part("brim", brim, 0.0, w, "tricorn", tau=0.008), Part("trim", lambda P: brim(P, 0.008, 0.026), 0.0, w, "gold", tau=0.006),
			Part("crown", lambda P: bc.smax(sd_ellipsoid(P, tuple(c + (0, 0, 0.05)), (0.15, 0.165, 0.17)), c[2] - P[:, 2], 0.01), 0.015, w, "tricorn", tau=0.008)]
		for i, (sx, L) in enumerate(((0, 0.36), (-0.075, 0.27), (0.075, 0.27))):  # the beard
			out.append(Part(f"beard{i}", path([(sx, 0.51, 1.47), (sx * 1.5, 0.555, 1.47 - 0.5 * L), (sx * 1.15, 0.53, 1.47 - L)], [0.062, 0.062, 0.016]), 0.02, w, "beard", tau=0.01))
		out.append(waistcoat(self, 0.1))
		out.append(Part("buckle", lambda P: bc.smax(np.abs(self.torso_sdf(P) - 0.02) - 0.022, np.abs(P[:, 2] - 0.76) - 0.045, 0.01), 0.0, const_w(Spine=0.6, Chest=0.4), "belt", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		hide = dress(col, region, N, {"tricorn": (rgb(38, 36, 48), rgb(84, 82, 102)), "gold": GOLD, "beard": (rgb(44, 32, 34), rgb(92, 70, 64)), "belt": (rgb(74, 46, 34), rgb(120, 78, 54)),
			"coat": (rgb(158, 34, 40), rgb(214, 62, 56))})
		coat = region == "coat"
		hide = mix(hide, GOLD[1], coat * smoothstep(0.024, 0.012, np.abs(np.abs(x) - 0.13)) * (y > 0.1))
		hide = mix(hide, GOLD[1], (region == "belt") * (y > 0.2) * smoothstep(0.075, 0.066, np.abs(x)) * smoothstep(0.03, 0.036, np.maximum(np.abs(x) * 0.75, np.abs(z - 0.76))))
		strap = np.isin(region, ["head", "neck"]) * (z > 1.5) * smoothstep(0.016, 0.01, np.abs(z - 1.6 - 0.25 * (x - 0.09)))
		hide = mix(hide, rgb(30, 26, 32), strap)
		peg = (region == "leg") * (x > 0) * (z > 0.07)  # one of them is oak
		return mix(hide, mix(rgb(118, 78, 48), rgb(166, 116, 72), 0.5 + 0.5 * np.sin(np.arctan2(x - 0.13, y + 0.05) * 5)), peg.astype(float))

	def paint(self, parts, P, N, variant, fp):
		col = super().paint(parts, P, N, variant, fp)
		patch = soft_ell(P, (0.105, 0.475, 1.605), (0.062, 0.062, 0.062), 0.12) * (P[:, 0] > 0)
		return mix(col, rgb(26, 22, 28), patch)


class Cog(RaceChicken):
	"""Cogsworth: wound every morning at six. Always on time, never early."""
	VARIANTS = ["Cog"]
	SYMMETRIC = False
	TARGET_TRIS = 4600
	TRIS = (2000, 6200)
	IRIS = rgb(110, 255, 224)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(208, 150, 66), light=rgb(255, 216, 128), deep=rgb(140, 90, 44), neck=rgb(228, 176, 88), edge=rgb(150, 84, 52),
		tail=rgb(196, 112, 70), leg=rgb(132, 104, 88), beak=rgb(196, 112, 70), comb=rgb(196, 112, 70))

	def extras(self):
		w = const_w(Head=1)
		can = lambda P, r, z0, z1: bc.smax(np.hypot(P[:, 0], (P[:, 1] - 0.37) * 0.95) - r, np.abs(P[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2, 0.012)
		out = [Part("hbrim", lambda P: can(P, 0.215, 1.69, 1.725), 0.0, w, "silk", tau=0.008), Part("htop", lambda P: can(P, 0.14 + 0.07 * (P[:, 2] - 1.72), 1.71, 1.99), 0.01, w, "silk", tau=0.008),
			Part("hband", lambda P: can(P, 0.158, 1.735, 1.79), 0.0, w, "copper", tau=0.006)]
		out.append(collar("copper", 1.2, 0.03, 0.01))
		b = const_w(Spine=0.6, Hips=0.4)
		ky, kz = -0.16, 1.5  # the key in his back
		out.append(Part("stem", cone((0, ky + 0.02, 1.2), (0, ky, kz), 0.034, 0.034), 0.0, b, "steel", tau=0.006))
		for sx in (-1, 1):
			out.append(Part("loop", (lambda sx: lambda P: np.sqrt((np.hypot(P[:, 0] - sx * 0.125, P[:, 2] - kz - 0.06) - 0.095) ** 2 + (P[:, 1] - ky) ** 2) - 0.034)(sx), 0.015, b, "steel", tau=0.006))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		out.append(Part("rump", cone((0, -0.4, 1.1), (0, -0.62, 1.32), 0.13, 0.05), 0.06, tail, "body"))
		out.append(Part("gear", gear_sdf((0, -0.7, 1.4), 0.31, 0.034, 9), 0.0, tail, "gold", tau=0.006))
		for sx in (-1, 1):
			out.append(Part("gear2", gear_sdf((sx * 0.12, -0.58, 1.22), 0.2, 0.03, 8), 0.0, tail, "copper", tau=0.006))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		plate = np.isin(region, ["body", "drum"])
		a = np.arctan2(x, z - 0.95)
		seam = np.minimum(np.abs(y - 0.17), np.abs(y + 0.22))
		seam = np.minimum(seam, np.where(y < 0.17, np.abs(np.abs(x) - 0.02) + 0.01, 9))
		col = mix(col, rgb(96, 60, 38), 0.85 * plate * smoothstep(0.013, 0.006, seam))
		col = mix(col, rgb(255, 246, 206), np.isin(region, ["body", "neck", "head", "drum"]) * 0.5 * smoothstep(0.3, 0.8, noise(P, 8, 4)) * smoothstep(0.0, 0.8, N[:, 2]))
		q = np.hypot(x, (z - 0.92))  # a dial on his chest, always at the finish time
		face = (region == "body") * (y > 0.3)
		col = mix(col, rgb(196, 112, 70), face * smoothstep(0.135, 0.128, q))
		col = mix(col, rgb(255, 248, 226), face * smoothstep(0.11, 0.104, q))
		hand = np.minimum(np.where(z > 0.92, np.abs(x) + np.maximum(z - 1.005, 0) * 4, 9), np.where(x > 0, np.abs(z - 0.92 - 0.4 * x) + np.maximum(x - 0.06, 0) * 4, 9))
		col = mix(col, rgb(52, 40, 44), face * smoothstep(0.014, 0.008, hand) * (q < 0.1))
		return dress(col, region, N, {"silk": (rgb(52, 42, 58), rgb(104, 88, 112)), "copper": (rgb(168, 82, 50), rgb(236, 150, 100)), "gold": GOLD, "steel": (rgb(118, 126, 142), rgb(214, 222, 234))})


class Zephyr(RaceChicken):
	"""Thunderplume: a weather warning with legs."""
	VARIANTS = ["Zephyr"]
	IRIS = rgb(255, 232, 90)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(98, 112, 164), light=rgb(156, 170, 214), deep=rgb(58, 66, 114), neck=rgb(236, 242, 255), edge=rgb(232, 240, 255),
		tail=rgb(255, 214, 70), leg=rgb(250, 204, 80), beak=rgb(255, 206, 82), comb=rgb(255, 222, 80))

	def extras(self):
		out = []

		def bolt(pts, radii, bones):
			out.append(Part("bolt", path(pts, radii), 0.012, bones, "bolt", tau=0.008))
		w = const_w(Head=1)
		bolt([(0, 0.44, 1.66), (0, 0.36, 1.84), (0, 0.46, 1.86), (0, 0.34, 2.12)], [0.055, 0.042, 0.042, 0.01], w)
		for sx in (-1, 1):
			bolt([(sx * 0.05, 0.36, 1.67), (sx * 0.12, 0.27, 1.79), (sx * 0.13, 0.34, 1.82), (sx * 0.2, 0.22, 1.98)], [0.036, 0.03, 0.03, 0.008], w)
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for sx, a, L in ((0, 52, 0.95), (-1, 38, 0.82), (1, 38, 0.82)):
			t = np.radians(a)
			d, n = np.array((sx * 0.34, -np.cos(t), np.sin(t))), np.array((0, np.sin(t), np.cos(t)))
			p = np.array((sx * 0.1, -0.42, 1.08))
			bolt([tuple(p), tuple(p + d * L * 0.42 + n * 0.1), tuple(p + d * L * 0.4 - n * 0.06), tuple(p + d * L * 0.74 + n * 0.07), tuple(p + d * L * 0.72 - n * 0.07), tuple(p + d * L)],
				[0.085, 0.066, 0.066, 0.05, 0.05, 0.01], tail)

		def ruff(P):  # a cloud for a collar, five soft puffs
			d = np.full(len(P), 9.0)
			for i in range(5):
				a = np.radians(72 * i)
				d = smin(d, sd_sphere(P, (np.sin(a) * 0.15, 0.25 + np.cos(a) * 0.14, 1.17 - np.cos(a) * 0.07), 0.135), 0.05)
			return d
		out.append(Part("ruff", ruff, 0.02, const_w(Neck=0.5, Chest=0.5), "cloud", tau=0.015))
		for s, sx in SIDES.items():
			out.append(Part("cuff" + s, (lambda sx: lambda P: smin(sd_sphere(P, (sx * 0.12, 0.04, 0.55), 0.105), sd_sphere(P, (sx * 0.14, -0.1, 0.57), 0.1), 0.05))(sx), 0.03, const_w(**{f"Leg{s}_Lower": 0.8, "Hips": 0.2}), "cloud", tau=0.015))
		out.append(Part("rump", lambda P: smin(sd_sphere(P, (0, -0.42, 1.12), 0.17), smin(sd_sphere(P, (0.13, -0.33, 1.2), 0.12), sd_sphere(P, (-0.13, -0.33, 1.2), 0.12), 0.05), 0.05), 0.03, const_w(Hips=0.6, Tail1=0.4), "cloud", tau=0.015))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		body = np.isin(region, ["body", "drum"])
		col = mix(col, rgb(66, 74, 128), body * 0.7 * smoothstep(0.0, 0.8, noise(P, 7, 15)))
		col = mix(col, rgb(172, 186, 230), body * 0.6 * smoothstep(0.3, 0.9, noise(P, 9, 16)))
		pts = [(0.3, 1.0), (0.18, 0.86), (0.12, 0.93), (-0.02, 0.72)]  # and a flash across each side
		d = np.full(len(P), 9.0)
		for a, b in zip(pts, pts[1:]):
			a, b = np.array(a), np.array(b)
			q = np.stack([y, z], 1) - a
			t = np.clip(q @ (b - a) / ((b - a) @ (b - a)), 0, 1)
			d = np.minimum(d, np.linalg.norm(q - t[:, None] * (b - a), axis=1))
		col = mix(col, rgb(255, 232, 110), (region == "body") * smoothstep(0.02, 0.012, d))
		return dress(col, region, N, {"bolt": (rgb(255, 188, 40), rgb(255, 244, 150)), "cloud": (rgb(186, 198, 234), rgb(255, 255, 255))})


class Prism(RaceChicken):
	"""King Gemcluck: cut, polished, crowned, and quite aware of it."""
	VARIANTS = ["Prism"]
	SYMMETRIC = False
	IRIS = rgb(255, 110, 214)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(170, 216, 246), light=rgb(236, 250, 255), deep=rgb(132, 150, 226), neck=rgb(226, 200, 250), edge=rgb(232, 150, 220),
		tail=rgb(222, 170, 246), leg=rgb(244, 196, 88), beak=rgb(250, 206, 98), comb=rgb(238, 130, 206))
	RAINBOW = (rgb(244, 120, 176), rgb(255, 206, 104), rgb(120, 226, 176), rgb(104, 184, 250), rgb(180, 132, 246))

	def extras(self):
		w = const_w(Head=1)
		c = np.array((0, 0.385, 1.7))

		def crown(P):
			q = P - c
			r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 0], q[:, 1])
			tri = np.abs(((a * 5 / (2 * np.pi)) % 1) * 2 - 1)
			top = 0.09 + 0.15 * tri
			return bc.smax(np.abs(r - 0.142 - 0.16 * q[:, 2]) - 0.022, np.maximum(-q[:, 2] - 0.01, (q[:, 2] - top) * 0.55), 0.01)
		out = [Part("crown", crown, 0.0, w, "gold", tau=0.008), Part("velvet", lambda P: bc.smax(sd_ellipsoid(P, tuple(c + (0, 0, 0.03)), (0.135, 0.135, 0.12)), c[2] - P[:, 2], 0.01), 0.0, w, "velvet", tau=0.008)]
		out.append(collar("gold", 1.2, 0.04))

		def gem(P):  # the famous one, on his chest
			q = np.abs(P - np.array((0, 0.5, 1.0)))
			return (q @ np.array((0.72, 0.5, 0.62))) - 0.072
		out.append(Part("gem", gem, 0.0, const_w(Chest=1), "gem", tau=0.005))
		tail = const_w(Tail1=0.5, Tail2=0.5)
		for i, (sx, a, L) in enumerate(((-1.0, 30, 0.72), (-0.5, 48, 0.84), (0, 62, 0.94), (0.5, 48, 0.84), (1.0, 30, 0.72))):  # one crystal to a colour
			t = np.radians(a)
			p0, d = np.array((sx * 0.1, -0.42, 1.12)), np.array((sx * 0.34, -np.cos(t), np.sin(t)))
			mid = p0 + d * L * 0.68
			out.append(Part(f"ray{i}", (lambda p0, mid, tip: lambda P: np.minimum(sd_roundcone(P, tuple(p0), tuple(mid), 0.05, 0.086), sd_roundcone(P, tuple(mid), tuple(tip), 0.086, 0.012)))(p0, mid, p0 + d * L), 0.015, tail, f"ray{i}", tau=0.008))
		for s, sx in SIDES.items():
			for y, L in ((-0.28, 0.32), (-0.12, 0.24)):
				out.append(Part("shard", cone((sx * 0.33, y, 0.98), (sx * 0.46, y - L, 1.02), 0.045, 0.012), 0.012, const_w(**{f"Wing{s}_Lower": 1}), "ray3" if y < -0.2 else "ray4", tau=0.008))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		cut = np.isin(region, ["body", "neck", "drum", "head"])
		rng = np.random.default_rng(5)  # big flat facets: whichever of these directions the surface faces most
		dirs = rng.normal(size=(46, 3))
		dirs /= np.linalg.norm(dirs, axis=1)[:, None]
		dots = N @ dirs.T
		k = np.argmax(dots, 1)
		two = np.sort(dots, 1)[:, -2:]
		shades = np.array([mix(mix(self.PAL["base"][None], self.RAINBOW[i % 5][None], np.array([rng.uniform(0.05, 0.42)])), rgb(255, 255, 255)[None], np.array([rng.uniform(0, 0.5)]))[0] for i in range(46)])
		col = np.where(cut[:, None], shades[k] * (0.9 + 0.1 * smoothstep(-0.6, 0.5, N[:, 2]))[:, None], col)
		col = mix(col, rgb(255, 255, 255), cut * 0.8 * smoothstep(0.014, 0.004, two[:, 1] - two[:, 0]))
		for i, c in enumerate(self.RAINBOW):
			face = 0.5 + 0.5 * np.sign(np.sin(np.arctan2(N[:, 0], N[:, 1] + N[:, 2]) * 3))
			col = np.where((region == f"ray{i}")[:, None], mix(c, rgb(255, 255, 255), 0.12 + 0.36 * face), col)
		face = 0.5 + 0.5 * np.sign(N[:, 0] * N[:, 2])
		col = np.where((region == "gem")[:, None], mix(rgb(244, 96, 190), rgb(255, 206, 240), face), col)
		return dress(col, region, N, {"gold": GOLD, "velvet": (rgb(120, 50, 170), rgb(176, 104, 226))})


CREATURES = {c.__name__: c for c in (Dusty, Sheriff, Nugget, Moss, Frost, Magma, Hydra, Cosmos,
	Pippin, Casey, Bandit, Idol, Boo, Captain, Cog, Zephyr, Prism)}


def main():
	for name in [a for a in sys.argv[1:] if not a.startswith("--")] or list(CREATURES):
		bird = CREATURES[name]()
		bird.setup()
		_, ob, arm, mat, anim, tex = bc.build_all(bird)
		path_out = os.path.join(bc.OUT_ANIMALS, f"RaceChicken_{name}.glb")
		bc.remove_actions()
		arm.animation_data_clear()
		if not DRAFT:
			bc.export(path_out, arm, ob)
			name_animal_roots.rename(path_out)	# or Studio imports it as "Scene"
		# Rest pose from the front, a flat-out run from the side, and the back.
		w, h = (520, 430)
		bc.setup_render((w, h), 8 if DRAFT else 20)
		bpy.context.scene.render.threads = 2
		bc.hide_sources(ob, arm)
		a2, _ = bc.variant_copy(ob, arm, tex[name])
		tiles = []
		for clip, f, loc, at in (("Idle", 0, (2.9, 3.7, 1.9), (0, -0.05, 1.05)), ("Flee", 3, (4.6, 0.6, 1.4), (0, -0.05, 1.1)), ("Idle", 0, (-2.9, -3.7, 2.3), (0, -0.1, 1.05))):
			bc.apply_basis(a2, anim.pose(clip, f))
			bc.camera(loc, at, lens=44)
			tiles.append(f"/tmp/race_{name}_{len(tiles)}.png")
			bc.render(tiles[-1])
		os.makedirs(bc.OUT_PREV, exist_ok=True)
		bc.grid_tiles(tiles, w, h, 3, os.path.join(bc.OUT_PREV, f"race_chicken_{name.lower()}.png"))
		me = ob.data
		me.calc_loop_triangles()
		print(name, len(me.loop_triangles), "triangles")
		if not DRAFT:
			bird.CLIPS = {}
			check(bird, path_out)


def check(bird, path_out):
	"""Imports the file again: one mesh, one skeleton with the chicken's bones, feet on the ground."""
	bc.clear_scene()
	bpy.ops.import_scene.gltf(filepath=path_out)
	arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
	meshes = [o for o in bpy.context.scene.collection.objects if o.type == "MESH"]
	assert len(arms) == 1 and len(meshes) == 1, (len(arms), len(meshes))
	missing = set(bird.B) - {b.name for b in arms[0].data.bones}
	assert not missing, missing
	co = bc.eval_verts(meshes[0])
	size = co.max(0) - co.min(0)
	tris = sum(len(p.vertices) - 2 for p in meshes[0].data.polygons)
	assert abs(co[:, 2].min()) < 0.02 and bird.TRIS[0] <= tris <= bird.TRIS[1], (co[:, 2].min(), tris)
	print("check passed: %s, %d triangles, %.2f x %.2f x %.2f, %d KB" % (os.path.basename(path_out), tris, *size, os.path.getsize(path_out) // 1024))


if __name__ == "__main__":
	main()
