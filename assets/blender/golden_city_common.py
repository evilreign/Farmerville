"""What the big-mouthed dinosaurs of the Golden City share: mouths without a gap at their corners."""

from __future__ import annotations

import numpy as np


class SealedMouth:
	"""Goes before Dino in a class's bases."""

	def cut_mouth(self, V, F):
		"""The base parts the skin at every point on the height of the lips, also behind the corner of the mouth, which tears a
		slit there when the jaw drops: those points are joined again. The back wall of the mouth comes from each corner to the middle, and
		as one corner always lies a little deeper than the other its halves would miss each other there: they get the same end, and reach a little past the middle.
		On lips that slope down steeply the front of the lining can face away from the mouth, where it isn't drawn: it is turned."""
		V, F, skin = super().cut_mouth(V, F)
		at = lambda p: tuple(np.round(np.asarray(p, float), 6))
		lips, first, same = {at(p) for p in self.rim}, {}, {}
		for i in sorted({i for f in F for i in f if i < skin}):
			k = at(V[i])
			if k in lips or not self.in_face(np.asarray(V[i])[None])[0]:
				continue
			if k in first:
				same[i] = first[k]
				self.fixed[first[k]] = {"Head": 0.5, "Jaw": 0.5}
			first.setdefault(k, i)
		F = [tuple(same.get(i, i) for i in f) for f in F]
		n = len(self.rim)
		for row in (4, 9):  # the innermost rows of the palate and of the floor
			l, r = skin + row * n, skin + row * n + n - 1
			assert abs(V[l][0]) < 1e-9 and abs(V[r][0]) < 1e-9, "the lining no longer has five rows above and five below"
			V[l] = V[r] = (V[l] + V[r]) / 2
			w = {b: (self.fixed[l].get(b, 0.0) + self.fixed[r].get(b, 0.0)) / 2 for b in ("Head", "Jaw")}
			self.fixed[l] = self.fixed[r] = w
			for i, p in enumerate(self.rim):
				V[skin + row * n + i] = V[skin + row * n + i] - [0.12 * p[0], 0.0, 0.0]
		tip, turned = self.head_ab(self.rim)[0].max() - self.MOUTH_INSET, 0
		for k, f in enumerate(F):
			if min(f) < skin or len({(i - skin) // (5 * n) for i in f}) > 1:  # the skin, and the back wall
				continue
			P = [V[i] for i in f]
			m = sum(P) / len(P)
			q = min(float(self.head_ab(m[None])[0][0]), tip) - 0.02
			if np.cross(P[2] - P[0], P[-1] - P[1]) @ (self.hp(0, q, float(self.lip(np.array([q]))[0])) - m) < 0:
				F[k], turned = f[::-1], turned + 1
		print(f"mouth: {len(same)} points behind its corners joined again, {turned} faces of the lining turned", flush=True)
		return V, F, skin
