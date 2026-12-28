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


def close_mouth(animal, V, F, skin):
	"""After cut_mouth: the lining of the two cheeks ends at the same points in the middle, and dark sheets stand in the middle of the
	throat (THROAT: how far forward, in shares of the mouth) and inside its corners. Without these one could look right through the head beside the corners of an open mouth."""
	n = (len(V) - skin) // 10  # five rows in each jaw
	for row in (4, 9):
		i, j = skin + row * n, skin + row * n + n - 1
		V[i] = V[j] = (V[i] + V[j]) / 2
		animal.fixed[j] = animal.fixed[i]
	corner = animal.LIP[0][0]
	long = animal.HEAD_LONG - corner
	rim = animal.rim
	ra, _ = animal.head_ab(rim)

	def sheet(xs, places, high, low, sx):
		"""Upright, facing the side sx: its top moves with the head, its bottom with the jaw, and at the corner they meet halfway."""
		rows = []
		for x, t in zip(xs, places):
			a = corner + t * long
			b = float(animal.lip(np.array([a]))[0])
			own = 0.5 + 0.5 * float(smoothstep(-0.04, 0.12, t))
			for bone, other, up in (("Head", "Jaw", high), ("Jaw", "Head", -low)):
				rows.append(len(V))
				V.append(animal.hp(x, a, b + up))
				animal.fixed[rows[-1]] = {bone: own, other: 1 - own} if own < 1 else {bone: 1.0}
		for k in range(0, len(rows) - 2, 2):
			q = (rows[k], rows[k + 2], rows[k + 3], rows[k + 1])
			P = [V[i] for i in q]
			F.append(q if np.cross(P[2] - P[0], P[3] - P[1])[0] * sx > 0 else q[::-1])
	for sx in (-1, 1):
		if animal.THROAT:
			sheet([sx * 0.004 * long] * 5, np.linspace(-0.04, animal.THROAT, 5), *animal.MOUTH_DEPTH, sx)
		for cheek in (-1, 1):  # and one just inside each corner
			places = np.array([-0.03, 0.02, 0.07, 0.11])
			side = rim[rim[:, 0] * cheek > 0]
			sa = ra[rim[:, 0] * cheek > 0]
			o = np.argsort(sa)
			xs = 0.9 * np.interp(corner + places * long, sa[o], side[o, 0])
			sheet(xs + sx * 0.002 * long, places, 0.35 * animal.MOUTH_DEPTH[0], 0.35 * animal.MOUTH_DEPTH[1], sx)
	return V, F, skin


def soften_cheeks(animal, ob):
	"""After skin(): behind the corner of the mouth the skin goes over from the head to the jaw little by little, or it tears open there."""
	V = np.array([v.co[:] for v in ob.data.vertices])
	a, _ = animal.head_ab(V)
	corner = animal.LIP[0][0]
	long = animal.HEAD_LONG - corner
	near = (animal.kind == Z.BODY) & (_len(V - (animal.hp(0, corner, float(animal.lip(np.array([corner]))[0])))[None] * (0, 1, 1) - V * (1, 0, 0)) < 0.75 * long)
	free = near & (a < corner + 0.02 * long)
	beside = defaultdict(set)
	for e in ob.data.edges:
		i, j = e.vertices
		beside[i].add(j)
		beside[j].add(i)
	head, jaw = ob.vertex_groups["Head"].index, ob.vertex_groups["Jaw"].index
	H, J = np.zeros(len(V)), np.zeros(len(V))
	for i, v in enumerate(ob.data.vertices):
		for g in v.groups:
			if g.group == head:
				H[i] = g.weight
			elif g.group == jaw:
				J[i] = g.weight
	both = H + J
	share = np.divide(J, both, out=np.zeros_like(J), where=both > 0.02)
	move = [i for i in np.nonzero(free & (both > 0.02))[0] if i not in animal.fixed]
	for _ in range(14):
		new = share.copy()
		for i in move:
			ns = [j for j in beside[i] if both[j] > 0.02]
			if ns:
				new[i] = 0.4 * share[i] + 0.6 * np.mean(share[ns])
		share = new
	for i in move:
		ob.vertex_groups["Head"].add([int(i)], float(both[i] * (1 - share[i])), "REPLACE")
		ob.vertex_groups["Jaw"].add([int(i)], float(both[i] * share[i]), "REPLACE")


class MeatEater(Dino):
	if os.environ.get("FAST"):  # to judge a shape: a coarse skin, built much faster. Never for an export
		TEX_RES = 768
	THROAT = 0.2
	CLOSE = False  # close_mouth() and soften_cheeks()
	FOLD_TAIL = 0.72  # share of the way from the hips to the tail's tip in which folded triangles are repaired

	def cut_mouth(self, V, F):
		got = super().cut_mouth(V, F)
		return close_mouth(self, *got) if self.CLOSE else got

	def skin(self, ob, arm):
		super().skin(ob, arm)
		if self.CLOSE:
			soften_cheeks(self, ob)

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
