"""Tier 30: Aurora and her PALACE OF LIGHTS. Down here the northern lights are not in the sky: they are kept, like silk, by
a rooster who wears them. Night blue, pearl and silver, and through all of it one ribbon in four colours: green,
turquoise, violet, rose."""
import math

import numpy as np

import bird_common as bc
from bird_common import Part, SIDES, const_w, mix, rgb, smoothstep
from race_chickens import RaceChicken, dress
from race_courses import TAU, V, along, ring, sign, smooth, sol, spike, torus
from race_courses2 import X90, ball
from mathutils import Matrix, Vector
from race_w2.kraken import along_w, band, fade, fine, hull, neck_band, sash, tendril, tube

Tr, Rot = Matrix.Translation, Matrix.Rotation

PAINTS = {
	"aurora_green": sol((66, 214, 132), (150, 255, 178), 0.4), "aurora_turq": sol((34, 186, 200), (110, 240, 232), 0.4),
	"aurora_violet": sol((112, 82, 220), (166, 138, 252), 0.4), "aurora_rose": sol((226, 88, 176), (255, 152, 212), 0.4),
	"aurora_pearl": sol((214, 220, 246), (252, 252, 255), 0.5), "aurora_silver": sol((158, 172, 214), (226, 234, 252), 0.6),
	"aurora_ice": sol((126, 164, 232), (194, 220, 252), 0.5), "aurora_night": sol((30, 34, 92), (58, 64, 142), 0.5),
	"aurora_night2": sol((44, 52, 124), (80, 94, 180), 0.5), "aurora_gold": sol((236, 196, 116), (255, 232, 172), 0.6),
	"aurora_mirror": sol((66, 104, 196), (124, 166, 232), 0.3), "aurora_snow": sol((222, 230, 250), (255, 255, 255), 0.4),
	"aurora_tower": fade((0, (62, 70, 152)), (4, (104, 134, 216)), (8.5, (170, 200, 246)), (13.5, (238, 244, 255))),
	"aurora_spire": fade((11, (56, 58, 150)), (15, (78, 110, 210)), (18, (120, 226, 232))),
}
LIGHTS = ("aurora_green", "aurora_turq", "aurora_violet", "aurora_rose")

THEME = dict(
	rooster="Aurora", chicken="Aurora", size=2.25, boost="LIGHT SPEED!",
	hits=dict(bale="NOT YOUR THRONE!", hurdle="RIBBON CUT!", mud="MIRROR, MIRROR!", roller="LIGHTS OUT!"),
	sign="PALACE OF LIGHTS", signColor=(214, 255, 240),
	track=("Marble", ((74, 82, 152), (66, 74, 142))), infield=("Glacier", (146, 158, 222)), glow=(120, 255, 206), tint=(120, 130, 220))
BRIGHT = True
FACE = (1.04, 0.2, -0.02)

GREEN, TURQ, VIOLET, ROSE, FROST = rgb(70, 236, 140), rgb(44, 208, 220), rgb(132, 96, 240), rgb(250, 104, 190), rgb(236, 246, 255)
MID = rgb(24, 30, 92)


class Bird(RaceChicken):
	"""Aurora: goes to bed when the sky does, and wears it."""
	VARIANTS = ["Aurora"]
	TARGET_TRIS = 6400
	TRIS = (2000, 8000)
	LO = (-0.8, -1.7, -0.03)
	HI = (0.8, 0.85, 2.6)
	IRIS = rgb(120, 255, 214)
	DROP = ("comb", "wattle", "tail", "wingL", "wingR")
	PAL = dict(base=rgb(48, 66, 160), light=rgb(120, 160, 236), deep=rgb(24, 30, 92), neck=rgb(214, 232, 255), edge=rgb(30, 40, 116),
		tail=MID, leg=rgb(168, 200, 240), beak=rgb(255, 212, 128), comb=FROST)
	# degrees sideways, length, height, half its width, colour
	TAIL = ((0, 1.0, 1.16, 0.16, TURQ), (-27, 0.98, 1.0, 0.145, GREEN), (27, 0.98, 1.0, 0.145, VIOLET), (-56, 0.6, 0.6, 0.135, TURQ), (56, 0.6, 0.6, 0.135, ROSE))

	def ribbon(self, out, pts, half, across, bones, colour, thick=0.026, k=0.015, per=4):
		p, h = fine(pts, half, per)
		a = np.array(across, float)
		a = np.tile(a, (len(p), 1)) if a.ndim == 1 else np.stack([np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(a)), a[:, i]) for i in range(3)], 1)
		name = "ribbon%d" % len(self.ribbons)
		out.append(Part("ribbon", sash(p, a, h, thick), k, along_w(p, *bones) if isinstance(bones, tuple) else bones, name, tau=0.01))
		self.ribbons.append((p[0], np.linalg.norm(p - p[0], axis=1).max(), colour))

	def extras(self):
		out, self.ribbons = [], []
		head = const_w(Head=1)
		# The tail: five wide ribbons that rise, bow, and lift again at the end
		for az, L, H, hw, colour in self.TAIL:
			a = math.radians(az)
			h, s = np.array((math.sin(a), -math.cos(a), 0)), np.array((math.cos(a), math.sin(a), 0))
			p0 = np.array((math.sin(a) * 0.16, -0.36 + 0.03 * abs(math.sin(a)), 1.12))
			pts = [p0 + h * L * d + np.array((0, 0, H * u)) + s * w for d, u, w in ((0, 0, 0), (0.12, 0.42, 0.0), (0.34, 0.83, 0.03), (0.62, 0.9, 0.0), (0.84, 0.74, -0.03), (1.06, 0.84, 0.0), (1.2, 1.02, 0.02))]
			tip = 0.3 if az else 0.35
			self.ribbon(out, pts, [hw * q for q in (0.5, 0.75, 1.0, 1.08, 1.05, 0.9, tip)], s + np.array((0, 0, -0.32 * math.sin(a))), ("Tail1", "Tail1", "Tail2", "Tail2"), colour)
		out.append(Part("rump", tendril(np.array(((0, -0.34, 1.06), (0, -0.46, 1.24))), np.array((0.17, 0.1))), 0.07, const_w(Hips=0.4, Tail1=0.6), "body"))
		# The wings: two broad ribbons a side, streaming from the shoulder
		for s, sx in SIDES.items():
			w = const_w(**{f"Wing{s}_Upper": 0.3, f"Wing{s}_Lower": 0.25, "Chest": 0.45})
			for pts, half, colour in (
					([(0.345, 0.14, 1.11), (0.385, -0.04, 1.205), (0.47, -0.3, 1.25), (0.53, -0.56, 1.13), (0.58, -0.82, 1.13), (0.61, -1.04, 1.27)], [0.075, 0.125, 0.15, 0.145, 0.12, 0.03], GREEN if sx < 0 else ROSE),
					([(0.365, 0.13, 0.925), (0.4, -0.05, 0.905), (0.46, -0.3, 0.93), (0.51, -0.53, 0.84), (0.55, -0.76, 0.81), (0.58, -0.96, 0.92)], [0.07, 0.115, 0.135, 0.13, 0.105, 0.028], TURQ if sx < 0 else VIOLET)):
				# Each hangs on a pin that sticks straight out. Without it ribbon and flank are one island of the texture, lie on
				# top of each other there, and their colours come out in tatters.
				self.ribbon(out, [(sx * x, y, z) for x, y, z in pts], half, (sx * -0.12, 0, 1), w, colour, 0.026, 0.0)
				x, y, z = pts[0]
				out.append(Part("pin", tendril(np.array(((sx * 0.16, y - 0.05, z), (sx * (x - 0.065), y - 0.05, z))), np.array((0.085, 0.07))), 0.0, const_w(Chest=0.8, **{f"Wing{s}_Upper": 0.2}), "body", tau=0.006))
		# The crown: a silver band and five long crystals of ice
		c = np.array((0, 0.37, 1.7))

		def ringband(P):
			q = P - c
			r = np.hypot(q[:, 0] / 0.122, q[:, 1] / 0.142)
			return bc.smax(np.abs((r - 1) * 0.13) - 0.022, np.abs(q[:, 2] + 0.12 * q[:, 1]) - 0.04, 0.012)
		out.append(Part("cap", lambda P: bc.sd_ellipsoid(P, (0, 0.38, 1.68), (0.12, 0.14, 0.08)), 0.03, head, "head"))
		out.append(Part("band", ringband, 0.0, head, "silver", tau=0.006))
		for a, L, r, lean in ((0, 0.4, 0.056, 0.12), (52, 0.33, 0.05, 0.32), (-52, 0.33, 0.05, 0.32), (118, 0.27, 0.046, 0.42), (-118, 0.27, 0.046, 0.42)):
			a = math.radians(a)
			d = np.array((math.sin(a), math.cos(a), 0))
			b = c + d * (0.12, 0.138, 0) + (0, 0, 0.015)
			top = b + (d * lean + (0, 0, 1)) * L
			mid = b + (top - b) * 0.42
			out.append(Part("crystal", (lambda b, m, t, r: lambda P: np.minimum(bc.sd_roundcone(P, b, m, r * 0.72, r), bc.sd_roundcone(P, m, t, r, 0.008)))(tuple(b), tuple(mid), tuple(top), r), 0.004, head, "crystal", tau=0.006))
		# One great drop of ice at the throat, in a silver setting
		b = const_w(Chest=0.75, Neck=0.25)
		o = np.array((0, 0.475, 1.0))
		out.append(Part("setting", lambda P: bc.sd_ellipsoid(P, tuple(o + (0, -0.02, 0.005)), (0.092, 0.05, 0.115)), 0.0, b, "silver", tau=0.006))
		out.append(Part("drop", lambda P: bc.smin(bc.sd_sphere(P, tuple(o + (0, 0.02, -0.02)), 0.062), bc.sd_roundcone(P, tuple(o + (0, 0.02, 0.0)), tuple(o + (0, 0.0, 0.095)), 0.05, 0.012), 0.02), 0.0, b, "drop", tau=0.005))
		return out

	def shade(self, col, region, P, N, fp):
		x, y, z = P.T
		lit = smoothstep(-0.6, 0.8, N[:, 2])
		body = np.isin(region, ["body", "drum", "neck", "head"])
		# Frost on the head and breast, midnight at the rump, one long sweep between them
		t = np.clip((0.56 - y) / 0.9 - 0.62 * np.clip(z - 1.1, 0, 1) * (y > -0.05), 0, 1)
		c = mix(mix(mix(FROST, rgb(150, 196, 250), smoothstep(0.02, 0.3, t)), rgb(62, 92, 200), smoothstep(0.25, 0.6, t)), MID, smoothstep(0.55, 0.95, t))
		c = mix(c, rgb(96, 128, 226), 0.35 * smoothstep(0.85, 0.6, z) * smoothstep(0.2, -0.1, y))
		c = c * (0.88 + 0.14 * lit)[:, None]
		col = np.where(body[:, None], c, col)
		for i, (p0, L, colour) in enumerate(self.ribbons):
			m = region == "ribbon%d" % i
			if m.any():
				t = np.linalg.norm(P[m] - p0, axis=1) / L
				start = rgb(44, 60, 160) if i < len(self.TAIL) else rgb(110, 160, 240)
				r = mix(mix(start, colour, smoothstep(0.08, 0.42, t)), mix(colour, FROST, 0.62), smoothstep(0.68, 1.0, t))
				col[m] = r * (0.9 + 0.1 * lit[m])[:, None]
		ice = mix(rgb(96, 226, 236), rgb(244, 252, 255), smoothstep(1.72, 1.98, z))
		col = np.where((region == "crystal")[:, None], ice, col)
		col = dress(col, region, N, {"silver": (rgb(150, 164, 206), rgb(244, 248, 255)), "drop": (rgb(40, 210, 190), rgb(190, 255, 232))})
		q = P - (0, 0.37, 1.7)		# the crown's band, by where it lies: a clean ring of pale gold
		on = np.isin(region, ["head", "silver", "crystal"]) * (np.hypot(q[:, 0] / 0.122, q[:, 1] / 0.142) > 0.9) * smoothstep(0.038, 0.03, np.abs(q[:, 2] - 0.012 + 0.04 * q[:, 1]))
		col = mix(col, mix(rgb(226, 170, 84), rgb(255, 234, 164), lit), on)
		return mix(col, mix(rgb(160, 174, 214), rgb(244, 248, 255), lit), neck_band(P, region, 1.17, 0.024))


# ---------------------------------------------------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------------------------------------------------
def lights(k, pts, across, half, keys=LIGHTS, t=0.05, per=4, back=None):
	"""The ribbon: a curtain through a few points, in as many broad stripes as it has colours, the first at its lower edge.
	across: which way it is wide (one, or one for each point), half: half its width at each. back: one paint for its back,
	which saves triangles."""
	n, m = len(pts), len(keys)
	p, h = smooth(pts, half if isinstance(half, (list, tuple)) else [half] * n, per)
	ax = [Vector(a) for a in across] if isinstance(across[0], (list, tuple, Vector)) else [Vector(across)] * n
	us, rings = [2 * i / m - 1 for i in range(m + 1)], []
	for i, c in enumerate(p):
		d = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
		j = min(i // per, n - 2)
		a = ax[j].lerp(ax[j + 1], i / per - j)
		a = (a - d * a.dot(d)).normalized()
		w = d.cross(a) * t
		rings.append([c + a * h[i] * u + w for u in us] + [c + a * h[i] * u - w for u in ((1, -1) if back else reversed(us))])
	hull(k, rings, lambda i, j: (keys[min(j, m - 1)] if j <= m else back) if back else keys[j if j < m else m - 1 if j == m else 2 * m - j if j <= 2 * m else 0])


def spiral(at, r, z0, z1, turns, a0=0.0, n=None, r1=None):
	"""Points round a tower, from its foot up."""
	n = n or int(turns * 7) + 1
	r1 = r if r1 is None else r1
	return [V(*at) + V(math.cos(a0 + TAU * turns * i / n) * (r + (r1 - r) * i / n), math.sin(a0 + TAU * turns * i / n) * (r + (r1 - r) * i / n), z0 + (z1 - z0) * i / n) for i in range(n + 1)]


def window(s, M, w, h):
	"""A tall pointed window, lit, in M's XZ plane, its sill at the origin."""
	shape = [(-1, 0), (1, 0), (1, 0.55), (0.62, 0.8), (0, 1.0), (-0.62, 0.8), (-1, 0.55)]
	s.k.prism([(x * w * 1.36, z * h * 1.1 - 0.06 * h) for x, z in shape], -0.06, 0.25, "aurora_silver", axis="Y", M=M)
	s.part("Glow").prism([(x * w, z * h) for x, z in shape], -0.12, 0.1, "r_glow", axis="Y", M=M)


def tower(s, at, r, h, roof, sides=10, key="aurora_tower", spire="aurora_spire", neck=0.8):
	"""Slender: a foot, a shaft, a gallery that opens like a flower, a roof like a drop drawn upwards."""
	k = s.k
	k.lathe([(r * 1.45, 0), (r * 1.3, r * 0.5), (r, r * 1.1), (r * neck, h - r * 1.5), (r * 0.98, h - r * 0.5), (r * 1.34, h)], sides, key, at=at)
	k.lathe([(r * 1.34, 0), (r * 1.46, r * 0.12), (r * 1.4, r * 0.34), (r * 1.1, r * 0.36)], sides, "aurora_silver", at=(at[0], at[1], at[2] + h - 0.01))
	k.lathe([(r * 1.16, 0), (r * 1.02, roof * 0.14), (r * 0.56, roof * 0.42), (r * 0.2, roof * 0.74), (0, roof)], sides, spire, at=(at[0], at[1], at[2] + h + r * 0.33))
	return at[2] + h + r * 0.33 + roof


def globe(s, at, r, cup="aurora_silver", leaves=0):
	"""A light in a cup, standing on `at`."""
	x, y, z = at
	s.k.lathe([(r * 0.3, 0), (r * 0.42, r * 0.12), (r * 0.8, r * 0.34), (r * 0.86, r * 0.52), (r * 0.4, r * 0.4)], 10, cup, at=at)
	ball(s.part("Glow"), (x, y, z + r * 1.12), r * 0.86, "r_glow", 12, 7)
	for i in range(leaves):
		a = TAU * i / leaves - math.pi / 2 + (0.5 if leaves > 3 else 0)
		d = V(math.cos(a), math.sin(a), 0)
		band(s.k, [V(x, y, z + r * 0.1) + d * r * 0.5, V(x, y, z + r * 0.8) + d * r * 1.12, V(x, y, z + r * 1.7) + d * r * 1.08, V(x, y, z + r * 2.4) + d * r * 0.78], (-d.y, d.x, 0), [r * 0.3, r * 0.4, r * 0.28, 0.02], 0.03, "aurora_pearl", 2)


def crown(k, M, q, keys=("aurora_ice", "aurora_pearl", "aurora_ice"), g=None):
	"""Five long crystals in a fan, on M's origin, the middle one 2.6 q high."""
	for i in (-2, 2, -1, 1, 0):
		a = i * 0.36
		h = (2.6, 2.1, 1.5)[abs(i)] * q
		kit, key = (g, "r_glow") if g is not None and i == 0 else (k, keys[abs(i)])
		kit.lathe([(0.2 * q, 0), (0.36 * q, h * 0.42), (0.26 * q, h * 0.66), (0, h)], 6, key, M=M @ Tr((i * 0.42 * q, 0.03 * abs(i), 0)) @ Rot(a, 4, "Y") @ Matrix.Diagonal((1, 0.7, 1, 1)), rot=0.0)
	k.lathe([(1.05 * q, -0.12 * q), (1.18 * q, 0.02 * q), (1.18 * q, 0.26 * q), (1.0 * q, 0.34 * q)], 12, "aurora_silver", M=M @ Matrix.Diagonal((1, 0.5, 1, 1)))


# ---------------------------------------------------------------------------------------------------------------------
# The course
# ---------------------------------------------------------------------------------------------------------------------
def hurdle(s):
	k = s.k
	for e in (-1, 1):
		k.lathe([(0.52, 0), (0.46, 0.16), (0.24, 0.4), (0.18, 1.1), (0.26, 1.42)], 10, "aurora_night2", at=(e * 2.08, 0, 0))
		globe(s, (e * 2.08, 0, 1.4), 0.34)
	k.tube([V(-2.1, 0, 1.3), V(-1, 0, 1.44), V(0, 0, 1.48), V(1, 0, 1.44), V(2.1, 0, 1.3)], [0.13, 0.17, 0.18, 0.17, 0.13], "aurora_pearl", 8)
	lights(k, [V(-2.0, -0.05, 1.0), V(-1.35, -0.2, 0.72), V(-0.65, 0.05, 0.86), V(0, -0.2, 0.7), V(0.65, 0.05, 0.86), V(1.35, -0.2, 0.72), V(2.0, -0.05, 1.0)], (0, 0.1, 1), [0.2, 0.36, 0.4, 0.42, 0.4, 0.36, 0.2], per=3)


def bale(s):
	"""Her throne. She never sits on it: she is a chicken, she perches."""
	k, g = s.k, s.part("Glow")
	for r, z in ((2.15, 0.0), (1.8, 0.3)):
		k.lathe([(r, 0), (r, 0.22), (r - 0.12, 0.32)], 8, "aurora_silver" if z else "aurora_night2", at=(0, 0.1, z), rot=math.pi / 8)
	back = [(-1.12, 0), (1.12, 0), (1.3, 1.6), (1.12, 2.5), (0.62, 3.2), (0, 4.0), (-0.62, 3.2), (-1.12, 2.5), (-1.3, 1.6)]
	M = Tr((0, 0.72, 0.6)) @ Rot(-0.06, 4, "X")
	k.prism(back, 0.0, 0.42, "aurora_pearl", axis="Y", bevel=0.08, M=M)
	for i, key in enumerate(LIGHTS):		# the lights, let into the back of it
		x0, x1 = -0.92 + 0.46 * i, -0.92 + 0.46 * (i + 1)
		top_ = lambda x: 3.42 - 1.05 * abs(x) - 0.42 * max(0, abs(x) - 0.6)
		k.prism([(x0, 0.9), (x1, 0.9), (x1, top_(x1)), (x0, top_(x0))], -0.07, 0.02, key, axis="Y", M=M)
	k.box((2.1, 1.5, 0.72), (0, 0.0, 0.96), "aurora_night2", 0.1)
	k.box((1.9, 1.4, 0.22), (0, -0.04, 1.42), "aurora_violet", 0.1)
	for e in (-1, 1):
		k.lathe([(0.34, 0), (0.24, 0.3), (0.2, 1.0), (0.32, 1.3)], 9, "aurora_pearl", at=(e * 1.36, -0.55, 0.6))
		k.tube([V(e * 1.36, -0.6, 1.9), V(e * 1.38, 0.9, 1.98)], 0.17, "aurora_silver", 7)
		globe(s, (e * 1.36, -0.55, 1.98), 0.36)
		tower(s, (e * 1.66, 0.95, 0.3), 0.36, 2.25, 1.55, 8, "aurora_ice", "aurora_night2")
	ball(g, M @ V(0, 0.2, 4.02), 0.2, "r_glow", 9, 6)


def mud(s):
	"""A mirror of ice. It shows you yourself, sitting down."""
	k, g = s.k, s.part("Glow")
	rim = lambda r, z: ring(28, r, z, 0.045, 1.3, sy=1.27)
	k.loft([rim(2.32, 0.0), rim(2.26, 0.2), rim(2.06, 0.3), rim(1.9, 0.12)], "aurora_silver", caps=False)
	k.loft([rim(1.98, 0.02), rim(1.96, 0.12)], "aurora_mirror")
	g.loft([rim(1.94, 0.1), rim(1.92, 0.17), rim(1.8, 0.17), rim(1.78, 0.1)], "r_glow", caps=False)
	for i, key in enumerate(LIGHTS):		# what is overhead, upside down
		o = 0.44 * i - 0.95
		pts = [(-1.35 + 0.45 * j, o + 0.42 * math.sin(j * 0.95 + 0.3) + 0.12 * j) for j in range(7)]
		f = [0.03, 0.75, 1, 1, 1, 0.75, 0.03]
		k.loft([[V(x, y - 0.2 * q, 0.14 + 0.004 * i), V(x, y + 0.24 * q, 0.14 + 0.004 * i), V(x, y + 0.24 * q, 0.1), V(x, y - 0.2 * q, 0.1)] for (x, y), q in zip(pts, f)], key)
	for x, y, h, a in ((-1.95, 1.75, 0.55, -0.5), (1.9, -1.85, 0.5, 0.5)):
		spike(k, (x, y, 0.0), (a, 0.1, 1), h, 0.26, "aurora_ice", 6)


def boost(s):
	"""A piece of the lights themselves, set in ice."""
	k, g = s.k, s.part("Glow")
	k.lathe([(0, 0.1), (0.4, 0.95), (0.46, 1.5), (0.27, 2.15), (0, 2.75)], 6, "aurora_pearl")
	pts = spiral((0, 0, 0), 0.34, 0.45, 2.35, 1.6, -2.2, 12)
	pts = [V(p.x * q, p.y * q, p.z) for p, q in zip(pts, (1.0, 1.35, 1.6, 1.7, 1.75, 1.78, 1.78, 1.74, 1.68, 1.6, 1.45, 1.2, 0.9))]
	lights(k, pts, (0, 0, 1), [0.05, 0.16, 0.25, 0.29, 0.3, 0.3, 0.3, 0.3, 0.29, 0.27, 0.23, 0.15, 0.04], t=0.03, per=2)
	torus(g, Tr((0, 0, 1.38)) @ Rot(0.42, 4, "Y"), 0.86, 0.06, "r_glow", 22, 5)


def roller(s):
	"""A globe with all four lights wound into it."""
	k, g = s.k, s.part("Glow")
	C = Tr((0, 0, 1.9)) @ X90
	n, rows = 24, []
	for i in range(11):
		lat = math.radians(14 + 152 * i / 10)
		twist = 0.9 * math.cos(lat)
		rows.append([C @ V(math.cos(TAU * j / n + twist) * math.sin(lat) * 1.84, math.sin(TAU * j / n + twist) * math.sin(lat) * 1.84, -math.cos(lat) * 1.84) for j in range(n)])
	hull(k, rows, lambda i, j: "aurora_pearl" if j % 6 < 3 else LIGHTS[j // 6])
	for e in (-1, 1):
		F = C @ (Matrix.Identity(4) if e > 0 else Rot(math.pi, 4, "X")) @ Tr((0, 0, 1.76))
		k.lathe([(0.56, -0.06), (0.6, 0.05), (0.44, 0.14)], 14, "aurora_silver", M=F)
		g.lathe([(0.4, 0.1), (0.3, 0.24), (0, 0.3)], 12, "r_glow", M=F)
		torus(g, C @ Tr((0, 0, e * 0.72)), 1.72, 0.07, "r_glow", 24, 4)


def rail(s):
	k, g = s.k, s.part("Glow")
	k.lathe([(0.56, 0), (0.48, 0.24), (0.24, 0.6), (0.2, 1.7), (0.34, 2.2)], 10, "aurora_night2", at=(-4, 0, 0))
	k.lathe([(0.34, 0), (0.42, 0.06), (0.38, 0.16)], 10, "aurora_silver", at=(-4, 0, 2.18))
	globe(s, (-4, 0, 2.3), 0.42)
	k.tube([V(-4, 0, 0.5), V(4, 0, 0.5)], 0.11, "aurora_silver", 7)
	n = 8		# the ribbon, from one post to the next
	pts = [V(-4 + 8 * i / n, 0.22 * math.sin(TAU * i / n * 2), 1.5 + 0.2 * math.sin(TAU * i / n)) for i in range(n + 1)]
	lights(k, pts, (0, 0, 1), [0.3, 0.44, 0.52, 0.5, 0.46, 0.5, 0.52, 0.44, 0.3], t=0.045, per=3)


def arch(s):
	k, g = s.k, s.part("Glow")
	for e in (-1, 1):
		tower(s, (e * 11.1, 0, 0), 1.3, 12.6, 4.6, 14)		# the great tower, and two that lean on it
		window(s, Tr((e * 11.0, -1.2, 5.3)), 0.52, 2.6)
		tower(s, (e * 13.35, 0.5, 0), 0.72, 8.2, 3.3, 9, spire="aurora_night2")
		tower(s, (e * 10.0, 1.1, 0), 0.5, 9.4, 2.6, 8, spire="aurora_night2")
		k.lathe([(0, 0), (0.5, 0.9), (0.62, 1.2), (0.62, 2.9)], 9, "aurora_pearl", at=(e * 12.4, -0.9, 6.1))		# an oriel
		k.lathe([(0.76, 0), (0.62, 0.25), (0.22, 1.2), (0, 2.1)], 9, "aurora_night2", at=(e * 12.4, -0.9, 9.0))
		globe(s, (e * 9.75, -1.75, 2.3), 0.62)
		k.lathe([(0.7, 0), (0.6, 0.3), (0.28, 0.7), (0.24, 1.9), (0.36, 2.35)], 10, "aurora_night2", at=(e * 9.75, -1.75, 0))
		# the ribbon climbs the great tower and goes over
	arc = [(-10.6, 12.3), (-8.4, 12.75), (-5.6, 13.25), (-2.8, 13.65), (0, 13.95), (2.8, 13.65), (5.6, 13.25), (8.4, 12.75), (10.6, 12.3)]
	band(k, [V(x, 0, z) for x, z in arc], (0, 1, 0), 0.7, 0.32, "aurora_pearl", 1)
	band(k, [V(x, 0, z + 0.36) for x, z in arc], (0, 1, 0), 0.5, 0.12, "aurora_silver", 1)
	crown(k, Tr((0, 0, 14.4)), 1.25, g=g)
	for e in (-1, 1):		# two curtains of light, one before the arch and one behind
		pts = [(1.6, -0.9, 15.4), (3.6, -1.5, 14.9), (5.8, -1.0, 15.3), (8.2, -1.7, 14.4), (10.4, -2.0, 12.6), (12.6, -1.75, 11.3), (13.4, 0.2, 10.0)]
		pts = pts + [(12.0, 2.1, 8.6), (9.6, 1.1, 7.3), (9.45, -0.9, 6.0), (11.2, -2.15, 4.9), (13.2, -1.6, 3.9), (15.0, -0.9, 3.4), (16.0, -0.3, 4.4)]
		turn = lambda q: q if e > 0 else q[::-1]		# so that the stripes are in front on either side
		half = [0.12, 0.7, 0.95, 1.0, 0.95, 0.8, 0.7, 0.62, 0.6, 0.6, 0.62, 0.62, 0.5, 0.08]
		keys = LIGHTS if e < 0 else LIGHTS[::-1]
		lights(k, turn([V(e * x, y, z) for x, y, z in pts]), (0, -0.12, 1), turn(half), keys, 0.06, 3, "aurora_violet")
		lights(k, turn([V(e * x, y, z) for x, y, z in ((2.2, 0.9, 15.7), (4.4, 1.3, 16.4), (6.8, 0.9, 16.2), (9.2, 1.4, 16.9), (11.6, 1.9, 16.3), (14.0, 1.5, 16.9), (15.6, 1.2, 17.3))]), (0, 0.1, 1), turn([0.08, 0.55, 0.75, 0.7, 0.72, 0.5, 0.06]), keys[::-1], 0.05, 3, "aurora_turq")
		k.tube([V(e * 4.6, -0.2, 13.2), V(e * 4.6, -0.7, 12.3)], 0.1, "aurora_silver", 6)
	sign(s, 11.0, key="aurora_night", frame="aurora_silver", y=-0.85)


def feather(k, root, ang, L, w, e, key, tip="aurora_pearl"):
	"""One great feather of a wing in the XZ plane: leaves at ang, bends back towards the tail."""
	pts, p = [], V(*root)
	for i in range(6):
		pts.append(p.copy())
		a = ang - 0.13 * i
		p = p + V(math.cos(a), e * (0.16 - 0.05 * i), math.sin(a)) * (L / 5)
	pp, hh = smooth(pts, [w * 0.6, w * 0.95, w, w * 0.92, w * 0.7, 0.05], 2)
	n = len(pp)
	rings = []
	for i, c in enumerate(pp):
		d = (pp[min(i + 1, n - 1)] - pp[max(i - 1, 0)]).normalized()
		a = V(0, 1, 0).cross(d).normalized()
		rings.append([c + a * hh[i] * u + V(0, o, 0) for u, o in ((-1, 0), (0, -0.13), (1, 0), (0, 0.13))])
	hull(k, rings, lambda i, j: tip if i >= n * 0.62 else key)


def decora(s):
	"""A swan of ice as big as a house, with the lights in her wings."""
	k, g = s.k, s.part("Glow")
	k.loft([ring(18, r, z, 0.05, 2, sy=0.86) for r, z in ((3.7, 0), (3.55, 0.35), (3.1, 0.55))], "aurora_night2")
	k.loft([ring(18, r, z, 0.05, 2, sy=0.86) for r, z in ((3.0, 0.5), (2.95, 0.72))], "aurora_mirror")
	g.loft([ring(18, r, z, 0.05, 2, sy=0.86) for r, z in ((3.2, 0.5), (3.18, 0.66), (3.0, 0.66), (2.98, 0.5))], "r_glow", caps=False)
	S = Tr((0.1, 0, 0.05)) @ Rot(0.32, 4, "Z") @ Matrix.Scale(0.93, 4)
	at = lambda *c: S @ V(*c)
	pts = [(2.75, 3.25), (2.1, 2.55), (1.1, 1.95), (-0.2, 1.75), (-1.3, 1.95), (-2.1, 2.6), (-2.5, 3.6), (-2.2, 4.7), (-1.65, 5.6), (-1.6, 6.5), (-2.05, 7.1), (-2.6, 7.05), (-2.95, 6.85)]
	rad = [0.12, 0.72, 1.12, 1.24, 1.14, 0.78, 0.5, 0.37, 0.32, 0.32, 0.4, 0.34, 0.2]
	p, r = smooth([V(x, 0, z) for x, z in pts], rad, 2)
	tube(k, [S @ q for q in p], r, "aurora_pearl", 12, S.to_3x3() @ V(0, 1, 0), 0.95)
	k.lathe([(0.21, 0), (0.17, 0.3), (0.04, 0.72)], 8, "aurora_gold", M=S @ along((-2.9, 0, 6.9), (-1, 0, -0.42)))
	for e in (-1, 1):
		ball(k, at(-2.4, e * 0.35, 7.18), 0.1, "aurora_night", 8, 5)
		for i, key in enumerate(("aurora_rose", "aurora_violet", "aurora_turq", "aurora_green")):		# the wings, held up
			root = (-0.35 + 0.42 * i, e * (1.1 - 0.13 * i), 2.35 - 0.05 * i)
			feather(_Moved(k, S), root, 1.62 - 0.3 * i, 6.1 - 0.62 * i, 0.86 - 0.05 * i, e, key)
	crown(k, S @ Tr((-1.95, 0, 7.42)) @ Rot(-0.15, 4, "Y") @ Rot(math.pi / 2, 4, "Z"), 0.3)
	for x, y, h, rr, a in ((-2.7, -1.5, 1.7, 0.42, -0.25), (2.6, -1.7, 2.3, 0.5, 0.25), (3.0, 0.9, 1.5, 0.4, 0.4)):
		spike(k, (x, y, 0.3), (a, -0.12, 1), h, rr, "aurora_ice", 6)


class _Moved:
	"""A kit whose new faces are moved by M: for shapes that are easier to draw in their own plane."""
	def __init__(self, k, M):
		self.k, self.M, self.mi = k, M, k.mi
		self.bm = self
		self.verts, self.faces = self, k.bm.faces

	def new(self, p):
		return self.k.bm.verts.new(self.M @ p)


def decorb(s):
	"""A light on a slender column, the ribbon wound about it."""
	k = s.k
	k.lathe([(1.3, 0), (1.2, 0.24), (0.7, 0.42), (0.3, 0.9), (0.22, 2.4), (0.38, 3.1)], 12, "aurora_tower")
	k.lathe([(0.38, 0), (0.52, 0.08), (0.46, 0.2)], 12, "aurora_silver", at=(0, 0, 3.08))
	globe(s, (0, 0, 3.24), 0.72, leaves=3)
	pts = spiral((0, 0, 0), 1.35, 0.75, 3.3, 1.3, -2.4, 10, 0.75)
	lights(k, pts, (0, 0, 1), [0.05, 0.3, 0.42, 0.46, 0.46, 0.44, 0.42, 0.38, 0.32, 0.22, 0.04], t=0.045, per=3)


# ---------------------------------------------------------------------------------------------------------------------
# The bridge
# ---------------------------------------------------------------------------------------------------------------------
MATERIALS = dict(a=sol((132, 156, 226), (184, 206, 250), 0.6), b=sol((150, 146, 230), (200, 196, 252), 0.6), c=sol((112, 142, 216), (164, 192, 246), 0.6), beam=sol((214, 220, 246), (252, 252, 255), 0.5),
	trim=sol((44, 186, 196), (120, 240, 226), 0.5), stone=("stone", dict(c0=(92, 104, 188), c1=(150, 168, 232), mortar=(206, 220, 252), scale=0.55)), block=sol((196, 206, 242), (246, 248, 255), 0.6), rock=sol((58, 66, 146), (104, 118, 204), 0.7))
LINE_ROPE, SWING = "aurora_silver", ("chain", "aurora_silver")


def top(s):
	"""A small tower of the palace with a light in it."""
	k = s.k
	k.lathe([(0.8, 0), (0.74, 0.2), (0.4, 0.44)], 10, "aurora_silver")
	globe(s, (0, 0, 0.42), 0.5)
	for i in range(3):
		a = TAU * i / 3 + 0.5
		d = V(math.cos(a), math.sin(a), 0)
		k.tube([d * 0.5 + V(0, 0, 0.3), d * 0.64 + V(0, 0, 0.95), d * 0.5 + V(0, 0, 1.6)], [0.09, 0.08, 0.09], "aurora_pearl", 6)
	k.lathe([(0.5, 0), (0.7, 0.06), (0.56, 0.26), (0.22, 0.78), (0, 1.25)], 10, "aurora_night2", at=(0, 0, 1.52))


def hanging(s, x, z, i):
	k = s.k
	if i % 2:
		k.lathe([(0.05, 0), (0.12, -0.2), (0.36, -0.42), (0.3, -0.5)], 9, "aurora_silver", at=(x, 0, z))
		ball(s.part("Glow"), (x, 0, z - 0.68), 0.29, "r_glow", 10, 6)
	else:
		k.lathe([(0, 0.02), (0.2, -0.3), (0.26, -0.56), (0, -1.2)], 6, ("aurora_turq", "aurora_violet", "aurora_rose", "aurora_green")[i // 2 % 4], at=(x, 0, z))
		k.lathe([(0.17, -0.1), (0.22, -0.2), (0.12, -0.02)], 8, "aurora_silver", at=(x, 0, z), caps=False)


def emblem(s, M):
	k, g = s.k, s.part("Glow")
	k.lathe([(1.08, -0.02), (1.14, 0.08), (0.98, 0.14)], 20, "aurora_night", M=M @ X90)
	torus(g, M @ Tr((0, -0.12, 0)) @ X90, 1.0, 0.05, "r_glow", 24, 4)
	crown(k, M @ Tr((0, -0.24, -0.28)), 0.4)
	lights(k, [M @ V(x, y, z) for x, y, z in ((-0.86, -0.2, -0.28), (-0.45, -0.34, -0.5), (0, -0.26, -0.42), (0.45, -0.34, -0.56), (0.86, -0.2, -0.3))], M.to_3x3() @ V(0, 0, 1), [0.04, 0.19, 0.22, 0.19, 0.04], t=0.03, per=3)
