"""Eyes for dinosaurs that shouldn't share the base's one eye: painted over the balls the base has coloured already.

An iris that is lighter round the pupil and darkens to its rim, with soft clouds in it, a pupil of any height and width, the
shadow of the upper lid, and a small dim reflection instead of a white dot."""

from __future__ import annotations

import numpy as np

import zone6_common as Z
from dino_common import _len, fbm, mix, rgb, smoothstep, unit

BLACK = rgb(16, 12, 12)


def paint_eyes(an, img, raster, iris, inner, rim, reflection=0.4, shadow=0.45):
	"""iris: the main colour, inner: next to the pupil, rim: its outer edge and the ball beyond. Sizes come from the species'
	IRIS, PUPIL and SLIT (degrees, and width over height)."""
	P, _, M, K, S = raster
	for e in an.eyes.values():
		m = M & (K == Z.EYE) & (S == e["sx"])
		q = P[m] - e["c"]
		q /= _len(q)[:, None]
		up, side = q @ e["u"], q @ e["s"]
		ang = np.degrees(np.arccos(np.clip(q @ e["f"], -1, 1)))
		hole = np.degrees(np.sqrt((side / an.SLIT) ** 2 + up ** 2))
		out = np.clip((ang - an.PUPIL * min(an.SLIT, 1)) / (an.IRIS - an.PUPIL * min(an.SLIT, 1)), 0, 1)
		c = mix(np.tile(inner, (len(q), 1)), iris, smoothstep(0.0, 0.5, out))
		c = c * (0.86 + 0.28 * fbm(q * 5 + 11, 1.0, 2, 3))[:, None]
		c = mix(c, rim, smoothstep(0.62, 1.0, out))
		c = mix(c, rim * 0.45, smoothstep(an.IRIS - 1, an.IRIS + 5, ang))
		c = mix(c, BLACK, smoothstep(an.PUPIL + 2.5, an.PUPIL - 2.5, hole) * (q @ e["f"] > 0))
		c = c * (1 - shadow * smoothstep(0.15, 0.75, up))[:, None]
		spot = np.degrees(np.arccos(np.clip(q @ unit(e["f"] + 0.4 * e["u"] + 0.2 * e["s"] * np.sign(e["s"][1] or 1)), -1, 1)))
		img[m] = np.clip(mix(c, rgb(236, 232, 222), reflection * smoothstep(8, 3, spot)), 0, 1)
	return Z.dilate(np.where(M[..., None], img, 0), M)
