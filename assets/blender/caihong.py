"""Farmerville Caihong generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/caihong.py --preview     # options in zone6_common.py and dino_common.py

Caihong juji, the "rainbow with a big crest", bigger than life: 5.4 studs long, 2.7 to the crown, hips at 1.74. After the
owner's three pictures (Caihong_juji art): a shiny blue head that passes to green down a shaggy ruff, an orange-gold shoulder
and upper arm, a charcoal body with a soft sheen, a bare pinkish-brown snout with a low crest in front of each eye, real wing
feathers on the arms, long feathers down thigh, shin and foot (four wings), and a leaf-shaped fan of a tail. The feathers that
make the outline are blades of geometry (caihong_feathers.py), the rest is painted; the second toe is held off the ground.

Clips (24 fps): Idle 72 (a bird's snapping looks), Walk 22, Run 13, Graze 96 (picks at something on the ground), Startle 33,
Flee 11, Struggle 24, Exhausted 72, Squint 48. Ground speed: Walk 2.30, Run 7.22, Flee 11.52 studs a second.
"""

import numba

import caihong_feathers as Fe
import gem_eyes
from compsognathus import Compsognathus
from dino_common import (BVHTree, MOUTH, PIECE, SIDES, TAU, Z, fbm, flat_cone, main, math, mix, noise3, np, rgb, smoothstep, smooth_path, spline, tube, two_legs, unit)

HEAD_AT, TILT = (2.1, 2.45), 8


def at(x, a, b):
	"""Head coordinates to studs."""
	t = math.radians(TILT)
	return (x, HEAD_AT[0] + a * math.cos(t) + b * math.sin(t), HEAD_AT[1] - a * math.sin(t) + b * math.cos(t))


@numba.njit(parallel=True, fastmath=True)
def winding(P, T):
	"""How often the closed skin of triangles T (n, 3, 3) winds round each point: 0 outside, 1 inside."""
	out = np.zeros(len(P))
	for i in numba.prange(len(P)):
		w = 0.0
		for t in T:
			a, b, c = t[0] - P[i], t[1] - P[i], t[2] - P[i]
			la, lb, lc = math.sqrt((a * a).sum()), math.sqrt((b * b).sum()), math.sqrt((c * c).sum())
			det = a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])
			w += math.atan2(det, la * lb * lc + (a * b).sum() * lc + (b * c).sum() * la + (c * a).sum() * lb)
		out[i] = w / TAU
	return out


class Caihong(Compsognathus):
	SPECIES = "Caihong"
	VARIANTS = ["RainbowBlack", "Violet", "Teal", "Rose"]
	SIZE = ((0.7, 1.25), (5.2, 5.7), (2.5, 2.85))
	# tail tip, tail, hips (5), belly, chest (7), neck, skull
	SPINE = [(-2.02, 2.11, 0.018, 0.018, 0.018), (-1.68, 2.015, 0.032, 0.034, 0.034), (-1.32, 1.945, 0.05, 0.054, 0.056),
		(-0.96, 1.86, 0.082, 0.09, 0.104), (-0.57, 1.825, 0.145, 0.15, 0.2), (-0.13, 1.85, 0.2, 0.176, 0.282),
		(0.33, 1.85, 0.217, 0.176, 0.297), (0.77, 1.855, 0.2, 0.174, 0.282), (1.14, 1.92, 0.15, 0.152, 0.222),
		(1.44, 2.06, 0.138, 0.14, 0.2), (1.67, 2.22, 0.125, 0.12, 0.178), (1.89, 2.37, 0.112, 0.104, 0.152), (2.11, 2.44, 0.1, 0.088, 0.118), (2.28, 2.435, 0.077, 0.066, 0.088)]
	HIND = dict(x=0.18, top=(-0.11, 1.74), knee=(0.44, 1.135), ankle=(-0.31, 0.59), ball=(-0.03, 0.077), ground=0.11, toe=0.18, soft=(0.1, 0.06, 0.045, 0.028))
	ARM = dict(top=(0.17, 0.94, 1.72), joint=(0.27, 0.74, 1.4), foot=(0.33, 1.16, 1.3), tip=(0.345, 1.5, 1.08), soft=0.045)
	HEAD_AT, TILT, HEAD_LONG = HEAD_AT, TILT, 0.82
	LIP = [(0.33, -0.066), (0.43, -0.068), (0.57, -0.058), (0.7, -0.06), (0.92, -0.068)]
	JAW_AT = (0.077, -0.06)
	MOUTH_DEPTH, MOUTH_INSET = (0.033, 0.02), 0.1
	NOSTRILS = (0.05, 0.715, 0.004, 0.027, 0.0125, 12)
	VOXEL = 0.013
	LO, HI = (-0.72, -2.4, -0.06), (0.72, 3.2, 3.0)
	TOE, HEEL, SOLE = 0.36, -0.18, 0.5
	SNOUT_Y, SNOUT_MAX = 2.68, 0.13
	LID = dict(open=27, low=-35, close=18, low_close=21, angry=10)  # the lids lie over the top and the bottom of the ball: an almond
	IRIS, PUPIL = 64, 24
	EYE = dict(r=0.056, sink=0.62, origin=at(0.02, 0.285, 0.036), aim=(1, 0.16, 0.1), gaze=(0.95, 0.31, 0.01))
	HEAD_LOOK = (0, 0.16, -0.02, 1.05)
	NECK = dict(at=(0, 1.56, 2.14), axis=(0, 0.6, 0.8), reach=0.38)
	KNEE_MIN, ANKLE_MIN = 58, 64  # as far as a bird's fold: the long toes need the room in the swing
	GAIT = two_legs(1.76, walk=(22, 0.6, 0.72, 0.1), run=(13, 0.36, 0.8, 0.18), flee=(11, 0.3, 0.9, 0.2), track=0.03)
	FACE_DETAIL = 0.3
	FOLD_X = 0.044
	SCALE = 0.0152
	EMBOSS = 0.46
	TRIS, MAX_TRIS = 5800, 16000  # most of the skin lies under feathers
	CLAW = rgb(46, 43, 44)
	# head, nape, ruff: the way the shimmer runs from the crown to the end of the ruff; fire: shoulder and upper arm; coat: the
	# body, wings, legs and tail, with a breath of sheen; bare: the skin of snout, fingers and toes; ring: round the eye
	COATS = {
		"RainbowBlack": dict(head=rgb(34, 104, 214), nape=rgb(18, 116, 176), ruff=rgb(18, 150, 66), edge=rgb(112, 178, 42), fire=[rgb(204, 66, 12), rgb(238, 140, 20)],
			coat=rgb(46, 45, 48), sheen=[rgb(48, 62, 104), rgb(72, 52, 92), rgb(38, 78, 78)], bare=rgb(158, 112, 96), skin=rgb(112, 62, 58), ring=rgb(168, 84, 70)),
		"Violet": dict(head=rgb(122, 66, 214), nape=rgb(74, 78, 216), ruff=rgb(26, 136, 196), edge=rgb(60, 190, 170), fire=[rgb(206, 58, 104), rgb(246, 146, 92)],
			coat=rgb(60, 46, 76), sheen=[rgb(88, 56, 132), rgb(52, 70, 134), rgb(112, 56, 104)], bare=rgb(156, 112, 118), skin=rgb(104, 64, 84), ring=rgb(124, 66, 92)),
		"Teal": dict(head=rgb(12, 156, 176), nape=rgb(14, 164, 124), ruff=rgb(74, 176, 56), edge=rgb(188, 196, 48), fire=[rgb(222, 140, 22), rgb(248, 208, 62)],
			coat=rgb(28, 62, 70), sheen=[rgb(24, 96, 100), rgb(30, 74, 116), rgb(42, 104, 78)], bare=rgb(160, 126, 98), skin=rgb(104, 76, 62), ring=rgb(134, 86, 54)),
		"Rose": dict(head=rgb(222, 48, 112), nape=rgb(196, 52, 160), ruff=rgb(128, 72, 204), edge=rgb(72, 112, 214), fire=[rgb(226, 104, 36), rgb(250, 190, 74)],
			coat=rgb(84, 44, 56), sheen=[rgb(128, 52, 78), rgb(104, 50, 104), rgb(134, 76, 60)], bare=rgb(178, 122, 108), skin=rgb(126, 68, 66), ring=rgb(146, 70, 68)),
	}
	for _c in COATS.values():
		_c.update(dark=rgb(30, 17, 17), lid=_c["ring"] * 0.92, rim=_c["ring"] * 0.8, iris=rgb(78, 42, 26), claw=CLAW, crest=_c["bare"], flesh=rgb(204, 112, 112))

	def shape(self):
		self.hind_leg((0.235, 0.132), 0.137, (0.1, 0.064), (0.064, 0.056), flat=0.62, k=0.18, lean=0.066)
		self.arm_parts((0.096, 0.063), (0.068, 0.046), k=0.1)
		self.toes("B", [(0, 0.36), (27, 0.3)], (0.05, 0.034), k=0.035, claw=(0.097, 0.0255))
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			self.add("heel" + s, lambda P, x=x: Z.sd_ellipsoid(P, (x, -0.318, 0.595), (0.054, 0.062, 0.078)), 0.06, w, "leg")
			self.add("rump" + s, flat_cone((sx * 0.088, -0.19, 1.73), (sx * 0.072, -0.72, 1.78), 0.176, 0.1, 0.75), 0.165, self.axis_w, "torso")
			self.add("breast" + s, lambda P, sx=sx: Z.sd_ellipsoid(P, (sx * 0.12, 0.94, 1.76), (0.077, 0.187, 0.154), Z.rot_x(-25)), 0.11, self.axis_w, "torso")
			self.hand(s)
			self.sickle(s)
		self.head("skull", (0, 0.21, 0.013), (0.114, 0.236, 0.108), k=0.088)
		self.head_cone("snout", (0, 0.36, 0.006), (0, 0.765, -0.024), 0.098, 0.054, k=0.077, squash=(0.8, 1.0))
		self.head("brow", (0.07, 0.32, 0.084), (0.034, 0.13, 0.022), k=0.06, rot=-8, pair=True)
		self.head("socket", (0.109, 0.283, 0.089), (0.027, 0.088, 0.018), k=0.026, rot=-6, pair=True)
		self.head("cheek", (0.055, 0.175, -0.044), (0.053, 0.143, 0.068), k=0.06, pair=True)
		self.head_cone("jaw", (0, 0.11, -0.092), (0, 0.752, -0.09), 0.048, 0.027, k=0.035, region="jaw", squash=(1.45, 1.0))
		# The crest: low, rounded, a little longer than high, on the edge of the snout just in front of the eye.
		self.head("crest", (0.05, 0.425, 0.098), (0.02, 0.056, 0.056), k=0.026, rot=16, pair=True)

	def hand(self, s):
		"""The palm and three long fingers side by side in its plane, a short first one on top, the second the longest. All of
		it is skin, so the hand has no seams; only the claws are pieces."""
		sx, w = SIDES[s], self.arm_w(s)
		a, b = (np.array(self.ARM[n]) * (sx, 1, 1) for n in ("foot", "tip"))
		along = unit(b - a)
		down = unit(np.array([0, 0, -1.0]) + along[2] * along)
		at = a + 0.3 * (b - a)
		self.add("palm" + s, lambda P: Z.sd_roundcone(P, a, at, 0.034, 0.036), 0.045, w, "arm")
		for i, (long, off, r) in enumerate(((0.13, 0.03, 0.02), (0.22, 0.0, 0.021), (0.18, -0.03, 0.019))):
			root = at - down * off + np.array([sx * 0.006 * (i - 1), 0, 0])
			spread = unit(along - down * off * 7)
			pts = [root + spread * long * t + down * 0.24 * long * t * t for t in (0, 0.4, 0.75, 1.0)]
			self.add(f"finger{s}{i}", tube(pts, (r * 1.1, r, r * 0.9, r * 0.8), 12), 0.016, w, "arm", 0.012)
			self.claw(f"clawF{s}{i}", pts[3], unit(pts[3] - pts[2]) + down * 0.2, 0.17, r * 0.95, f"LegF{s}_Hoof", droop=0.65, n=8)

	def sickle(self, s):
		"""The second toe, on the inside of the foot: held up off the ground, with its enlarged claw."""
		sx, x = SIDES[s], SIDES[s] * self.HIND["x"]
		pts = [(x - sx * 0.02, -0.03, 0.065), (x - sx * 0.056, 0.085, 0.11), (x - sx * 0.068, 0.17, 0.18)]
		self.add("toeup" + s, tube(pts, (0.044, 0.039, 0.033), 12), 0.03, self.leg_w("B" + s), "foot", 0.02)
		c = np.array(pts[-1])
		hook = smooth_path([c + (0, y, z) for y, z in ((-0.012, -0.002), (0.045, 0.018), (0.092, 0.002), (0.118, -0.04), (0.12, -0.086))], 8)
		self.spike("clawup" + s, hook, (0.022, 0.028, 0.028, 0.026, 0.022, 0.016, 0.009), f"LegB{s}_Hoof", self.horny(hook, "claw"), 9, flat=((1, 0, 0), 0.72))

	def horny(self, pts, colour):
		"""Paint of a smooth horn: darker at its root, paler towards the point."""
		p, q = np.asarray(pts[0], float), np.asarray(pts[-1], float)

		def paint(P, N, C):
			c = mix(np.tile(C[colour] * 0.75, (len(P), 1)), np.minimum(C[colour] * 1.3, 1), smoothstep(0.1, 0.95, Z.seg_t(P, p, q)))
			return c * (0.85 + 0.3 * smoothstep(-0.2, 0.9, N[:, 2]))[:, None]
		return paint

	def extras(self):
		"""Few, well separated teeth, the tongue, and the feathers."""
		up = lambda q: 0.024 * (1 - 0.3 * q)
		self.teeth(True, [0.3, 0.46, 0.61, 0.75, 0.87], up, 0.0066, inset=0.009, lean=0.25, n=5)
		self.teeth(False, [0.38, 0.54, 0.69, 0.82], 0.0155, 0.0055, inset=0.0165, lean=0.2, n=5)
		self.tongue(0.38, 0.66, 0.03)
		self.grow()

	def detail(self, P):
		"""Legs, feet and hands are thin as well: they keep more triangles than the trunk."""
		thin = np.maximum(smoothstep(1.5, 1.2, P[:, 2]), smoothstep(1.7, 1.55, P[:, 2]) * (P[:, 1] > 0.55))
		return np.minimum(super().detail(P), 1 - 0.6 * thin)

	def make_eye(self, sx):
		"""The corners of the eye lie along the skull, the front one a little lower."""
		e = super().make_eye(sx)
		u = self.UP + 0.1 * self.FWD
		e["u"] = unit(u - (u @ e["f"]) * e["f"])
		e["s"] = np.cross(e["f"], e["u"])
		return e

	def act(self, A, T, clip, t, f):
		super().act(A, T, clip, t, f)
		if clip == "Flee":
			self.arms(A, out=self.FLEE_OUT)
		elif clip == "Graze":  # the wings fold back as the breast goes down, clear of the ground
			self.arms(A, up=-30, fore=-60, out=14)
		elif clip == "Exhausted":
			self.arms(A, up=-30, fore=-30, out=14)

	FLEE_OUT = 5  # degrees the arms are held off the breast at full speed

	# -- feathers --
	NECK_AT, SKULL_AT = 7.9, 12.0  # stations: where the ruff ends on the shoulders and where it begins behind the skull

	def body_mesh(self):
		ob = super().body_mesh()
		self.raw = np.array([v.co[:] for v in ob.data.vertices]), [tuple(p.vertices) for p in ob.data.polygons if self.kind[p.vertices[0]] == Z.BODY]
		return ob

	def up_neck(self, P):
		"""0 at the end of the ruff, 1 at the back of the skull, more on the head; under 0 on the body."""
		s, _ = self.along(P)
		a, b = self.trunk.length(self.NECK_AT), self.trunk.length(self.SKULL_AT)
		return (s * self.trunk.L[-1] - a) / (b - a)

	def bareness(self, P, region):
		"""1 on naked skin: snout, lores, round the eye, fingers and toes."""
		a, b = self.head_ab(P)
		wob = fbm(P, 24, 3, 6) - 0.5
		face = np.isin(region, ["head", "jaw"]) & self.in_face(P)
		line = np.interp(b, [-0.13, -0.05, 0.02, 0.07, 0.11, 0.15], [0.29, 0.275, 0.33, 0.35, 0.345, 0.34])  # the edge of the feathers, by height
		out = smoothstep(-0.02, 0.02, a - line + 0.13 * wob) * face
		for e in self.eyes.values():
			out = np.maximum(out, smoothstep(1.62, 1.42, Fe._len(P - e["c"]) / e["r"] + 0.5 * wob) * face)
		wrist = np.abs(P * (1, 0, 0)) + P * (0, 1, 1)
		hand = smoothstep(0.75, 0.95, Z.seg_t(wrist, np.array(self.ARM["joint"]), np.array(self.ARM["foot"])) + 0.3 * wob) * np.isin(region, ["arm"])
		foot = np.maximum(smoothstep(0.17, 0.12, P[:, 2] + 0.1 * wob) * np.isin(region, ["leg", "foot"]), region == "foot")
		return np.maximum(out, np.maximum(hand, foot))

	def flow(self, P, N=None):
		"""The way the feathers point: backwards, falling off at the sides; down the limbs and back."""
		region = np.where(self.in_face(P) & (self.head_ab(P)[0] > 0), "head", "torso").astype(object)
		U, A, _ = self.lie(P, region)
		limb = U >= 40
		_, h = self.along(P)
		side = np.clip(np.abs(P[:, 0]) * 7, 0, 1)
		u = self.up_neck(P)
		D = -A + np.array([0, 0, -1.0]) * (side * (0.3 + 0.35 * smoothstep(-0.2, 0.3, u)))[:, None]
		arm = limb & (P[:, 1] > 0.6) & (P[:, 2] > 1.05) & (np.abs(P[:, 0]) > 0.13)
		D[limb] = A[limb] + np.array([0, -0.75, 0])
		D[arm] = A[arm] * 0.5 + np.array([0, -0.6, -0.5])
		return Fe.unit_rows(D)

	def grow(self):
		"""All the blades, as one piece of the mesh."""
		pl = self.plumes = Fe.Plumage(self.sdf)
		V, F = self.raw
		C = Fe.on_mesh(V, [t for f in F for t in ((f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1))], 70000)
		C = C[C[:, 0] >= 0]
		region = self.regions(C)
		bare, u = self.bareness(C, region), self.up_neck(C)
		a, _ = self.head_ab(C)
		_, h = self.along(C)
		limb = self.limbness(C, region)
		face = self.in_face(C) & np.isin(region, ["head", "jaw"])
		N = pl.grad(C)
		# 1. The coat: lances over neck, breast, back and thighs.
		neck = smoothstep(-0.05, 0.12, u) * (1 - limb)
		arm = (region == "arm") & (limb > 0.3)
		shin = np.isin(region, ["leg"]) & (C[:, 2] < 1.0)
		inner = np.isin(region, ["leg"]) & (N[:, 0] < -0.1) & (limb > 0.5)  # never seen: painted only
		tail = C[:, 1] < -0.62
		gap = 0.103 - 0.031 * neck - 0.02 * smoothstep(0.75, 1.05, u) - 0.033 * arm - 0.03 * shin
		ok = (bare < 0.2) & ~inner & (C[:, 1] > -0.95) & ((a < np.where(h > 0, 0.0, 0.1)) | ~face) & (C[:, 2] > 0.75) & ~((N[:, 2] < -0.75) & (u < 0.1))
		C, gap, u, neck, arm, shin, limb = (v[ok] for v in (C, gap, u, neck, arm, shin, limb))
		k = Fe.scatter(C, gap)
		C, gap, u, neck, arm, shin = (v[k].copy() for v in (C, gap, u, neck, arm, shin))
		C[C[:, 0] < 0.3 * gap, 0] = 0
		rnd = np.random.default_rng(8).random((len(C), 3))
		full = smoothstep(1.05, 0.25, u) * neck  # longer and looser towards the end of the ruff
		beard = smoothstep(0.1, -0.7, self.along(C)[1]) * neck * smoothstep(1.05, 0.8, u)  # the throat hangs shaggy
		L = (3.1 * gap * (1 - 0.3 * arm) + 0.07 * beard + neck * (0.03 + 0.27 * full)) * (0.85 + 0.35 * rnd[:, 0])
		W = 0.44 * gap * (1.0 - 0.12 * neck) * (0.9 + 0.25 * rnd[:, 1])
		flat = 1 - 0.75 * smoothstep(0.55, 0.9, u) * smoothstep(-0.2, 0.4, self.along(C)[1])  # sleek on the nape, so that none floats over the crown
		lift = flat[:, None] * np.stack([0.006 + 0.012 * rnd[:, 2] + 0.012 * neck, 0.026 + 0.03 * rnd[:, 2] + neck * (0.012 + smoothstep(1.0, 0.7, u) * 0.04 + 0.19 * full * (0.35 + rnd[:, 0]) + beard * (0.05 + 0.06 * rnd[:, 0])) - 0.012 * arm], 1)
		self.coats = len(C)
		pl.lay(C, self.flow, L, W, 0, lift, rnd=rnd[:, 0])
		# 2. The hem of the ruff: a last, longest layer with loose tips.
		n = 17
		q = np.radians(np.linspace(-90, 86, n) + np.random.default_rng(4).uniform(-3, 3, n))
		R = []
		for i, g in enumerate(q):
			s = self.NECK_AT + 0.75 + 0.5 * (i % 2) - 0.35 * math.sin(g)
			c = np.array(self.trunk.point(s))
			R.append(self.march(c, (math.cos(g), 0, math.sin(g)), 0.6))
		R = np.array(R)
		r = np.random.default_rng(9).random((n, 2))
		pl.lay(R, self.flow, (0.52 + 0.14 * r[:, 0]) * (0.86 + 0.14 * np.sin(q)), 0.041 + 0.008 * r[:, 1], 1, np.stack([np.full(n, 0.03), 0.2 + 0.1 * r[:, 1] + 0.06 * np.sin(q)], 1), Fe.LANCE, back=True)
		self.wings(pl)
		self.trousers(pl)
		self.fan(pl)
		pl.done()
		self.FEATHER = PIECE + len(self.pieces)
		self.pieces.append(dict(name="feathers", V=pl.V, F=pl.F, w={}, paint=None, uv=1.0, base=None))
		print(f"feathers: {len(pl.info)} drawn, {self.coats} of them in the coat, {sum(len(f) - 2 for f in pl.F)} triangles with their twins", flush=True)

	def wings(self, pl):
		"""Flight feathers from elbow to hand: the inner ones point back, the outer ones down, each lying on the next."""
		el, wr, tip = (np.array(self.ARM[k], float) for k in ("joint", "foot", "tip"))
		n = 17
		q = np.linspace(0, 1, n)
		out = np.array([1.0, 0, 0])
		pos = np.where((q < 0.55)[:, None], el + (wr - el) * (0.06 + 0.94 * q / 0.55)[:, None], wr + (tip - wr) * (0.5 * (q - 0.55) / 0.45)[:, None])
		g = np.radians(np.interp(q, [0, 0.4, 0.7, 1], [24, 44, 66, 92]))  # from straight back to straight down
		D = np.stack([0.17 - 0.1 * q, -np.cos(g), -np.sin(g)], 1)
		L = np.interp(q, [0, 0.3, 0.6, 0.85, 1], [0.56, 0.68, 0.9, 0.98, 0.84])
		S = np.cross(Fe.unit_rows(D), out)
		U = out + 0.2 * S
		R = pos + np.array([0.012, 0, -0.012])
		pl.flight(R, D, U, L, np.interp(q, [0, 0.5, 1], [0.062, 0.06, 0.05]), 2, bend=0.1, side_bend=-0.12, clear=0.035, seed=21)
		# Two rows of coverts over their roots, the upper one short and golden on the arm.
		for row, (m, long, wide, off) in enumerate(((13, 0.46, 0.05, 0.026), (17, 0.3, 0.03, 0.046))):
			p = np.linspace(0.05, 1, m) if row == 0 else np.linspace(0, 1, m) + np.random.default_rng(3).uniform(-0.012, 0.012, m)
			at = lambda v: np.stack([np.interp(p, q, v[:, k]) for k in range(3)], 1)
			pl.flight(at(pos) + out * off + (0, 0, 0.012 * row), at(D), at(U), np.interp(p, q, L) * long * (1 if row == 0 else np.random.default_rng(6).uniform(0.75, 1.2, m)), np.full(m, wide), 3 + row, (Fe.VANE4, Fe.LANCE3)[row], bend=0.16, side_bend=-0.1, back=False, clear=0.05, seed=22 + row)

	def trousers(self, pl):
		"""The hind wings: long feathers that stand off backwards down thigh, shin and foot."""
		H, x = self.HIND, self.HIND["x"]
		hip, knee, ankle, ball = (np.array([x, *H[k]]) for k in ("top", "knee", "ankle", "ball"))
		parts = [(hip + 0.3 * (knee - hip), knee, 7, (0.6, 0.68), (10, 16), 0), (knee, ankle, 10, (0.66, 0.46), (16, 36), 0), (ankle, ankle + 0.72 * (ball - ankle), 7, (0.4, 0.22), (32, 24), 0)]
		for j, (a, b, n, long, drop, _) in enumerate(parts):
			p = np.linspace(0, 1, n, endpoint=False)
			g = np.radians(drop[0] + (drop[1] - drop[0]) * p)
			D = np.stack([np.full(n, 0.2 if j < 2 else 0.16), -np.cos(g), -np.sin(g)], 1)
			R = a + (b - a) * p[:, None]
			R = np.array([self.march(r, (0.8, -0.6, 0), 0.6) for r in R]) - (0.02, 0, 0)
			U = np.array([1.0, 0, 0]) + 0.22 * np.cross(Fe.unit_rows(D), (1.0, 0, 0))
			L = long[0] + (long[1] - long[0]) * p
			pl.flight(R, D, U, L, np.full(n, (0.055, 0.052, 0.036)[j]), 5, Fe.VANE4, bend=0.12, side_bend=0.1, clear=0.03, seed=31 + j)
			pl.flight(R + (0.022, 0.03, 0.02), D + (0, 0, -0.12), U, L * 0.5, np.full(n, (0.05, 0.044, 0.03)[j]), 6, Fe.LANCE3, bend=0.15, back=False, clear=0.035, seed=41 + j)

	def fan(self, pl):
		"""The tail: a leaf of long feathers on both sides of its shaft, and a last few round its tip."""
		T = self.trunk
		n = 17
		q = np.linspace(0, 1, n)
		s = T.length(3.1) * (1 - q) + 0.02 * q
		c = np.stack([np.zeros(n), np.interp(s, T.L, T.C[:, 0]), np.interp(s, T.L, T.C[:, 1])], 1)
		t = np.stack([np.zeros(n), -np.interp(s, T.L, T.T[:, 0]), -np.interp(s, T.L, T.T[:, 1])], 1)  # towards the tip
		up = np.cross((1.0, 0, 0), t) * -1
		up *= np.sign(up[:, 2:])
		w = T.radii(s)[:, 0]
		g = np.radians(np.interp(q, [0, 0.5, 1], [54, 50, 22]))
		tilt = np.radians(np.interp(q, [0, 0.7, 1], [50, 46, 18]))  # the leaf is a low roof
		side = np.stack([np.cos(tilt)] * 3, 1) * (1.0, 0, 0) - np.sin(tilt)[:, None] * up
		D = np.cos(g)[:, None] * t + np.sin(g)[:, None] * side
		U = np.sin(tilt)[:, None] * np.array([1.0, 0, 0]) + np.cos(tilt)[:, None] * up
		U = U + 0.14 * np.cross(D, U)
		L = np.interp(q, [0, 0.25, 0.6, 0.85, 1], [0.56, 0.88, 1.04, 0.94, 0.7])
		R = c + side * (0.6 * w)[:, None]
		pl.flight(R, D, U, L, np.interp(q, [0, 0.4, 1], [0.068, 0.09, 0.07]), 7, bend=0.07, side_bend=0.0, seed=51)
		m = 12
		p = np.linspace(0, 0.93, m)
		at = lambda v: np.stack([np.interp(p, q, v[:, k]) for k in range(3)], 1)
		pl.flight(at(R) + at(up) * 0.022, at(D), at(U), np.interp(p, q, L) * 0.42, np.full(m, 0.055), 8, Fe.LANCE3, bend=0.12, back=False, seed=52)
		self.last = pl  # the feather on the middle line closes the leaf
		for k, (deg, long) in enumerate(((0, 0.48),)):
			pl.blades(*self.middle(c[-1], t[-1], up[-1], long, 0.05), np.array([0.05]), np.array([long]), 7, np.array([0.5]), Fe.VANE, True, np.array([False]), c[-1:])

	def middle(self, c, t, up, long, wide):
		ts = np.array(Fe.VANE)[:, 0]
		M = np.array([c + t * long * v - up * (0.05 * long * v * v - 0.012) for v in ts])
		return M[None], np.tile(np.cross(t, up), (1, len(ts), 1)), np.tile(up, (1, len(ts), 1))

	def build_mesh(self):
		ob = super().build_mesh()
		self.fixed = {i: w for i, w in self.fixed.items() if self.kind[i] != self.FEATHER}  # skin() weighs the feathers itself
		return ob

	def unwrap(self, ob):
		"""The base lays out skin and pieces; then each feather comes as one strip, its back and its twin on the same place."""
		me, bpy = ob.data, Z.bpy
		super().unwrap(ob)
		mine = np.array([self.kind[p.vertices[0]] == self.FEATHER for p in me.polygons])
		uv = me.uv_layers.active.data
		pl, first = self.plumes, int(np.nonzero(self.kind == self.FEATHER)[0][0])
		x, y, row = 0.0, 0.0, 0.0
		corner = {}
		for f in np.argsort(-pl.info[:, 5]):
			L, W = pl.info[f, 5], 2 * pl.info[f, 6]
			if x + W > 4:
				x, y, row = 0.0, y + row + 0.012, 0.0
			corner[f] = (x + W / 2, y)
			x, row = x + W + 0.012, max(row, L)
		# The skin again, without the room the base gave to the feathers.
		bpy.context.view_layer.objects.active = ob

		def pack(sel, **kw):
			me.polygons.foreach_set("select", sel)
			bpy.ops.object.mode_set(mode="EDIT")
			bpy.context.tool_settings.mesh_select_mode = (False, False, True)
			bpy.ops.uv.select_all(action="SELECT")
			bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.0022, **kw)
			bpy.ops.object.mode_set(mode="OBJECT")
		pack(~mine)
		uv = me.uv_layers.active.data
		flat = lambda p: abs(sum(uv[a].uv.cross(uv[b].uv) for a, b in zip(p.loop_indices, [*p.loop_indices[1:], p.loop_indices[0]]))) / 2
		k = self.STRIP * np.median([math.sqrt(flat(p) / max(p.area, 1e-9)) for p in me.polygons if self.kind[p.vertices[0]] == Z.BODY])
		for p in me.polygons:
			if mine[p.index]:
				for li in p.loop_indices:
					i = me.loops[li].vertex_index - first
					cx, cy = corner[pl.of[i]]
					uv[li].uv = (1.5 + (cx + pl.UV[i, 0]) * k, (cy + pl.UV[i, 1]) * k)
		pack(np.ones(len(mine), bool), merge_overlap=True)

	def uv_scale(self, c):
		"""The face has the most detail, the trunk, under its feathers, the least."""
		if np.linalg.norm(c - self.hp(0, self.HEAD_LONG * 0.55, 0)) < self.HEAD_LONG * 0.7:
			return 3.0
		return 1.3 if c[2] < 0.5 or (c[1] > 0.95 and c[2] < 1.36) else 0.85

	STRIP = 1.7  # texels a stud of a feather against those of the skin of the trunk

	def rasterize(self, ob, res):
		"""Besides place and normal, the number of the feather and the place on it for each of its texels."""
		out = super().rasterize(ob, res)
		me = ob.data
		co = np.array([v.co[:] for v in me.vertices])
		fake = co.copy()
		fake[self.kind == self.FEATHER] = self.plumes.A
		me.vertices.foreach_set("co", fake.ravel())
		at = super(Compsognathus, self).rasterize(ob, res)[0]
		me.vertices.foreach_set("co", co.ravel())
		me.update()
		self.leaf = out[2] & (out[3] == self.FEATHER)
		self.leaf_at = at[self.leaf]
		print(f"feathers take {self.leaf.mean():.0%} of the texture", flush=True)
		return out

	def skin(self, ob, arm):
		"""A feather of the coat goes with the skin under each of its points, a stiff one with the skin at its root."""
		super().skin(ob, arm)
		V = np.array([v.co[:] for v in ob.data.vertices])
		F = [tuple(p.vertices) for p in ob.data.polygons if all(self.kind[i] == Z.BODY for i in p.vertices)]
		tree = BVHTree.FromPolygons(V.tolist(), F)
		names = [g.name for g in ob.vertex_groups]
		W = np.zeros((len(V), len(names)))
		for v in ob.data.vertices:
			for g in v.groups:
				W[v.index, g.group] = g.weight
		idx = np.nonzero(self.kind == self.FEATHER)[0]
		at = np.where(np.isnan(self.plumes.rigid), V[idx], self.plumes.rigid)
		memo = {}
		for i, p in zip(idx, at):
			key = tuple(np.round(p, 5))
			if key not in memo:
				q, _, f, _ = tree.find_nearest(p)
				vi = list(F[f])
				d = 1 / np.maximum(Fe._len(V[vi] - np.array(q)), 1e-4)
				w = (W[vi] * (d / d.sum())[:, None]).sum(0)
				w[np.argsort(-w)[4:]] = 0
				w[w < 0.02] = 0
				memo[key] = w / w.sum()
			for j in np.nonzero(memo[key])[0]:
				ob.vertex_groups[int(j)].add([int(i)], float(memo[key][j]), "REPLACE")

	# -- coat --
	def tones(self, P, region, C, kind=None):
		"""(base, tip, gloss) of the feathers rooted at P."""
		n = len(P)
		u = self.up_neck(P)
		wob, fine = fbm(P, 2.6, 3, 1) - 0.5, fbm(P, 14, 2, 4) - 0.5
		limb = self.limbness(P, region)
		_, h = self.along(P)
		a, b = self.head_ab(P)
		on = lambda c: np.tile(C[c], (n, 1))
		# Body: charcoal with broad, faint clouds of colour.
		cloud = fbm(P, 1.6, 3, 9)
		sheen = mix(mix(on("coat"), C["sheen"][0], smoothstep(0.35, 0.6, cloud)), C["sheen"][1], smoothstep(0.5, 0.35, fbm(P, 1.9, 3, 14)))
		sheen = mix(sheen, C["sheen"][2], smoothstep(0.5, 0.7, fbm(P, 1.5, 3, 27)) * 0.8)
		base = mix(on("coat"), sheen, 0.17) * (1 + 0.5 * wob)[:, None]
		tip = mix(base, sheen, 0.27) * 1.24
		gloss = np.full(n, 0.35)
		if kind is not None:
			base = np.where((kind == 2)[:, None], base * 0.92, base)
		# Head to ruff: blue, sea blue, green, yellow green at the tips; the throat stays blue for longer.
		v = u + 0.25 * wob - 0.12 * np.clip(-h, -1, 1) * -1 + 0.12 * fine
		neck = mix(mix(on("ruff"), C["nape"], smoothstep(0.5, 0.78, v)), C["head"], smoothstep(0.72, 0.95, v))
		ntip = mix(mix(on("edge"), C["ruff"], smoothstep(0.22, 0.5, v)), mix(on("nape"), C["head"], 0.5), smoothstep(0.6, 0.95, v))
		ntip = mix(ntip, neck, 0.35)
		# Fire: under the hem of the ruff, over the shoulder and down the upper arm to the wrist.
		arm = np.isin(region, ["arm"]).astype(float) if kind is None else np.maximum(region == "arm", kind == 4)
		glowing = np.clip(np.interp(u + 0.16 * wob + 0.1 * fine, [-0.12, -0.03, 0.12, 0.22], [0, 1, 1, 0]) * smoothstep(-0.9, -0.3, h + 0.4 * limb), 0, 1)
		glowing = np.maximum(glowing, arm * smoothstep(1.75, 1.62, P[:, 2]) if kind is None else arm * 1.0)
		root = np.exp(-((P[:, 1] + 0.83) / 0.12) ** 2) * smoothstep(0.55, 0.0, np.abs(h)) * (kind is None or True)
		if kind is not None:
			root = root * (kind == 0)
			glowing = np.where(np.isin(kind, [2, 3, 5, 6, 7, 8]), 0, glowing)
		glowing = np.maximum(glowing, 0.55 * root)
		fire = mix(np.tile(C["fire"][0], (n, 1)), C["fire"][1], smoothstep(0.3, 0.75, 0.5 + 1.5 * fine + 0.5 * wob + 0.3 * arm))
		ruff = smoothstep(0.1, 0.24, u + 0.1 * wob) * (1 - limb)
		if kind is not None:
			ruff = np.where(kind == 1, 1, np.where(kind > 1, 0, ruff))
		base, tip = mix(base, fire * 0.85, glowing), mix(tip, np.minimum(fire * 1.12, 1), glowing)
		gloss = gloss + 0.15 * glowing
		base, tip = mix(base, neck, ruff), mix(tip, ntip, ruff)
		return base, tip, np.maximum(gloss, ruff)

	def painted_coat(self, P, N, region):
		"""Where the painted feathers lie on the skin; the same for all colours."""
		def f():
			V, F = self.raw
			C = Fe.on_mesh(V, [t for f in F for t in ((f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1))], 160000, seed=2)
			C = C[C[:, 0] >= 0]
			a, _ = self.head_ab(C)
			head = self.in_face(C) * smoothstep(-0.12, 0.06, a)
			gap = 0.045 - 0.025 * head - 0.008 * (C[:, 2] < 0.7)
			k = Fe.scatter(C, gap)
			C, gap = C[k], gap[k]
			C = np.concatenate([C, C * (-1, 1, 1)])
			gap = np.concatenate([gap, gap])
			reg = self.regions(C)
			keep = self.bareness(C, reg) < 0.45  # none stands alone on the bare skin: single ones look like spots
			C, gap, reg = C[keep], gap[keep], reg[keep]
			N0 = self.plumes.grad(C)
			D = self.flow(C)
			D = Fe.unit_rows(D - (D * N0).sum(1)[:, None] * N0)
			L, W = 4.6 * gap, 0.46 * gap
			return C, reg, L, W, np.random.default_rng(5).random(len(C)), Fe.painted(P, C, D, L, W)
		return self.once("painted", P, f)

	def pattern(self, P, N, region, C):
		"""Bare skin: pinkish brown, darker and redder round the eye and behind the mouth, paler at the lips and on the crest."""
		a, b = self.head_ab(P)
		wob, fine = fbm(P, 7, 3, 5) - 0.5, fbm(P, 22, 3, 8) - 0.5
		face = np.isin(region, ["head", "jaw"]) & self.in_face(P)
		col = mix(np.tile(C["bare"], (len(P), 1)), C["skin"], np.clip(0.3 + 1.3 * wob + 0.8 * fine + 0.45 * smoothstep(0.62, 0.36, a) * face, 0, 1))
		top = smoothstep(0.075, 0.125, b) * smoothstep(0.1, 0.04, np.abs(a - 0.44)) * face
		col = mix(col, np.minimum(C["bare"] * 1.18, 1), 0.7 * top)
		foot = np.isin(region, ["leg", "foot", "arm"])
		return mix(col, C["skin"] * 0.72, 0.55 * foot)

	def hide(self, P, N, region, C, col):
		"""Scaly skin where it is bare; elsewhere the painted feathers."""
		skin = super().hide(P, N, region, C, col)
		bare = self.once("bare", P, lambda: self.bareness(P, region))
		R, reg, L, W, rnd, (i, t, w) = self.painted_coat(P, N, region)
		base, tip, gloss = self.tones(R, reg, C)
		j = np.maximum(i, 0)
		coat = Fe.vane(base[j], tip[j], t, w, j.astype(float), L[j], W[j], rnd[j], 0.14 * gloss[j], 0.12, 0.5, rim=0.16, floor=0.76)
		under = self.tones(P, region, C)[0] * 0.86 if (i < 0).any() else coat
		coat = np.where((i < 0)[:, None], under, coat)
		self.lit = np.clip(mix(coat, skin, np.where(i < 0, bare, 0)), 0, 1)
		return self.lit

	def paint_all(self, raster, variant):
		P, N, M, K, S = raster
		img = super().paint_all((P, N, M & ~self.leaf, K, S), variant)
		C, info = self.COATS[variant], self.plumes.info
		f = np.round(self.leaf_at[:, 0]).astype(int)
		t, w = np.clip(self.leaf_at[:, 1], 0, 1), np.clip(self.leaf_at[:, 2], -1, 1)
		R, kind = info[:, :3], info[:, 3].astype(int)
		base, tip, gloss = self.tones(R, self.regions(R), C, kind)
		stiff = np.isin(kind, [2, 5, 7])
		# The wing feathers darken to their tips, those of the tail have the clearest shafts.
		tip = np.where(stiff[:, None], tip * 0.86, tip)
		tip = np.where((kind == 4)[:, None], mix(tip * 0.8, C["coat"], 0.6), tip)  # the gold of the arm runs out into the dark coverts
		shaft = np.choose(kind, [0.14, 0.2, 0.3, 0.24, 0.16, 0.26, 0.2, 0.42, 0.34])
		root = np.choose(kind, [0.45, 0.45, 0.3, 0.45, 0.5, 0.3, 0.45, 0.22, 0.45])
		img[self.leaf] = Fe.vane(base[f], tip[f], t, w, f.astype(float), info[f, 5], info[f, 6], info[f, 4], gloss[f], shaft[f], root[f])
		return gem_eyes.paint(self, img, raster, iris=C["iris"], pupil=32, ring=60, rim=0.75)

	def feather_check(self, clips, F, every):
		"""Blades must not run through the body or into the ground: how deep their outer two thirds get, clip by clip."""
		idx = np.nonzero(self.kind == self.FEATHER)[0]
		A, kind = self.plumes.A, self.plumes.info[self.plumes.of, 3].astype(int)
		free = A[:, 1] > 0.34
		idx, kind = idx[free], kind[free]
		names = ("coat", "ruff", "wing", "covert", "gold", "leg", "leg covert", "tail", "tail covert")
		bad = []
		skin = F[[max(self.kind[i] for i in f) == Z.BODY for f in F]]
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			seen, low = {}, {}
			for f in range(0, self.CLIPS[clip] + 1, max(every, 3)):
				V = self.pose_verts(clip, f)
				tree, near = BVHTree.FromPolygons(V.tolist(), skin.tolist()), []
				for i, k in zip(idx, kind):
					if V[i, 2] < -0.012:
						low[k] = min(low.get(k, 0), V[i, 2])
					at, n, _, d = tree.find_nearest(V[i], 0.3)
					if at is not None and d > 0.02 and (V[i] - np.array(at)) @ np.array(n) < -0.7 * d:
						near.append((i, k, d))
				# At an edge the nearest face may look the other way though the point is outside: the winding number decides.
				sure = np.abs(winding(V[[i for i, _, _ in near]], V[F])) > 0.5 if near else []
				for (i, k, d), yes in zip(near, sure):
					if yes:
						s = seen.setdefault(k, [0.0, set(), 0])
						s[0], s[2] = max(s[0], d), f if d > s[0] else s[2]
						s[1].add(int(i))
			note = [f"{names[k]} {d:.2f} deep, {len(s)} points, worst at {f}" for k, (d, s, f) in seen.items()] + [f"{names[k]} {-z:.2f} under the ground" for k, z in low.items()]
			print(f"  feathers, {clip}: " + ("; ".join(note) or "clear"), flush=True)
			bad += [f"{clip}: feathers of the {names[k]} go {d:.2f} into the body ({len(s)} points)" for k, (d, s, f) in seen.items() if d > (0.12 if k == 0 else 0.07) and len(s) > 6]  # a feather of the coat that dips into a fold isn't seen
			bad += [f"{clip}: feathers of the {names[k]} go {-z:.2f} into the ground" for k, z in low.items() if z < -0.04]
		return bad

	def paint(self, P, N, region, variant):
		"""The base draws the line of the mouth as wide as on a tall snout: on this slim one the scales run on right up to it."""
		col = super().paint(P, N, region, variant)
		a, b = self.head_ab(P)
		gap = np.abs(b - self.lip(a))
		near = 0.8 * smoothstep(0.005, 0.01, gap) * smoothstep(0.03, 0.02, gap) * (a > self.LIP[0][0] - 0.03) * np.isin(region, ["head", "jaw"]) * self.in_face(P)
		return mix(col, 0.9 * self.lit, near)

	def self_check(self, clips=None, every=1):
		"""As in Compsognathus, claws, hands, forearms and feet are tested by winding number, but this hand is skin all the way:
		points in the webs between the fingers, which lie against the next finger at rest already, are left out."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super(Compsognathus, self).self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		claw = np.array([k >= PIECE and names[k - PIECE].startswith("claw") for k in self.kind])
		claw[claw] = self.sdf(rest[claw]) > 0.0234  # not the roots, which sit in the skin of finger and toe
		elbow, wrist = (np.array(self.ARM[n]) for n in ("joint", "foot"))
		limb = (region == "arm") & (Z.seg_t(np.abs(rest * (1, 0, 0)) + rest * (0, 1, 1), elbow, wrist) > 0.35) | np.isin(region, ["leg", "foot"]) & (rest[:, 2] < 0.42) & (rest[:, 2] > 0.1)
		idx = np.nonzero(claw | limb)[0]

		def inside(V, idx):
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			nv = np.zeros_like(V)
			for k in range(3):
				np.add.at(nv, F[:, k], n)
			out = 0.006 * nv[idx] / np.maximum(np.linalg.norm(nv[idx], axis=1), 1e-9)[:, None]
			return np.abs(winding(V[idx] + out * limb[idx][:, None], V[F])) > 0.6
		web = inside(rest, idx)
		stuck = web & (rest[idx, 1] < self.ARM["foot"][1])  # only the hand has webs: anything else in the skin at rest is a fault
		self.web = rest[idx[web]]
		part = lambda i: names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else str(region[i])
		print(f"  {len(idx)} points of claws, hands, forearms and feet; {web.sum()} of them left out")
		idx = idx[~web]
		cut = [f"at rest: {stuck.sum()} points are inside the body, {web.sum()} in all"] if stuck.any() or web.sum() > 12 else []
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				for i in idx[inside(self.pose_verts(clip, f), idx)]:
					hits.setdefault(part(i), []).append((f, int(i)))
			cut += [f"{clip}: {len({i for _, i in h})} points of {n} are inside the body in frames {sorted({f for f, _ in h})}" for n, h in hits.items()]
		print("\n".join("  WRONG " + b for b in cut) if cut else "  they stay outside the skin", flush=True)
		return bad + cut + self.feather_check(clips, F, every)


if __name__ == "__main__":
	main(Caihong)
