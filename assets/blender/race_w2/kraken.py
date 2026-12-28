"""Tier 28: Krakenpeck and THE SUNLESS SEA, the ocean under the mine. A kraken sits over the finish; its arms are smooth.

The first part holds shapes that viking.py and aurora.py use too: smooth curves, tapering tendrils, webs and tubes with a
paler underside, and a paint whose colour changes with height ("fade").
"""
import math

import numpy as np

import bird_common as bc
import buildings as B
from bird_common import Part, SIDES, const_w, mix, rgb, smoothstep
from race_chickens import GOLD, RaceChicken, collar, dress
from race_courses import TAU, V, along, ring, sign, smooth, sol, torus
from race_courses2 import X90, ball
from mathutils import Matrix, Vector


# ---- shared: paint ----
def k_fade(N, stops):
	"""Smooth colours up the height of a piece: [(z, colour), ...] from low to high."""
	z = N.math("ADD", N.z, N.math("MULTIPLY", N.math("SUBTRACT", N.vnoise(N.obj, 0.5, 2.0), 0.5), 0.25))
	col = B.srgb(stops[0][1])
	for (z0, _), (z1, c) in zip(stops, stops[1:]):
		col = N.mix(N.maprange(z, z0, z1), col, B.srgb(c))
	return col


B.KINDS["fade"] = k_fade
fade = lambda *stops: ("fade", dict(stops=stops))


# ---- shared: parts of a bird ----
def fine(pts, radii, per=5):
	"""A smooth curve through a few points, as arrays."""
	p, r = smooth(pts, list(radii), per)
	return np.array([tuple(q) for q in p]), np.array(r)


def near(f, lo, hi, pad=0.15):
	"""f where it matters; further off only the distance to its box, which is quicker."""
	lo, hi = np.asarray(lo, float), np.asarray(hi, float)

	def g(P):
		d = np.linalg.norm(np.maximum(np.maximum(lo - P, P - hi), 0), axis=1)
		m = d < pad
		if m.any():
			d[m] = f(P[m])
		return d
	return g


def tendril(p, r):
	"""A tube through p (from fine() or curl())."""
	def f(P):
		d = np.full(len(P), 9.0)
		for i in range(len(p) - 1):
			d = np.minimum(d, bc.sd_roundcone(P, p[i], p[i + 1], r[i], r[i + 1]))
		return d
	return near(f, (p - r[:, None]).min(0), (p + r[:, None]).max(0))


def curl(p0, az, up, turn, L, n=22, grip=2.0, side=0.0):
	"""A curve that rolls up towards its end. az: degrees sideways from straight back, up: the angle it leaves at, turn:
	how far it bends in all. Returns the points and which way is inward at each."""
	a, p, out, inn = math.radians(az), np.array(p0, float), [], []
	h = np.array((math.sin(a), -math.cos(a), 0))
	s = np.array((math.cos(a), math.sin(a), 0))
	for i in range(n + 1):
		t = i / n
		th = math.radians(up + turn * t ** grip)
		out.append(p.copy())
		inn.append((h * -math.sin(th) + np.array((0, 0, math.cos(th)))) * (1 if turn > 0 else -1))
		p = p + (h * math.cos(th) + np.array((0, 0, math.sin(th))) + s * side * t) * (L / n)
	return np.array(out), np.array(inn)


def sash(p, across, half, thick):
	"""A ribbon through p: which way it is wide and by how much on either side, at each point; thick on either side of it."""
	d = np.gradient(p, axis=0)
	d /= np.linalg.norm(d, axis=1)[:, None]
	a = across - d * np.sum(across * d, 1)[:, None]
	a /= np.linalg.norm(a, axis=1)[:, None]

	def f(P):
		best = np.full(len(P), 9.0)
		for i in range(len(p) - 1):
			e = p[i + 1] - p[i]
			t = np.clip((P - p[i]) @ e / (e @ e), 0, 1)
			q = P - p[i] - t[:, None] * e
			s = a[i] + t[:, None] * (a[i + 1] - a[i])
			u = np.sum(q * s, 1)
			w = np.abs(u) - (half[i] + t * (half[i + 1] - half[i])) + thick
			v = np.linalg.norm(q - u[:, None] * s, axis=1)
			best = np.minimum(best, np.hypot(np.maximum(w, 0), v) - thick)
		return best
	h = half[:, None] + thick
	return near(f, (p - h).min(0), (p + h).max(0))


def place(P, p):
	"""For every point of P: the nearest of the points p, and how far along that is, 0 to 1."""
	d = np.linalg.norm(P[:, None] - p[None], axis=2)
	i = np.argmin(d, 1)
	return i, i / (len(p) - 1)


def along_w(p, *names):
	"""Weights that pass from one bone to the next along the curve p."""
	def f(P):
		t = place(P, p)[1] * (len(names) - 1)
		out = {}
		for j, b in enumerate(names):		# the same bone may come more than once
			out[b] = out.get(b, 0) + np.clip(1 - np.abs(t - j), 0, 1)
		return out
	return f


def sd_poly(X, Y, poly):
	"""Signed distance to a polygon in the plane."""
	poly = np.asarray(poly, float)
	d, s = np.full(len(X), 1e9), np.ones(len(X))
	for i in range(len(poly)):
		a, b = poly[i], poly[i - 1]
		ex, ey = b - a
		wx, wy = X - a[0], Y - a[1]
		t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
		d = np.minimum(d, np.hypot(wx - t * ex, wy - t * ey))
		c = np.stack([Y >= a[1], Y < b[1], ex * wy > ey * wx])
		s = np.where(c.all(0) | (~c).all(0), -s, s)
	return d * s


def frame(o, a, b):
	"""Origin and axes (as columns): along a, towards b, and out of that plane."""
	a = np.array(a, float) / np.linalg.norm(a)
	b = np.array(b, float) - a * (np.array(b, float) @ a)
	b /= np.linalg.norm(b)
	return np.array(o, float), np.stack([a, b, np.cross(a, b)], 1)


def slab(F, poly, half, pad=0.12, soft=0.012):
	"""A flat thing with this outline, lying in the first two axes of the frame F."""
	o, R = F
	poly = np.asarray(poly, float)
	c = o + (R @ np.array([[u, v, w] for u, v in poly for w in (-half, half)]).T).T

	def f(P):
		q = (P - o) @ R
		return bc.smax(sd_poly(q[:, 0], q[:, 1], poly) * 0.9, np.abs(q[:, 2]) - half, soft)
	return near(f, c.min(0), c.max(0), pad)


def web(base, tips, sag=0.3):
	"""The outline of a fin: rays from base points to tips, the skin between them hanging back by sag."""
	out = [base[0]]
	for i, t in enumerate(tips):
		if i:
			m, r = (np.array(t) + tips[i - 1]) / 2, (np.array(base[i]) + base[i - 1]) / 2
			out.append(tuple(m + (r - m) * sag))
		out.append(t)
	return out + list(reversed(base[1:]))


def rays(P, F, base, tips, r=0.013):
	"""1 along the rays of a fin."""
	q = (P - F[0]) @ F[1]
	d = np.full(len(P), 9.0)
	for a, b in zip(base, tips):
		a, b = np.array(a), np.array(b)
		t = np.clip((q[:, :2] - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
		d = np.minimum(d, np.linalg.norm(q[:, :2] - a - t[:, None] * (b - a), axis=1))
	return smoothstep(r * 1.5, r * 0.7, d)


def wing_mask(P, soft=0.012):
	"""1 inside the outline of a folded wing, for the wing and for the body under it. The wing is a thin shell: whatever is
	painted on the body there shines through its edges as smudges, so stripes and gradients of the body stop at this mask."""
	q = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
	return smoothstep(soft, 0.0, bc.wing_patch(q, (0.3, -0.1, 0.97), (0.2, 0.32, 0.165), -10))


def neck_band(P, region, z, half, names=("neck", "body")):
	"""The paint of a collar() by where it lies, not by which part is nearest: its edges come out clean."""
	near_ = np.isin(region, names) & (P[:, 1] > 0.0) & (P[:, 2] > 0.95)
	return near_ * smoothstep(half + 0.007, half - 0.001, np.abs(P[:, 2] - z + 0.5 * (P[:, 1] - 0.27)))


# ---- shared: parts of a course ----
def hull(k, rings, key, caps=(True, True)):
	"""A loft whose faces choose their paint: key(i, j) for the j-th side of the i-th length."""
	vs = [[k.bm.verts.new(Vector(p)) for p in r] for r in rings]
	n = len(vs[0])
	pick = key if callable(key) else lambda i, j: key
	for i in range(len(vs) - 1):
		for j in range(n):
			f = k.bm.faces.new((vs[i][j], vs[i][(j + 1) % n], vs[i + 1][(j + 1) % n], vs[i + 1][j]))
			f.material_index = k.mi(pick(i, j))
	for e, i in ((0, 0), (-1, len(vs) - 2)):
		if caps[e]:
			k.bm.faces.new(vs[e] if e else list(reversed(vs[e]))).material_index = k.mi(pick(i, 0))


def tube(k, pts, rads, key, sides=10, inner=(0, 1, 0), wide=1.0):
	"""A round tube. Its first and last sides lie on the inner side of the bend: inner is the normal of the plane it bends
	in, or a function of the point. wide stretches it out of that plane."""
	pts, rings = [Vector(p) for p in pts], []
	for i, p in enumerate(pts):
		d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
		a = Vector(inner(p)) if callable(inner) else Vector(inner).cross(d)
		a = (a - d * a.dot(d)).normalized()
		b = d.cross(a)
		rings.append([p + a * math.cos(TAU * (j + 0.5) / sides) * rads[i] + b * math.sin(TAU * (j + 0.5) / sides) * rads[i] * wide for j in range(sides)])
	hull(k, rings, key)


def finger(k, pts, r0, r1, key, sides=7, per=3, under=None, inner=(0, 1, 0), mid=None, pale=2):
	"""A thick smooth arm through a few points, with a round end and, if given, an underside of another paint."""
	p, _ = smooth(pts, [1] * len(pts), per)
	n = len(p) - 1
	r = [r0 + (r1 - r0) * (i / n) if mid is None else (r0 + (mid - r0) * 2 * i / n if i * 2 < n else mid + (r1 - mid) * (2 * i / n - 1)) for i in range(n + 1)]
	d = (p[-1] - p[-2]).normalized()
	for t, q in ((0.6, 0.74), (0.95, 0.12)):
		p.append(p[n] + d * r1 * t)
		r.append(r1 * q)
	tube(k, p, r, (lambda i, j: under if j < pale or j >= sides - pale else key) if under else key, sides, inner)


def roll(at, up, turn, L, n=5, grip=1.6, M=None, lean=0.0):
	"""Points of an arm that curls up, in the XZ plane or M's: leaves at the angle up, bends by turn (radians)."""
	p, out = V(*at), []
	for i in range(n * 4 + 1):
		t = i / (n * 4)
		th = up + turn * t ** grip
		if i % 4 == 0 or t > 0.5 and i % 2 == 0:
			out.append(p.copy() if M is None else M @ p)
		p = p + V(math.cos(th), lean, math.sin(th)) * (L / (n * 4))
	return out


def band(k, pts, across, half, t, key, per=5):
	"""A ribbon through a few points: half its width at each of them, across: which way that is (one, or one each)."""
	n = len(pts)
	p, h = smooth(pts, half if isinstance(half, (list, tuple)) else [half] * n, per)
	ax = [Vector(a) for a in across] if isinstance(across[0], (list, tuple, Vector)) else [Vector(across)] * n
	rings = []
	for i, c in enumerate(p):
		d = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
		j = min(i // per, n - 2)
		a = ax[j].lerp(ax[j + 1], i / per - j)
		a = (a - d * a.dot(d)).normalized()
		w = d.cross(a) * t
		rings.append([c + a * h[i] * u + w * (f if abs(u) < 1 else 0) for u, f in ((-1, 0), (-0.8, 1), (0.8, 1), (1, 0), (0.8, -1), (-0.8, -1))])
	hull(k, rings, key)


# ---------------------------------------------------------------------------------------------------------------------
# The look
# ---------------------------------------------------------------------------------------------------------------------
PAINTS = {
	"kraken_skin": sol((18, 92, 108), (46, 150, 152), 0.7), "kraken_deep": sol((16, 58, 84), (34, 98, 116), 0.7), "kraken_pale": sol((246, 164, 134), (255, 208, 178), 0.6),
	"kraken_coral": sol((232, 88, 82), (255, 142, 116), 0.8), "kraken_pink": sol((226, 118, 156), (255, 172, 196), 0.8), "kraken_pearl": sol((238, 222, 232), (255, 252, 250), 0.35),
	"kraken_shell": sol((250, 206, 176), (255, 236, 214), 0.6), "kraken_shell2": sol((232, 124, 108), (250, 166, 140), 0.6), "kraken_rock": sol((66, 96, 120), (112, 148, 164), 0.7),
	"kraken_rock2": sol((92, 126, 144), (146, 182, 190), 0.7), "kraken_sea": sol((14, 78, 116), (30, 124, 158), 0.6), "kraken_sea2": sol((44, 150, 172), (92, 204, 206), 0.6),
	"kraken_foam": sol((196, 240, 236), (244, 255, 252), 0.6), "kraken_kelp": sol((38, 118, 88), (92, 176, 108), 0.9), "kraken_dark": sol((12, 26, 44), (26, 48, 70), 0.6),
	"kraken_cliff": fade((0, (44, 74, 104)), (5, (78, 116, 140)), (10, (106, 148, 164)), (15, (150, 190, 192))),
	"kraken_head": fade((12.5, (18, 78, 100)), (15.0, (34, 134, 142)), (18.0, (96, 200, 180))),
}

THEME = dict(
	rooster="Krakenpeck", chicken="Krakenpeck", size=2.2, boost="SEAHORSE RUSH!",
	hits=dict(bale="CLAMMED UP!", hurdle="TANGLED!", mud="GLUG GLUG!", roller="SHELL SHOCK!"),
	sign="THE SUNLESS SEA", signColor=(206, 255, 236),
	track=("Sand", ((112, 156, 158), (102, 146, 150))), infield=("Slate", (40, 84, 104)), glow=(206, 255, 130), tint=(46, 132, 142))
FACE = (0.98, 0.14, -0.02)


class Bird(RaceChicken):
	"""Krakenpeck: something enormous hatched him by mistake. A tail of six arms, a crest like a sail."""
	VARIANTS = ["Krakenpeck"]
	TARGET_TRIS = 6300
	TRIS = (2000, 8000)
	LO = (-0.78, -1.5, -0.03)
	HI = (0.78, 0.85, 2.45)
	IRIS = rgb(255, 214, 70)
	DROP = ("comb", "wattle", "tail")
	PAL = dict(base=rgb(26, 116, 130), light=rgb(74, 184, 178), deep=rgb(246, 158, 128), neck=rgb(40, 150, 156), edge=rgb(16, 78, 104),
		tail=rgb(26, 116, 130), leg=rgb(244, 140, 104), beak=rgb(255, 200, 92), comb=rgb(248, 116, 96))
	# where it starts, sideways, angle, bend, length, thickness
	ARMS = (((0, -0.42, 1.06), 0, 14, 345, 1.85, 0.12), ((0.1, -0.36, 1.18), 25, 86, -350, 1.75, 0.115), ((0.18, -0.36, 1.0), 56, 2, 335, 1.4, 0.105))
	CREST = ([(-0.13, 0.03), (-0.02, 0.09), (0.09, 0.09), (0.19, 0.02), (0.25, -0.1)], [(-0.05, 0.3), (0.14, 0.5), (0.36, 0.5), (0.52, 0.34), (0.5, 0.1)])
	EAR = ([(0, 0.05), (0.01, 0), (0, -0.05)], [(0.2, 0.2), (0.31, 0.06), (0.24, -0.1)])
	FIN = ([(-0.02, 0.05), (0.14, 0.05), (0.28, 0.03)], [(0.2, 0.36), (0.48, 0.25), (0.6, 0.02)])

	def extras(self):
		out, self.curves, self.fins = [], [], []
		for a in self.ARMS:
			for e in (-1, 1) if a[1] else (1,):
				(x, y, z), az, up, turn, L, r = a
				p, inn = curl((e * x, y, z), e * az, up, turn, L, 26, 1.7)
				rr = r * (1 - 0.8 * np.linspace(0, 1, len(p)) ** 0.8) + 0.004
				out.append(Part("arm", tendril(p, rr), 0.03, along_w(p, "Hips", "Tail1", "Tail2", "Tail2", "Tail2"), "arm%d" % len(self.curves), tau=0.012))
				self.curves.append((p, inn))
		w = const_w(Head=1)

		def fin(F, shape, half, bones, k=0.015):
			name = "fin%d" % len(self.fins)
			out.append(Part("fin", slab(F, web(*shape), half), k, bones, name, tau=0.01))
			self.fins.append((F, *shape))
		fin(frame((0, 0.42, 1.62), (0, -1, 0), (0, 0, 1)), self.CREST, 0.022, w)
		for s, sx in SIDES.items():
			fin(frame((sx * 0.1, 0.33, 1.6), (sx * 0.62, -0.78, 0.05), (sx * 0.1, 0, 1)), self.EAR, 0.019, w)
			fin(frame((sx * 0.33, -0.02, 1.03), (sx * 0.2, -1, -0.06), (sx * 0.62, 0, 0.8)), self.FIN, 0.021, const_w(**{f"Wing{s}_Upper": 0.35, f"Wing{s}_Lower": 0.65}))
			for x, y, L, lean, r in ((0.03, 0.545, 0.3, 0.1, 0.036), (0.085, 0.5, 0.24, 0.28, 0.032)):		# whiskers, curling outwards
				pts = [(sx * x, y, 1.49), (sx * (x + lean * 0.1), y + 0.03, 1.49 - L * 0.5), (sx * (x + lean * 0.35), y + 0.035, 1.49 - L * 0.92), (sx * (x + lean * 0.35 + 0.06), y + 0.04, 1.49 - L * 0.98), (sx * (x + lean * 0.35 + 0.09), y + 0.045, 1.49 - L * 0.78)]
				p, rr = fine(pts, [r, r, r * 0.85, r * 0.72, r * 0.6], 4)
				out.append(Part("whisker", tendril(p, rr), 0.015, w, "whisker", tau=0.01))
		out.append(collar("gold", 1.16, 0.034, 0.008))
		b = const_w(Chest=0.8, Neck=0.2)
		c = np.array((0, 0.475, 0.98))		# a pearl held by three gold prongs
		out.append(Part("clasp", lambda P: bc.smin(bc.sd_roundcone(P, c + (0, -0.03, 0.03), c + (0, -0.05, 0.13), 0.075, 0.04), np.abs(np.linalg.norm(P - c - (0, -0.02, 0), axis=1) - 0.1) * 0.8 + np.maximum(np.abs(P[:, 1] - c[1] + 0.01) - 0.012, 0) - 0.02, 0.02), 0.01, b, "gold", tau=0.006))
		out.append(Part("pearl", lambda P: bc.sd_sphere(P, tuple(c + (0, 0.012, 0)), 0.09), 0.0, b, "pearl", tau=0.005))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		c = self.PAL
		coral, pale = rgb(248, 112, 96), rgb(255, 200, 168)
		body = np.isin(region, ["body", "drum"])
		up = smoothstep(0.66, 1.2, z + 0.05 * np.sin(y * 9))
		col = np.where(body[:, None], mix(mix(rgb(252, 178, 146), rgb(38, 140, 146), smoothstep(0.0, 0.42, up)), rgb(18, 82, 108), smoothstep(0.45, 1.0, up)), col)
		neck = np.isin(region, ["neck", "head"])
		col = np.where(neck[:, None], mix(rgb(30, 122, 138), rgb(98, 206, 194), smoothstep(1.2, 1.72, z)), col)
		col = mix(col, pale, neck * smoothstep(0.3, 0.8, N[:, 1]) * smoothstep(1.46, 1.2, z) * 0.9)
		wing = region == "wing"
		w = mix(rgb(40, 156, 160), rgb(18, 84, 110), smoothstep(0.05, -0.4, y))
		w = mix(w, rgb(120, 218, 202), 0.55 * smoothstep(0.55, 0.95, np.cos((z - 0.35 * y) * 44)))
		col = np.where(wing[:, None], w, col)
		for i, (p, inn) in enumerate(self.curves):
			m = region == "arm%d" % i
			if m.any():
				# One broad sweep by where it is, not by which part of the arm it is: the coils fold over themselves in the
				# texture, so a pale underside, or tips of another colour, came out as specks.
				t = np.linalg.norm(P[m] - (0, -0.3, 1.0), axis=1)
				col[m] = mix(mix(mix(rgb(20, 88, 114), rgb(40, 158, 164), smoothstep(0.2, 0.6, t)), rgb(250, 132, 112), smoothstep(0.62, 0.96, t)), rgb(255, 196, 160), smoothstep(0.96, 1.2, t))
		for i, (F, base, tips) in enumerate(self.fins):
			m = region == "fin%d" % i
			q = np.linalg.norm(P - F[0], axis=1) / max(np.hypot(*t) for t in tips)
			f = mix(mix(rgb(30, 128, 142), rgb(240, 104, 100), smoothstep(0.25, 0.75, q)), rgb(255, 176, 130), smoothstep(0.75, 1.05, q))
			f = mix(f, rgb(255, 226, 190), 0.75 * rays(P, F, base, tips))
			col = np.where(m[:, None], f, col)
		col = np.where((region == "whisker")[:, None], mix(coral, rgb(255, 180, 146), smoothstep(1.45, 1.2, z)), col)
		col = dress(col, region, N, {"gold": GOLD, "pearl": (rgb(236, 206, 226), rgb(255, 253, 248))})
		gold = mix(*GOLD, smoothstep(-0.4, 0.8, N[:, 2]))
		return mix(col, gold, neck_band(P, region, 1.165, 0.03))


# ---------------------------------------------------------------------------------------------------------------------
def scallop(k, M, r, keys=("kraken_shell", "kraken_shell2"), ribs=5, deep=0.3, t=0.06, spread=1.25):
	"""Half a scallop shell: its hinge at M's origin, fanning out along M's +Z, its round back towards -Y."""
	for i in range(ribs):
		rows = []
		for u in (0.05, 0.4, 0.75, 1.0):
			row = []
			for f in (0, 0.5, 1):
				a = spread * (2 * (i + f) / ribs - 1)
				q = r * u * (1 - 0.1 * abs(a) ** 2 / spread ** 2) * (1.0 if f == 0.5 or u < 1 else 0.95)
				y = -deep * r * math.sin(math.pi * min(u, 1) ** 0.8 * 0.86) * math.cos(a * 0.75) - (0.06 * r * u if f == 0.5 else 0)
				row.append(V(math.sin(a) * q, y, math.cos(a) * q))
			rows.append([M @ p for p in row] + [M @ (p + V(0, t * r + 0.02, 0)) for p in (row[2], row[0])])
		k.loft(rows, keys[i % 2])
	k.lathe([(0, -0.3 * r), (0.1 * r, -0.24 * r), (0.13 * r, 0), (0.1 * r, 0.24 * r), (0, 0.3 * r)], 8, keys[1], M=M @ Matrix.Rotation(math.pi / 2, 4, "Y"))


def clam(s, M, r, gape=1.15, pearl=0.36, glow=True):
	"""Open towards -Y, M on the ground under the hinge."""
	k = s.k
	scallop(k, M @ Matrix.Translation((0, 0, r * 0.3)) @ Matrix.Rotation(math.pi / 2 + 0.06, 4, "X"), r, ribs=7, deep=0.3)
	scallop(k, M @ Matrix.Translation((0, 0, r * 0.36)) @ Matrix.Rotation(math.pi / 2 - gape, 4, "X") @ Matrix.Rotation(math.pi, 4, "Z"), r, ribs=7, deep=0.3)
	k.lathe([(r * 0.4, 0), (r * 0.52, r * 0.1), (r * 0.36, r * 0.18), (0, r * 0.18)], 14, "kraken_pink", M=M @ Matrix.Translation((0, -r * 0.53, r * 0.12)))
	ball(k, M @ V(0, -r * 0.56, r * (0.26 + pearl)), r * pearl, "kraken_pearl", 16, 9)
	if glow:
		torus(s.part("Glow"), M @ Matrix.Translation((0, -r * 0.56, r * 0.33)), r * pearl * 0.92, r * 0.05, "r_glow", 16, 4)


def nautilus(k, M, r, keys=("kraken_shell", "kraken_shell2"), turns=2.1, n=16, sides=12, wide=0.92, stripe=2):
	"""A coiled shell in M's XZ plane, r to its outermost edge, its mouth downwards at +X. Returns the mouth's middle and radius."""
	g, rings = 3.1, []
	N_ = int(turns * n)
	for i in range(N_ + 1):
		a = TAU * (i - N_) / n
		R = r * g ** (a / TAU)
		c, q, d = R * (1 + 1 / g) / 2, R * (1 - 1 / g) / 2 * 1.12, V(math.cos(-a), 0, math.sin(-a))
		rings.append([M @ (d * (c + math.cos(TAU * j / sides) * q) + V(0, math.sin(TAU * j / sides) * q * wide, 0)) for j in range(sides)])
	c, q = r * (1 + 1 / g) / 2, r * (1 - 1 / g) / 2 * 1.12
	for f, z in ((1.1, -0.1), (1.12, -0.17), (0.86, -0.16), (0.8, 0.0)):		# the lip
		rings.append([M @ V(c + math.cos(TAU * j / sides) * q * f, math.sin(TAU * j / sides) * q * wide * f, z * q * 1.4) for j in range(sides)])
	hull(k, rings, lambda i, j: "r_gold" if i >= N_ + 1 else "kraken_dark" if i == N_ + 3 else keys[(i // stripe) % 2])
	ball(k, (0, 0, 0), r * g ** -turns * 1.05, keys[0], 9, 6, 1.0, M)		# its first chamber
	return M @ V(c, 0, -0.04 * q), q


def coral(k, at, h, key="kraken_coral", turn=0.0, r=None, seed=0, limbs=4):
	"""A smooth, thick-limbed coral, its branches spread in one plane."""
	M = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z")
	r = r or h * 0.1
	e = 1 if seed % 2 else -1
	for q0, q1, pts in ((1.3, 0.68, ((0, 0, -0.02), (0.03, 0, 0.3), (-0.02, 0, 0.62), (0.05, 0, 0.97))), (1, 0.62, ((0.02, 0, 0.26), (0.22, 0.03, 0.36), (0.33, 0.04, 0.58), (0.32, 0.03, 0.82))),
			(1, 0.62, ((0.0, 0, 0.36), (-0.2, -0.03, 0.44), (-0.33, -0.05, 0.64), (-0.36, -0.04, 0.88))), (0.8, 0.58, ((0.25, 0.03, 0.4), (0.43, 0.06, 0.46), (0.52, 0.08, 0.62))))[:limbs]:
		finger(k, [M @ V(a * h * e, b * h, c * h) for a, b, c in pts], r * q0, r * q1, key, 6 if limbs < 4 else 7, 2)


def lamp(s, at, r, key="kraken_skin"):
	"""An anglerfish's light: a ball in a cup, hanging down from `at`."""
	x, y, z = at
	s.k.lathe([(0, 0.0), (r * 0.42, -r * 0.1), (r * 0.8, -r * 0.62), (0, -r * 0.7)], 10, key, at=at)
	ball(s.part("Glow"), (x, y, z - r * 1.15), r * 0.72, "r_glow", 12, 7, 1.1)


def worn(k, at, rows, key="kraken_cliff", n=14, wob=0.07, seed=1):
	"""A stone the sea has rounded: rows of (radius, height)."""
	k.loft([ring(n, r, at[2] + z, wob, seed + z * 0.35, (at[0], at[1])) for r, z in rows], key)


def trident(k, M, L, q):
	"""Along M's +X, its middle at the origin."""
	T = lambda *p: [M @ V(*c) for c in p]
	k.tube(T((-L / 2, 0, 0), (L / 2 - 0.9 * q, 0, 0)), 0.13 * q, "r_gold", 9)
	k.lathe([(0, -0.24 * q), (0.24 * q, 0), (0, 0.24 * q)], 9, "r_gold", M=M @ Matrix.Translation((-L / 2, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
	x = L / 2 - 0.95 * q
	k.lathe([(0.15 * q, -0.2 * q), (0.24 * q, 0), (0.15 * q, 0.2 * q)], 9, "r_gold", M=M @ Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
	for e in (-1, 0, 1):
		p = T((x, 0, 0), (x + 0.12 * q, 0, e * 0.36 * q), (x + 0.5 * q, 0, e * 0.42 * q), (x + (1.25 if e == 0 else 1.0) * q, 0, e * 0.36 * q))
		pts, r = smooth(p, [0.12 * q, 0.12 * q, 0.13 * q, 0.02 * q], 2)
		k.tube(pts, r, "r_gold", 6)


def arm(k, pts, r0, r1, sides=10, per=2, inner=(0, 1, 0), key="kraken_skin", under="kraken_pale", mid=None):
	finger(k, pts, r0, r1, key, sides, per, under, inner, mid)


# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):
	k, g = s.k, s.part("Glow")
	for e in (-1, 1):
		k.lathe([(0.66, 0), (0.6, 0.2), (0.4, 0.34), (0, 0.38)], 10, "kraken_rock", at=(e * 1.9, 0, 0))
		scallop(k, Matrix.Translation((e * 1.9, 0.1, 0.24)), 1.42, deep=0.22, spread=0.6)
	trident(k, Matrix.Translation((0, -0.42, 1.36)), 4.8, 0.95)
	p = [V(-1.05 + 2.1 * t, -0.42 + math.sin(t * TAU * 1.5) * 0.24, 1.36 + math.cos(t * TAU * 1.5) * 0.24) for t in [i / 9 for i in range(10)]]		# an arm that wants it back
	arm(k, [V(-0.75, 0.1, 0), V(-1.15, -0.1, 0.55)] + p + [V(1.12, -0.42, 1.34), V(1.22, -0.46, 1.1), V(1.02, -0.46, 0.98)], 0.26, 0.1, 8, 1, lambda q: V(0, -0.42 - q.y, 1.36 - q.z))
	ball(g, (0.1, 0, 0.42), 0.4, "r_glow", 12, 7)
	k.lathe([(0.62, 0), (0.56, 0.16), (0.3, 0.2)], 10, "kraken_pink", at=(0.1, 0, 0))


def bale(s):
	k = s.k
	k.lathe([(1.95, 0), (1.8, 0.6), (1.25, 1.05), (0, 1.1)], 12, "kraken_rock", at=(0, 0.3, 0))
	clam(s, Matrix.Translation((0, 1.0, 0.85)), 2.15, 1.45, 0.38)
	coral(k, (-1.15, 0.9, 0.2), 2.7, "kraken_coral", 0.2, seed=2, limbs=3)
	coral(k, (1.3, 0.9, 0.2), 2.0, "kraken_pink", -0.3, seed=1, limbs=3)


def mud(s):
	k, g = s.k, s.part("Glow")
	n = 30
	rim = lambda r, z: ring(n, r, z, 0.03, 2, sy=1.27)
	k.loft([rim(2.36, 0.0), rim(2.28, 0.26), rim(2.08, 0.34), rim(1.88, 0.24)], "kraken_rock", caps=False)
	rows = [(1.94, 0.27), (1.5, 0.2), (1.0, 0.13), (0.5, 0.07), (0.2, 0.05)]
	turn = lambda r: 3.4 * (1 - r / 1.94) ** 1.2		# water going down in three broad arms
	rings = [[V(math.cos(TAU * j / n + turn(r)) * r, math.sin(TAU * j / n + turn(r)) * r * 1.27, z) for j in range(n)] for r, z in rows]
	hull(k, rings, lambda i, j: ("kraken_foam" if j % 10 == 0 else "kraken_sea2" if j % 10 < 5 else "kraken_sea"), (False, False))
	g.lathe([(0.34, 0.075), (0.3, 0.12), (0, 0.1)], 14, "r_glow")
	arm(k, [V(1.6, 1.75, 0.2), V(1.75, 2.0, 0.42), V(1.35, 2.25, 0.5), V(0.9, 2.3, 0.4), V(0.78, 2.02, 0.4), V(1.0, 1.9, 0.44)], 0.24, 0.09, 8, 2, (0, 0, 1))
	for x, y, a, key in ((-1.85, -1.75, 0.8, "kraken_shell"), (-1.95, 1.75, -0.6, "kraken_shell")):
		scallop(k, Matrix.Translation((x, y, 0.36)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Translation((0, 0, -0.3)), 0.66, ribs=5, deep=0.2, spread=0.95)


def boost(s):
	"""A golden seahorse."""
	k, g = s.k, s.part("Glow")
	pts = [V(-0.02, 0, 0.62), V(-0.24, 0, 0.5), V(-0.34, 0, 0.26), V(-0.16, 0, 0.08), V(0.1, 0, 0.12), V(0.22, 0, 0.36), V(0.16, 0, 0.68), V(-0.12, 0, 1.0), V(-0.2, 0, 1.34), V(0.0, 0, 1.72), V(0.18, 0, 2.05), V(0.1, 0, 2.3)]
	p, r = smooth(pts, [0.05, 0.075, 0.1, 0.12, 0.14, 0.17, 0.22, 0.33, 0.38, 0.29, 0.21, 0.24], 3)
	tube(k, p, r, lambda i, j: "kraken_pale" if 18 < i and 3 <= j <= 6 else "r_gold", 10, wide=0.8)
	ball(k, (0, 0, 0), 0.33, "r_gold", 12, 7, 0.95, Matrix.Translation((0.04, 0, 2.3)) @ Matrix.Diagonal((1.05, 0.82, 1, 1)))
	k.tube(*smooth([V(-0.1, 0, 2.28), V(-0.42, 0, 2.18), V(-0.66, 0, 2.1)], [0.2, 0.115, 0.13], 3), "r_gold", 9)
	for e in (-1, 1):
		ball(k, (-0.05, e * 0.22, 2.4), 0.1, "kraken_dark", 10, 6)
	k.prism([(0.02 + a, 1.28 + b * 0.9) for a, b in ((0.1, 0.3), (0.44, 0.5), (0.52, 0.18), (0.62, -0.12), (0.34, -0.18), (0.28, -0.4), (0.05, -0.2))], -0.06, 0.06, "kraken_coral", axis="Y", bevel=0.02)
	k.prism([(0.02, 2.5), (-0.14, 2.8), (0.12, 2.66), (0.3, 2.78), (0.32, 2.5), (0.52, 2.42), (0.3, 2.2)], -0.06, 0.06, "kraken_coral", axis="Y", bevel=0.02)
	torus(g, Matrix.Translation((0, 0, 1.3)) @ Matrix.Rotation(0.35, 4, "Y"), 0.84, 0.075, "r_glow", 22, 5)


def roller(s):
	"""A pearl as tall as a rooster, with an arm coiled round either side of it."""
	k, g = s.k, s.part("Glow")
	c = V(0, 0, 1.9)
	ball(k, c, 1.72, "kraken_pearl", 16, 9)
	for e in (-1, 1):
		for i in range(3):
			pts = []
			for j in range(6):
				t = j / 5
				a, lat = TAU * i / 3 + 2.4 * t * e, 0.34 + 1.02 * (1 - t) ** 0.8
				pts.append(c + V(math.sin(lat) * math.cos(a), -e * math.cos(lat), math.sin(lat) * math.sin(a)) * 1.64)
			finger(k, pts, 0.4, 0.14, "kraken_skin", 7, 2, "kraken_pale", lambda p: c - p, None, 1)
	k.lathe([(1.66, -0.3), (1.86, -0.24), (1.9, 0), (1.86, 0.24), (1.66, 0.3)], 24, "r_gold", M=Matrix.Translation(c) @ X90, closed=True)
	for e in (-1, 1):
		torus(g, Matrix.Translation(c + V(0, e * 0.36, 0)) @ X90, 1.76, 0.08, "r_glow", 20, 4)


def rail(s):
	k, g = s.k, s.part("Glow")
	k.lathe([(0.62, 0), (0.54, 0.26), (0.3, 0.6), (0.3, 1.6), (0.5, 2.44), (0.36, 2.6), (0, 2.62)], 10, "kraken_rock", at=(-4, 0, 0))
	ball(k, (-4, 0, 2.94), 0.44, "kraken_pearl", 12, 7)
	for i in range(3):		# three arms hold the pearl
		a = TAU * i / 3 + 0.5
		d = V(math.cos(a), math.sin(a), 0)
		finger(k, [V(-4, 0, 2.42) + d * 0.4, V(-4, 0, 2.72) + d * 0.57, V(-4, 0, 3.08) + d * 0.52, V(-4, 0, 3.24) + d * 0.32], 0.14, 0.07, "kraken_skin", 6, 1)
	for z, ph, r in ((2.02, 0, 0.17), (0.72, math.pi, 0.15)):		# two long arms, waving
		k.tube([V(-4 + 8 * i / 12, -0.02, z + 0.13 * math.sin(TAU * i / 6 + ph)) for i in range(13)], r, "kraken_skin", 8)
	for x in (-3.7, 1.2):
		g.tube([V(x, 0, 1.4), V(x + 2.5, 0, 1.4)], 0.06, "r_glow", 6)
	scallop(k, Matrix.Translation((0, -0.12, 0.62)), 1.36, deep=0.2, spread=0.95)


def arch(s):
	k, g = s.k, s.part("Glow")
	half = [(11.9, 0, 2.4), (11.8, 0.8, 2.0), (11.7, 2.6, 1.45), (11.6, 4.8, 1.25), (11.6, 7.2, 1.4), (11.5, 9.4, 1.65), (11.0, 11.4, 1.65), (9.6, 13.0, 1.4), (7.2, 13.9, 1.12), (4.0, 14.25, 1.0), (0, 14.35, 1.1)]		# one worn arch of stone
	pts, r = smooth([V(-x, 0, z) for x, z, _ in half] + [V(x, 0, z) for x, z, _ in reversed(half[:-1])], [q for _, _, q in half] + [q for _, _, q in reversed(half[:-1])], 1)
	tube(k, pts, r, "kraken_cliff", 12)
	# The kraken, its chin on the arch
	rows = []
	for t, w, d, z in ((0, 1.2, 1.2, 13.2), (0, 2.2, 1.7, 13.7), (0, 2.45, 1.85, 14.5), (0, 2.1, 1.65, 15.3), (0.15, 2.0, 1.6, 16.0), (0.45, 1.75, 1.4, 16.9), (0.8, 1.1, 0.95, 17.6), (1.0, 0.2, 0.2, 17.95)):
		rows.append([V(math.cos(TAU * j / 16) * w, 0.35 + t + math.sin(TAU * j / 16) * d, z) for j in range(16)])
	k.loft(rows, "kraken_head")
	for e in (-1, 1):
		M = Matrix.Translation((e * 1.12, -1.28, 14.62)) @ Matrix.Rotation(e * 0.42, 4, "Z")
		ball(k, (0, 0, 0), 0.74, "kraken_deep", 11, 6, 1.0, M @ Matrix.Diagonal((1, 0.62, 1, 1)))
		ball(g, (0, -0.2, 0), 0.6, "r_glow", 12, 6, 1.0, M @ Matrix.Diagonal((1, 0.7, 1, 1)))
		ball(k, (0, -0.62, 0), 0.2, "kraken_dark", 7, 4, 2.1, M @ Matrix.Diagonal((1, 0.5, 1, 1)))
		k.tube(*smooth([M @ V(-e * 0.75, -0.42, 0.28), M @ V(0, -0.62, 0.55), M @ V(e * 0.8, -0.25, 0.72)], [0.12, 0.24, 0.12], 3), "kraken_skin", 8)		# a frown
		fin = [(1.6, 15.6), (3.1, 17.6), (3.3, 16.4), (4.0, 16.3), (3.2, 15.2), (2.1, 14.8)]
		k.prism([(e * a, b) for a, b in fin], 0.5, 0.75, "kraken_coral", axis="Y")
		arm(k, [V(e * 0.9, 0.4, 13.9), V(e * 3.2, -0.9, 14.8), V(e * 5.8, -0.95, 14.6), V(e * 8.2, -1.15, 14.6), V(e * 10.6, -1.35, 13.4), V(e * 12.6, -1.3, 11.6), V(e * 13.5, 0.2, 9.9), V(e * 12.0, 1.75, 8.6), V(e * 10.1, 0.5, 7.4),
			V(e * 10.6, -1.35, 6.2), V(e * 12.5, -1.4, 5.0), V(e * 13.1, -0.6, 3.8), V(e * 13.4, -0.5, 2.6), V(e * 14.1, -0.5, 2.1), V(e * 14.6, -0.5, 2.7), V(e * 14.2, -0.5, 3.4), V(e * 13.8, -0.5, 3.0)],
			0.85, 0.2, 9, 2, lambda p, e=e: V(e * 11.6 - p.x, -p.y, 0) if p.z < 11.5 else V(0, 0.4, -1), mid=0.5)
		arm(k, [V(e * 1.9, 0.6, 14.2)] + [V(e * x, 0.4, z) for x, z in ((3.6, 14.7), (5.2, 15.7), (5.7, 16.9), (4.9, 17.6), (3.9, 17.2), (3.9, 16.4), (4.5, 16.3))], 0.6, 0.16, 8, 2, (0, -e, 0))
		pts = [V(e * 7.6, -0.6, 13.6), V(e * 7.7, -1.7, 13.7), V(e * 7.7, -2.0, 12.6), V(e * 7.7, -2.0, 11.7)]
		k.tube(*smooth(pts, [0.16, 0.13, 0.1, 0.1], 2), "kraken_deep", 6)
		lamp(s, (e * 7.7, -2.0, 11.9), 0.85, "kraken_coral")
		coral(k, (e * 9.9, -1.9, 0), 3.6, "kraken_coral", 0.3 * e, seed=1 if e > 0 else 2, limbs=2)
	sign(s, 11.0, key="kraken_deep", frame="r_gold", y=-0.95)


def decora(s):
	k, g = s.k, s.part("Glow")
	worn(k, (0, 0.2, 0), ((3.5, 0), (3.3, 0.6), (2.3, 1.1), (1.5, 1.7), (1.35, 2.3), (1.9, 2.8), (1.7, 3.1)))
	M = Matrix.Translation((0.3, 0, 6.2)) @ Matrix.Rotation(0.65, 4, "Z") @ Matrix.Rotation(1.85, 4, "Y")
	mouth, q = nautilus(k, M, 3.35, n=18, sides=12)
	g.lathe([(q * 0.78, 0), (0, 0.02)], 14, "r_glow", M=Matrix.Translation(mouth) @ M.to_3x3().to_4x4() @ Matrix.Diagonal((1, 0.92, 1, 1)) @ Matrix.Translation((0, 0, -0.1 * q)), caps=False)
	arm(k, [V(-1.6, 1.4, 0.4), V(-2.9, 1.2, 2.2), V(-3.3, 1.0, 4.6), V(-2.9, 1.0, 7.0), V(-1.7, 1.0, 9.1), V(-0.2, 0.8, 10.0), V(0.9, 0.6, 9.6), V(1.0, 0.4, 8.9), V(0.4, 0.3, 8.7)], 0.72, 0.18, 10, 2, (0, 1, 0), mid=0.5)
	arm(k, [V(1.5, 0.6, 0.4), V(2.9, 0.2, 1.1), V(3.5, -0.3, 2.6), V(3.1, -0.6, 3.8), V(2.4, -0.7, 3.7), V(2.4, -0.7, 3.0), V(2.9, -0.7, 2.9)], 0.55, 0.15, 10, 2, (0, -1, 0))
	coral(k, (1.5, 1.6, 0.4), 4.6, "kraken_coral", -0.3, 0.36, 1)
	coral(k, (-2.2, -1.5, 0.2), 2.6, "kraken_pink", 0.3, seed=2)
	clam(s, Matrix.Translation((1.4, -1.6, 0.3)) @ Matrix.Rotation(0.3, 4, "Z"), 1.35, 1.0)


def decorb(s):
	"""An anglerfish that thinks it is a street lamp."""
	k, g = s.k, s.part("Glow")
	k.lathe([(1.7, 0), (1.6, 0.25), (1.0, 0.5), (0, 0.55)], 14, "kraken_rock", at=(0, 0.2, 0))
	coral(k, (1.15, 0.7, 0.25), 2.5, "kraken_coral", 0.5, seed=1, limbs=3)
	finger(k, [V(-0.1, 0.3, 0.3), V(-0.2, 0.3, 1.0), V(-0.15, 0.2, 1.6)], 0.3, 0.22, "kraken_pink", 8, 1)
	F = Matrix.Translation((-0.2, 0, 2.3)) @ Matrix.Rotation(0.5, 4, "Z")		# it looks to -X and a little at you
	ball(k, (0, 0, 0), 1.0, "kraken_skin", 16, 9, 0.95, F @ Matrix.Diagonal((1.2, 0.82, 1, 1)))
	ball(k, (0, 0, 0), 0.94, "kraken_pale", 14, 6, 0.6, F @ Matrix.Translation((-0.12, 0, -0.42)) @ Matrix.Diagonal((1.14, 0.84, 1, 1)))
	k.tube(*smooth([F @ V(-0.75, -0.72, -0.3), F @ V(-1.22, -0.3, -0.08), F @ V(-1.3, 0, -0.04), F @ V(-1.22, 0.3, -0.08), F @ V(-0.75, 0.72, -0.3)], [0.05, 0.12, 0.13, 0.12, 0.05], 3), "kraken_deep", 6)		# lips
	for e in (-1, 1):
		ball(k, F @ V(-0.72, e * 0.56, 0.38), 0.27, "kraken_foam", 10, 6)
		ball(k, F @ V(-0.86, e * 0.7, 0.4), 0.15, "kraken_dark", 8, 5)
		k.prism([(0.0, 0.18), (0.5, 0.5), (0.52, 0.08), (0.72, -0.3), (0.3, -0.3), (0, -0.14)], -0.05, 0.05, "kraken_coral", axis="Y", M=F @ Matrix.Translation((0.05, e * 0.8, -0.12)) @ Matrix.Rotation(e * 0.6, 4, "Z"))
	for prof, y in (([(1.0, 0.16), (1.9, 0.85), (1.72, 0.05), (1.9, -0.75), (1.0, -0.16)], 0.07), ([(-0.2, 0.8), (0.1, 1.42), (0.42, 1.12), (0.78, 1.22), (0.95, 0.55)], 0.06)):
		k.prism(prof, -y, y, "kraken_coral", axis="Y", M=F)
	finger(k, [F @ V(-0.4, 0, 0.8), F @ V(-0.5, 0, 1.7), F @ V(-1.0, 0, 2.15), F @ V(-1.5, 0, 1.9), F @ V(-1.62, 0, 1.6)], 0.13, 0.07, "kraken_skin", 7, 2)
	lamp(s, tuple(F @ V(-1.62, 0, 1.68)), 0.5, "kraken_coral")


# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((92, 142, 148), (138, 186, 184), 0.7), b=sol((78, 128, 138), (122, 172, 174), 0.7), c=sol((106, 154, 154), (152, 196, 188), 0.7), beam=sol((222, 92, 86), (250, 144, 118), 0.8),
	trim=sol((248, 208, 180), (255, 238, 218), 0.6), stone=("stone", dict(c0=(58, 98, 122), c1=(104, 148, 162), mortar=(150, 200, 192), scale=0.55)), block=sol((70, 108, 130), (118, 158, 170), 0.8), rock=sol((52, 86, 110), (96, 134, 152), 0.8))
LINE_ROPE, SWING = "kraken_kelp", ("rope", "kraken_skin")


def top(s):
	"""An arm out of the pier, a light in its coil."""
	k = s.k
	k.lathe([(0.8, 0), (0.76, 0.16), (0.5, 0.3)], 12, "kraken_rock")
	arm(k, [V(0.1, 0, 0.1), V(0.42, 0, 0.7), V(0.62, 0, 1.4), V(0.35, 0, 2.15), V(-0.25, 0, 2.3), V(-0.6, 0, 1.9), V(-0.42, 0, 1.55)], 0.32, 0.1, 10, 2, (0, -1, 0))
	ball(s.part("Glow"), (0.02, 0, 1.55), 0.36, "r_glow", 14, 9)
	arm(k, [V(-0.3, -0.1, 0.1), V(-0.62, -0.1, 0.5), V(-0.68, -0.1, 0.95), V(-0.42, -0.1, 1.05), V(-0.36, -0.1, 0.82)], 0.2, 0.08, 8, 2, (0, 1, 0))


def hanging(s, x, z, i):
	k = s.k
	face = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(math.pi / 4 * (-1) ** i, 4, "Z")
	if i % 2:
		k.tube([(x, 0, z), (x, 0, z - 0.2)], 0.05, "kraken_kelp", 5)
		lamp(s, (x, 0, z - 0.14), 0.46, "kraken_coral")
	else:
		for a in (0, math.pi):		# a shell from either side
			scallop(k, face @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, 0.02, 0)) @ Matrix.Rotation(math.pi, 4, "Y"), 0.86, ribs=5, deep=0.14, spread=0.8)


def emblem(s, M):
	"""The kraken, from the front."""
	k, g = s.k, s.part("Glow")
	R = M @ Matrix.Diagonal((1, 0.45, 1, 1))
	k.lathe([(0, -0.35), (0.4, -0.25), (0.56, 0.1), (0.48, 0.42), (0.52, 0.75), (0.34, 1.05), (0, 1.18)], 16, "kraken_skin", M=R)
	for e in (-1, 1):
		ball(g, (e * 0.27, -0.5, 0.18), 0.17, "r_glow", 11, 7, 1.0, R)
		ball(k, (e * 0.27, -0.66, 0.18), 0.07, "kraken_dark", 7, 5, 1.7, R)
		k.tube([M @ V(e * 0.06, -0.32, 0.3), M @ V(e * 0.46, -0.28, 0.46)], [0.05, 0.07], "kraken_deep", 7)
		for pts in ([V(e * 0.3, -0.1, -0.1), V(e * 0.75, -0.14, -0.1), V(e * 1.02, -0.14, 0.25), V(e * 0.86, -0.14, 0.56), V(e * 0.68, -0.14, 0.4)], [V(e * 0.12, -0.12, -0.2), V(e * 0.3, -0.16, -0.65), V(e * 0.62, -0.16, -0.95), V(e * 0.92, -0.16, -0.72), V(e * 0.74, -0.16, -0.56)]):
			finger(k, [M @ p for p in pts], 0.17, 0.07, "kraken_skin", 8, 3, "kraken_pale", M.to_3x3() @ V(0, -e if pts[0].z > -0.15 else -e, 0))
