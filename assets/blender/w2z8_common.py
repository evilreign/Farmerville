"""What the four big meat-eaters of World 2's Lava Fields share (concavenator, carnotaurus, spinosaurus, trex), on top of
dino_common.py. Not run on its own.

  * body_mesh(): repairs the triangles that thinning out folds over (from gallimimus.py);
  * hand(): a palm and fingers with claws, for ARM;
  * heavy_foot(): three toes with claws, and the small inner toe that stays off the ground.
"""

from __future__ import annotations

import os
import sys
from collections import defaultdict

import bpy  # first: it brings mathutils
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone6_common as Z  # noqa: E402
from dino_common import SIDES, Dino, _len, cone, ell, noise3, smoothstep, unit  # noqa: E402


class MeatEater(Dino):
	if os.environ.get("FAST"):  # to judge a shape: a coarse skin, built much faster. Never for an export
		TEX_RES = 768
	FOLD_TAIL = 0.72  # share of the way from the hips to the tail's tip in which folded triangles are repaired

	def body_mesh(self):
		"""The base's, then folded triangles are smoothed back onto the surface; where that is not enough, the shortest edge
		is closed up."""
		ob = super().body_mesh()
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if not (len(f) == 3 and self.kind[f[0]] == Z.BODY)]
		far = self.SPINE[0][0] * self.FOLD_TAIL
		step = 1e-3 * np.eye(3)

		def slope(P):
			return np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].max(1) > 0.01) & (V[F][:, :, 1].min(1) > far)
		bad = np.zeros(len(F), bool)
		for _ in range(5):
			beside = defaultdict(set)
			for f in F.tolist():
				for i in f:
					beside[i].update(f)
			for _ in range(5):
				bad = folded()
				move = [i for i in np.unique(F[bad]) if V[i, 2] > 0.004]
				if not move:
					break
				P = np.array([V[[j for j in beside[i] if j != i]].mean(0) for i in move])
				g = slope(P)
				V[move] = P - (self.sdf(P) / np.maximum((g * g).sum(1), 0.2))[:, None] * g
			bad = folded()
			if not bad.any():
				break
			touched = set()
			for f in F[bad].tolist():
				for i, j in sorted(zip(f, f[1:] + f[:1]), key=lambda e: _len(V[e[0]] - V[e[1]])):
					if not touched & (beside[i] | beside[j]) and len((beside[i] & beside[j]) - {i, j}) == 2:
						touched |= beside[i] | beside[j]
						F[F == j] = i
						break
			F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V[:, 2] = np.maximum(V[:, 2], 0)
		faces = [tuple(f) for f in F.tolist()] + rest
		keep = np.unique([i for f in faces for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in faces])
		ob.data = me
		return ob

	def hand(self, palm, fingers, ahead=(0, 0.75, 0.65)):
		"""Both hands at the end of ARM, palms facing each other. palm: radii (thickness, across, along). ahead: the way across
		the palm towards the thumb. fingers, thumb first: (place across the palm, splay towards the thumb, length, radius,
		(claw length, claw radius) or None), in studs."""
		at, tip = np.array(self.ARM["foot"], float), np.array(self.ARM["tip"], float)
		d = unit(tip - at)
		up = np.asarray(ahead, float)
		up = unit(up - (up @ d) * d)
		for s, sx in SIDES.items():
			m, w = np.array([sx, 1, 1]), self.arm_w(s)
			R = np.stack([np.cross(up, d), up, d], 1) * m[:, None]
			self.add("palm" + s, ell((at + 0.6 * palm[2] * d) * m, palm, R), 0.5 * palm[0], w, "arm")
			for i, (off, splay, long, r, claw) in enumerate(fingers):
				q = unit(d + splay * up)
				a = at + 0.95 * palm[2] * d + off * up
				b = a + q * long
				self.add(f"finger{s}{i}", cone(a * m, b * m, r, 0.8 * r), 0.3 * r, w, "arm", 0.02)
				if claw:
					self.claw(f"handclaw{s}{i}", b * m, q * m, claw[0], claw[1], f"LegF{s}_Hoof", droop=0.5)

	def heavy_foot(self, spread, r, claw, pad, inner=None, k=0.08):
		"""toes() of the hind feet, and inner = (height, length, radius, (claw length, radius)): the small first toe on the
		inside of the foot, clear of the ground."""
		self.toes("B", spread, r, k=k, claw=claw, pad=pad)
		if not inner:
			return
		high, long, rad, nail = inner
		H = self.HIND
		an, ba = np.array(H["ankle"]), np.array(H["ball"])
		y, z = ba + (an - ba) * (high - ba[1]) / (an[1] - ba[1])
		for s, sx in SIDES.items():
			w = self.leg_w("B" + s)
			a = np.array([sx * (H["x"] - 0.9 * r[0]), y, z])
			d = unit((-sx * 0.35, 0.65, -0.6))
			b = a + d * long
			self.add("dew" + s, cone(a, b, rad, 0.8 * rad), 0.5 * k, w, "foot", 0.02)
			self.claw("dewclaw" + s, b, d, nail[0], nail[1], f"LegB{s}_Hock", droop=0.35)

	def flesh_paint(self, colour="hide"):
		"""paint() of a piece that is skin, not horn."""
		def paint(P, N, C):
			return C[colour] * (0.85 + 0.22 * smoothstep(-0.4, 0.9, N[:, 2]) + 0.1 * (noise3(P * 9) - 0.5))[:, None]
		return paint
