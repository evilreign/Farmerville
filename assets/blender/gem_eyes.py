"""Eyes of the Crystal Caverns animals, each after pictures of its own kind.

Ankylosaurus: small, deep amber, round pupil (life pictures of it). Kosmoceratops: red-brown with a dark rim (the same).
Caihong: nearly black brown (Alex's pictures). Carbuncle: a fennec's, very dark. Pulmonoscorpius: a scorpion's, a plain
glossy black bead without iris or pupil.
"""

import numpy as np

from dino_common import Z, mix, noise3, rgb, smoothstep, unit


def ball(q, e, iris=None, pupil=26, ring=52, slit=1.0, rim=0.7, glow=0.35, white=rgb(30, 22, 24)):
	"""Colours at the unit directions q (n, 3) from the middle of the eye e. iris None: a glossy black bead."""
	f, u, s = e["f"], e["u"], e["s"]
	x, y = q @ s, q @ u
	side = np.sign(s[1] or 1)
	spot = lambda d, a, b: smoothstep(b, a, np.degrees(np.arccos(np.clip(q @ unit(d), -1, 1))))
	if iris is None:
		c = np.tile(rgb(12, 11, 14), (len(q), 1))
		c = mix(c, rgb(66, 74, 90), 0.75 * smoothstep(0.1, 0.75, y))  # the sky in it
		c = mix(c, rgb(44, 40, 46), 0.6 * smoothstep(-0.45, -0.8, y))  # and the ground
	else:
		ang = np.degrees(np.arccos(np.clip(q @ f, -1, 1)))
		hole = np.degrees(np.sqrt((x / slit) ** 2 + y ** 2)) + 90 * (q @ f < 0)
		way = np.arctan2(y, x)
		t = np.clip((ang - pupil) / (ring - pupil), 0, 1)
		ray = noise3(np.stack([np.cos(way) * 7, np.sin(way) * 7, 0.9 * t + side], 1)) - 0.5
		lit = 0.86 + 0.5 * ray + glow * np.exp(-((t - 0.3) / 0.3) ** 2) + 0.25 * smoothstep(0.2, -0.5, y)
		c = np.clip(np.asarray(iris) * lit[:, None], 0, 1)
		c = c * (1 - rim * smoothstep(0.62, 1.0, t))[:, None]
		c = mix(c, white, smoothstep(ring - 2, ring + 4, ang))
		c = mix(c, rgb(13, 10, 12), smoothstep(pupil + 2.5, pupil - 2.5, hole))
	return mix(c, rgb(253, 251, 247), spot(f + 0.42 * u + 0.22 * side * s, 8, 12))


def paint(animal, img, raster, **look):
	"""Paints the balls of both eyes into the finished texture img."""
	P, _, M, K, S = raster
	for e in animal.eyes.values():
		m = M & (K == Z.EYE) & (S == e["sx"])
		q = P[m] - e["c"]
		img[m] = ball(q / Z._len(q)[:, None], e, **look)
	return Z.dilate(np.where(M[..., None], img, 0), M)
