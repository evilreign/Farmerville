"""Farmerville pteranodon generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/pteranodon.py --preview     # options in zone6_common.py and dino_common.py

A flying reptile on the ground, after three pictures from Alex: a long, thin, straight beak with a blade of a crest that runs
on behind the eye, a long neck, and high shoulders between wide arms. It walks on the soles of its hind feet and on three
small fingers of each hand. The fourth finger, longer than the rest of the arm, stands up from the hand and carries the
furled wing, a tall blade. More skin hangs like a sail between arm and flank.
The front legs are LegF*_Upper (upper arm and forearm), _Lower (the long hand bone) and _Hoof (the three fingers); WingL1/2
and WingR1/2 hang on _Lower. Wing blades and sails are closed meshes of their own.
Modelled 7.3 studs from the beak to the tail, 6.4 high at the wing tips, 2.1 at the hips.
"""

from dino_common import *
from dino_common import _len
from dino_eyes import paint_eyes
from velociraptor import fit_lining
from mathutils import Quaternion
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

# The right arm (x, y, z), and the wing finger's line from the knuckle to its tip: (x, y, z, radius of the finger, width of the furled skin)
ARM = dict(blade=(0.28, -0.5, 2.92), top=(0.5, -0.1, 2.82), elbow=(1.12, 0.02, 2.42), joint=(1.74, 0.98, 1.72), foot=(1.86, 0.86, 0.2))
WING = [(1.88, 0.78, 0.16, 0.065, 0.02), (2.04, 0.34, 1.02, 0.1, 0.1), (2.17, -0.16, 2.0, 0.1, 0.42), (2.27, -0.7, 3.0, 0.094, 0.98),
	(2.31, -1.2, 3.98, 0.082, 1.16), (2.26, -1.64, 4.9, 0.062, 0.86), (2.13, -1.96, 5.7, 0.042, 0.44), (1.96, -2.1, 6.36, 0.014, 0.02)]
WING_LEAN = 0.5  # how far the furled skin leans in towards the body
FLANK = (0.4, -1.45, 2.1)  # where the skin between arm and flank begins
WINGS = ("wing", "sail")  # the finger with its furled skin, the skin between arm and flank
FOLD = 0.4  # share of that line where the finger's second bone takes over
PLEATS, PLEAT = 2, 0.022
FINGERS = [(48, 0.27), (88, 0.31), (128, 0.27)]  # (degrees outwards, length)
TOES = [(-27, 0.4), (-9, 0.46), (9, 0.46), (27, 0.4)]

# The skull, along the mouth: (a, b of the middle line, half width, height over it, depth under it, squareness)
UPPER = [(-0.12, -0.02, 0.1, 0.18, 0.2), (0.15, -0.03, 0.19, 0.31, 0.3), (0.42, -0.08, 0.205, 0.32, 0.31), (0.85, -0.17, 0.168, 0.235, 0.22),
	(1.3, -0.24, 0.13, 0.185, 0.15), (2.0, -0.28, 0.09, 0.125, 0.095), (2.7, -0.285, 0.056, 0.08, 0.052), (3.2, -0.28, 0.032, 0.04, 0.028), (3.46, -0.27, 0.012, 0.012, 0.012)]
LOWER = [(0.12, -0.38, 0.13, 0.1, 0.19), (0.6, -0.41, 0.165, 0.1, 0.25), (1.0, -0.43, 0.14, 0.1, 0.23), (1.4, -0.425, 0.108, 0.095, 0.18),
	(2.0, -0.4, 0.073, 0.065, 0.11), (2.7, -0.35, 0.044, 0.036, 0.055), (3.1, -0.322, 0.028, 0.026, 0.032), (3.28, -0.309, 0.018, 0.016, 0.018), (3.46, -0.294, 0.012, 0.01, 0.01)]
CREST = [(-1.98, 1.2, 0.02, 0.03, 0.03), (-1.72, 1.06, 0.035, 0.075, 0.08), (-1.32, 0.84, 0.05, 0.14, 0.145), (-0.88, 0.62, 0.064, 0.205, 0.21),
	(-0.42, 0.4, 0.084, 0.265, 0.27), (0.0, 0.19, 0.115, 0.28, 0.26), (0.45, -0.02, 0.1, 0.2, 0.17)]
BEAK_END, BEAK_CUT = 3.46, 1.2  # studs before the head where the beak ends, and how much of it has even rings
CREST_CUT = 3.4  # the place along it, in stations, where its own rings begin


def sheet(corners, r):
	"""A three-cornered flap of skin, 2 r thick."""
	a, b, c = corners
	n = unit(np.cross(b - a, c - a))

	def f(P):
		d = np.min([_len(P - q - seg_t(P, q, w)[:, None] * (w - q)) for q, w in ((a, b), (b, c), (c, a))], 0)
		over = np.all([(P - q) @ np.cross(n, w - q) > 0 for q, w in ((a, b), (b, c), (c, a))], 0)
		return np.where(over, np.abs((P - a) @ n), d) - r
	return f


def blend(A, B, t):
	"""Weights A where t is 1, B where it is 0."""
	return {n: A.get(n, 0) * t + B.get(n, 0) * (1 - t) for n in {*A, *B}}


def bounding(*args, **kw):
	"""A four-beat walk, but a gallop where other dinosaurs trot: both hind feet, then both hands."""
	g = four_legs(*args, **kw)
	for clip in ("Run", "Flee"):
		g[clip]["phase"] = {"BL": 0.0, "BR": 0.09, "FL": 0.47, "FR": 0.56}
	return g


class Pteranodon(Dino):
	SPECIES = "Pteranodon"
	VARIANTS = ["Red", "Blue", "Yellow", "Black"]
	BIPED = False
	SPINE = [(-2.36, 1.92, 0.045, 0.045, 0.045), (-2.26, 1.96, 0.085, 0.08, 0.08), (-2.03, 2.06, 0.15, 0.14, 0.15), (-1.66, 2.26, 0.33, 0.28, 0.33),
		(-1.2, 2.5, 0.41, 0.34, 0.44), (-0.72, 2.74, 0.5, 0.39, 0.6), (-0.25, 2.93, 0.48, 0.38, 0.6), (0.14, 3.1, 0.35, 0.33, 0.44),
		(0.5, 3.32, 0.25, 0.27, 0.29), (0.86, 3.6, 0.215, 0.23, 0.235), (1.2, 3.9, 0.205, 0.215, 0.22), (1.55, 4.14, 0.2, 0.2, 0.22)]
	TAIL_CUTS = (1.9, 1.0)
	FORE_CUTS = (3.8, 5.0, 6.9, 8.1, 9.1, 10.3)
	RIBS = (4.0, 6.4)
	# Knee to ankle is one straight shin; the hock bone is its lower half.
	HIND = dict(x=0.37, top=(-1.6, 2.12), knee=(-1.0, 1.42), ankle=(-1.382, 0.725), ball=(-1.67, 0.2), ground=-1.3, toe=0.3, soft=(0.2, 0.17, 0.2, 0.05))
	FRONT = dict(x=0.95, blade=ARM["blade"][1:], top=ARM["top"][1:], joint=ARM["joint"][1:], foot=ARM["foot"][1:], ground=0.3, soft=(0.2, 0.17, 0.13, 0.05))
	HEAD_AT, TILT, HEAD_LONG = (1.58, 4.14), 16, 3.46
	LIP = [(0.68, -0.447), (3.45, -0.295)]  # dead straight from the tip to the corner: no smile
	JAW_AT, MOUTH_DEPTH, MOUTH_INSET, CHEEK = (0.3, -0.34), (0.07, 0.06), 0.8, 0.16
	GAPE = 17
	NOSTRILS = (0.14, 1.2, -0.13, 0.085, 0.019, -14)
	VOXEL = 0.029
	LO, HI = (-2.5, -2.75, -0.08), (2.5, 5.3, 6.6)
	SIZE = ((4.4, 5.3), (6.8, 7.6), (6.0, 6.7))
	SCALE = 0.029
	WRINKLES = 0.9
	EMBOSS = 0.3
	TRIS = 3960
	EYE_SEGS, LID_SEGS = 15, 12
	TOE, HEEL, SOLE = 0.75, -0.12, 0.5
	LID = dict(open=53, low=-53, close=47, low_close=41, angry=0)
	IRIS, PUPIL, SLIT = 58, 19, 1.0  # a sea bird's eye: big, pale and round, with a small pupil
	EYE = dict(r=0.098, sink=0.5, origin=(0.02, 1.88, 4.13), aim=(1, 0.0, 0.1), gaze=(0.93, 0.36, 0.03))
	HEAD_LOOK = (0, 0.55, 0.05, 3.7)
	SNOUT_Y, SNOUT_MAX = 4.4, 0.12
	START_AIR = 0
	WING_STILL = 0.75  # share of the hand's turning that its wing does not follow: it stays upright
	WING_OUT = 0.25  # degrees a wing opens for each degree its arm swings forwards
	NECK = dict(at=(0, 0.9, 3.62), axis=(0, 0.75, 0.66), reach=0.6)
	GAIT = bounding(2.12, walk=(30, 0.64, 0.5, 0.09), run=(15, 0.42, 0.72, 0.17), flee=(12, 0.36, 0.84, 0.21), track=0.0,
		front=dict(paw=[(0, 4), (0.1, 0), (0.72, 0), (0.87, -8), (1, -24), (1.3, -46), (1.65, -26), (1.94, 5)]))

	M = dict(
		look=13, breath=0.7, tail=3, sway=0.025,
		walk=dict(bob=0.02, roll=2.5, yaw=4, neck=-3, pump=2, tail=4),
		run=dict(bob=0.02, roll=1, yaw=1.5, neck=-10, pump=0, tail=3, jaw=0),
		flee=dict(bob=0.02, roll=1, yaw=1.5, pitch=-3, neck=-16, pump=0, tail=3, jaw=-7),
		graze=dict(hips=-6, chest=-12, neck=-48, head=2, crouch=0.08, bow=0.16, up=0.07),
		struggle=dict(back=0.07, crouch=0.07, pitch=5, thrash=10, step=0.22, tail=6, neck=4),
		exhausted=dict(crouch=0.09, pitch=-3, neck=-26, head=2, bow=0.07, jaw=0.45, heave=0.045),
	)
	FOLDS = [
		([(1.94, 3.8), (1.72, 3.66), (1.5, 3.66)], 0.016, 0.03, 1),  # under the head
		([(1.7, 3.98), (1.5, 3.84), (1.28, 3.86)], 0.016, 0.03, 1),
		([(1.24, 3.5), (1.06, 3.6), (0.98, 3.82)], 0.016, 0.035, 1),  # down the throat
		([(0.94, 3.24), (0.76, 3.36), (0.7, 3.62)], 0.018, 0.035, 1),
		([(0.6, 2.88), (0.36, 3.08), (0.3, 3.42)], 0.024, 0.04, 1),  # neck into chest
		([(-0.94, 2.86), (-0.92, 2.55), (-0.88, 2.2)], 0.028, 0.045, 1),  # behind the shoulder
		([(-1.1, 2.36), (-1.18, 2.2), (-1.26, 2.05)], 0.022, 0.04, -1),  # in front of the thigh
	]
	HORN = dict(iris=rgb(216, 186, 92), claw=rgb(50, 40, 36))
	COATS = {
		# the first picture: rust brown, beak and crest dark red with black tips
		"Red": dict(HORN, rim=rgb(96, 40, 26), hide=rgb(166, 98, 50), back=rgb(88, 46, 26), belly=rgb(206, 146, 88), mask=0.85, wing=rgb(146, 78, 40), crest=rgb(150, 30, 20), crest2=rgb(104, 22, 18), edge=rgb(26, 18, 18),
			dark=rgb(54, 30, 20), lid=rgb(150, 78, 46), beak=rgb(142, 36, 24), tip=rgb(30, 22, 22)),
		"Blue": dict(HORN, rim=rgb(70, 82, 104), hide=rgb(134, 138, 146), back=rgb(74, 80, 94), belly=rgb(212, 210, 202), wing=rgb(100, 106, 120), crest=rgb(30, 86, 168), crest2=rgb(70, 146, 190), edge=rgb(18, 30, 70),
			dark=rgb(38, 42, 54), lid=rgb(150, 156, 166), iris=rgb(196, 206, 134), claw=rgb(46, 46, 52), beak=rgb(196, 190, 174), tip=rgb(44, 48, 62)),
		# the second: sandy, with a yellow face
		"Yellow": dict(HORN, rim=rgb(120, 82, 46), hide=rgb(184, 148, 100), back=rgb(120, 92, 62), belly=rgb(228, 198, 146), wing=rgb(150, 118, 82), crest=rgb(226, 178, 74), crest2=rgb(240, 210, 128), edge=rgb(80, 58, 38),
			dark=rgb(66, 50, 36), lid=rgb(198, 160, 104), iris=rgb(218, 186, 76), beak=rgb(222, 184, 96), tip=rgb(84, 74, 64)),
		# the third: pale, with a black crest and brow
		"Black": dict(HORN, rim=rgb(70, 68, 68), hide=rgb(186, 180, 162), back=rgb(112, 108, 98), belly=rgb(230, 224, 206), wing=rgb(152, 146, 128), crest=rgb(32, 34, 40), crest2=rgb(46, 50, 58), edge=rgb(20, 20, 24),
			dark=rgb(74, 72, 66), lid=rgb(130, 128, 122), iris=rgb(204, 210, 150), beak=rgb(226, 212, 180), tip=rgb(92, 86, 78)),
	}

	# -- skeleton --
	def __init__(self, voxel_scale=1.0):
		self.upper, self.lower, self.crest = Trunk(UPPER), Trunk(LOWER), Trunk(CREST)
		super().__init__(voxel_scale)

	@staticmethod
	def arm_at(key, sx):
		return np.array(ARM[key]) * (sx, 1, 1)

	def leg_bones(self):
		"""The base's, with arms that stand outwards."""
		B = super().leg_bones()
		for s, sx in SIDES.items():
			p = [tuple(self.arm_at(k, sx)) for k in ("blade", "top", "joint", "foot")]
			p.append((p[-1][0], p[-1][1], 0.0))
			for n, a, b in zip(("Shoulder", "Upper", "Lower", "Hoof"), p, p[1:]):
				B[f"LegF{s}_{n}"] = (a, b, B[f"LegF{s}_{n}"][2])
		return B

	def more_bones(self):
		B, L = {}, self.wing_line()
		for s, sx in SIDES.items():
			a, b, c = (tuple(L[i][:3] * (sx, 1, 1)) for i in (0, int(FOLD * (len(L) - 1)), -1))
			B[f"Wing{s}1"], B[f"Wing{s}2"] = (a, b, f"LegF{s}_Lower"), (b, c, f"Wing{s}1")
		return B

	def leg_w(self, key, own=(-0.15, 0.55)):
		if key[0] == "B":
			return super().leg_w(key, own)
		p = [self.arm_at(k, SIDES[key[1]]) for k in ("blade", "top", "joint", "foot")]
		return self.limb_w([f"Leg{key}_{n}" for n in ("Shoulder", "Upper", "Lower", "Hoof")], [*p, p[-1] * (1, 1, 0.1)], self.FRONT["soft"], own)

	# -- shape --
	def in_head(self, body):
		"""A Trunk drawn in head coordinates, as a distance in the world."""
		def f(P):
			a, b = self.head_ab(P)
			return body(np.stack([P[:, 0], a, b], 1))
		return f

	def shape(self):
		self.hind_leg((0.3, 0.19), 0.17, (0.18, 0.118), (0.118, 0.112), flat=0.74, k=0.18, lean=0.06)
		for s, sx in SIDES.items():
			w, x = self.leg_w("B" + s), sx * self.HIND["x"]
			y = self.HIND["ball"][0]
			self.add("heel" + s, ell((x, y - 0.02, 0.1), (0.115, 0.13, 0.12)), 0.06, w, "foot")
			self.add("sole" + s, cone((x, y, 0.1), (x, y + 0.36, 0.075), 0.1, 0.105), 0.05, w, "foot")
			for i, (deg, long) in enumerate(TOES):
				d = np.array([sx * math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0])
				a = np.array([x + 0.07 * (i - 1.5) * 0.7 * sx, y + 0.36, 0.062])
				self.add(f"toe{s}{i}", cone(a, a + d * long - (0, 0, 0.01), 0.062, 0.05), 0.03, w, "foot", 0.02)
				self.claw(f"clawB{s}{i}", a + d * (long + 0.02), d + (0, 0, 0.3), 0.13, 0.04, f"LegB{s}_Hoof")
			self.arm_shape(s, sx)
		self.add("tailtip", cone((0, -2.2, 1.97), (0, -2.5, 1.84), 0.09, 0.04), 0.03, self.axis_w, "torso")
		# The skull: beak and face in one long wedge, a fuller back of the head, the crest as a blade.
		self.add("face", self.in_head(self.upper), 0.12, self.head_w, "head")
		self.head("temple", (0.12, 0.1, -0.12), (0.135, 0.2, 0.24), k=0.1, pair=True)
		self.head("brow", (0.168, 0.3, 0.158), (0.072, 0.23, 0.052), k=0.05, rot=-10, pair=True)
		self.head_cone("cheekbone", (0.17, 0.18, -0.2), (0.15, 0.95, -0.29), 0.085, 0.05, k=0.07, pair=True)
		self.add("jaw", self.in_head(self.lower), 0.05, self.head_w, "jaw")
		self.head("pouch", (0, 0.6, -0.6), (0.115, 0.5, 0.19), k=0.12, region="jaw")
		self.head("throat", (0, 0.12, -0.42), (0.15, 0.3, 0.24), k=0.16, region="jaw")
		self.add("crest", self.in_head(self.crest), 0.12, const_w(Head=1), "head", 0.03)

	def arm_shape(self, s, sx):
		"""Shoulder to knuckle, three short fingers flat on the ground, turned out and back."""
		w = self.leg_w("F" + s, own=(0.0, 1.0))
		of_hand = lambda P: blend({f"LegF{s}_Hoof": np.ones(len(P))}, w(P), smoothstep(0.27, 0.15, P[:, 2]))  # stiff to the finger tips
		blade, top, elbow, wrist, hand = (self.arm_at(k, sx) for k in ("blade", "top", "elbow", "joint", "foot"))
		self.add("shoulder" + s, cone(blade - (0, 0, 0.08), top, 0.24, 0.25), 0.26, w, "torso")
		self.add("arm" + s, tube([top, 0.5 * (top + elbow), elbow], (0.23, 0.19, 0.15)), 0.14, w, "leg")
		self.add("forearm" + s, tube([elbow, elbow + 0.3 * (wrist - elbow), wrist], (0.15, 0.165, 0.115)), 0.07, w, "leg")
		self.add("wrist" + s, ell(wrist, (0.125, 0.14, 0.14)), 0.06, w, "leg")
		self.add("palm" + s, tube([wrist, 0.5 * (wrist + hand), hand + (0, 0, 0.02)], (0.115, 0.09, 0.1)), 0.05, w, "leg")
		self.add("knuckle" + s, ell(hand * (1, 1, 0) + (0, 0, 0.12), (0.125, 0.125, 0.125)), 0.05, of_hand, "foot")
		for i, (deg, long) in enumerate(FINGERS):
			d = np.array([sx * math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0])
			a = hand * (1, 1, 0) + d * 0.05 + (0, 0, 0.065)
			self.add(f"finger{s}{i}", cone(a, a + d * long - (0, 0, 0.012), 0.062, 0.05), 0.03, of_hand, "foot", 0.02)
			self.claw(f"clawF{s}{i}", a + d * (long + 0.02), d + (0, 0, 0.14), 0.24, 0.046, f"LegF{s}_Hoof")

	def sdf(self, P):
		"""With a faint hollow in the cheek, over the opening the skull has there."""
		d = super().sdf(P)
		m = np.nonzero(np.abs(d) < 0.12)[0]
		if len(m):
			a, b = self.head_ab(P[m])
			d[m] += 0.055 * smoothstep(1.0, 0.1, np.hypot((a - 0.8) / 0.36, (b + 0.09 + 0.2 * (a - 0.8)) / 0.14)) * smoothstep(0.04, 0.1, np.abs(P[m, 0]))
		return d

	# -- the wings --
	def wing_line(self, n=16):
		return smooth_path(WING, n)

	def wing_mesh(self, sx, n=14, across=2 * PLEATS + 3):
		"""Rings along the wing finger: round the finger itself, over the pleats on the outside, back along the flat inside.
		Returns (points, faces, place along the wing 0..1 and across it 0..1 for each point)."""
		L = self.wing_line(n)
		T = np.gradient(L[:, :3], axis=0)
		T /= _len(T)[:, None]
		V, place = [], []
		outer = np.linspace(0, 1, across)
		for i in range(n):
			p, r, wide, u = L[i, :3], L[i, 3], L[i, 4], i / (n - 1)
			out = unit(np.array([1.0, 0, 0]) - T[i][0] * T[i])
			fore = np.cross(out, T[i])
			fore = fore if fore[2] > 0 else -fore  # towards the arm and the back
			lean = fore - WING_LEAN * out  # it lies in towards the body
			deep = PLEAT * min(1, wide / 0.4)
			ring = [(-0.7 * r, 0.7 * r, 0), (0.0, r, 0)]  # the finger's outside
			for t in outer[1:-1]:
				hill = 0.5 - 0.5 * math.cos(TAU * PLEATS * t)
				ring.append((r * 0.6 + wide * t, 0.35 * r + deep * hill - 0.35 * deep, t))
			ring.append((r * 0.6 + wide, -0.3 * r, 1))
			for t in (0.75, 0.45, 0.2) if across < 20 else outer[-2:0:-1]:
				ring.append((r * 0.6 + wide * t, -0.62 * r - 0.25 * deep, t))
			ring += [(0.0, -r, 0), (-0.7 * r, -0.7 * r, 0), (-r, 0, 0)]
			for f, o, t in ring:
				V.append((p + f * lean + o * out) * (sx, 1, 1))
				place.append((u, t))
		m = len(V) // n
		F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]
		F += [tuple(range(m)), tuple((n - 1) * m + j for j in range(m))[::-1]]
		return np.array(V), F, np.array(place)

	def web_rows(self, n):
		"""n points down the arm, and n along the free edge from the flank to the knuckle."""
		arm = [ARM["top"], ARM["elbow"], ARM["joint"], ARM["foot"]]
		A = smooth_path([(*np.array(p) - (0, 0.02, 0.05), 0) for p in arm[:3]], (n + 1) // 2)[:, :3]
		B = np.array([np.array(arm[2]) + t * (np.array(arm[3]) - arm[2]) for t in np.linspace(0, 1, n - len(A) + 1)[1:]])
		one = np.concatenate([A, B])
		# the free edge runs from the flank to the knuckle, drawn in like a sail's
		flank, hand = np.array(FLANK), np.array(ARM["foot"]) + (0.0, -0.1, 0.02)
		t = np.linspace(0, 1, n)[:, None] ** 0.9
		two = flank + (hand - flank) * t + np.sin(math.pi * t) * np.array([0.05, 0.0, 0.12])
		return one, two

	def web_mesh(self, sx, n=13, m=6):
		"""The skin between arm and flank: from shoulder, elbow, wrist and knuckle on one side to the free edge
		on the other. Returns (points, faces, (along, across) of each point)."""
		one, two = self.web_rows(n)
		V, place = [], []
		for side in (1, -1):
			for i in range(n):
				for j in range(m):
					t = j / (m - 1)
					p = one[i] * (1 - t) + two[i] * t
					u, v = min(i, n - 2), t
					along = unit(one[u + 1] * (1 - v) + two[u + 1] * v - one[u] * (1 - v) - two[u] * v)
					over = unit(np.cross(unit(two[i] - one[i] + 1e-6), along))
					over = over if over[0] > 0 else -over
					edge = 0.35 if j in (0, m - 1) else 1
					p = p + over * (side * 0.024 * edge + 0.1 * math.sin(math.pi * t) * math.sin(math.pi * min(1, (i + 1) / n)))
					V.append(p * (sx, 1, 1))
					place.append((i / (n - 1), t))
		at = lambda s, i, j: s * n * m + i * m + j
		F = []
		for i in range(n - 1):
			for j in range(m - 1):
				q = (at(0, i, j), at(0, i + 1, j), at(0, i + 1, j + 1), at(0, i, j + 1))
				F += [q, tuple(v + n * m for v in q[::-1])]
		rim = [(i, 0) for i in range(n)] + [(n - 1, j) for j in range(1, m)] + [(i, m - 1) for i in range(n - 2, -1, -1)] + [(0, j) for j in range(m - 2, 0, -1)]
		for (i, j), (g, h) in zip(rim, rim[1:] + rim[:1]):
			F.append((at(0, g, h), at(0, i, j), at(1, i, j), at(1, g, h)))
		V = np.array(V)
		vol = sum(np.dot(V[f[0]], np.cross(V[f[1]], V[f[2]])) + np.dot(V[f[0]], np.cross(V[f[2]], V[f[3]])) for f in F)
		return V, F if vol > 0 else [f[::-1] for f in F], np.array(place)

	def web_w(self, s, sx, place):
		"""The sail goes with the arm along the arm, with the flank at its root, and with the hand at its lower corner."""
		n = len(np.unique(place[:, 0].round(6)))
		rows = self.web_rows(n)[0] * (sx, 1, 1)
		arm, flank = self.leg_w("F" + s)(rows), self.axis_w(np.array([FLANK]) * (sx, 1, 1))
		out = []
		for u, t in place:
			i, q = int(round(u * (n - 1))), float(smoothstep(0.0, 1.0, u))
			w = defaultdict(float)
			for b, v in arm.items():
				w[b] += (1 - t) * float(v[i])
			w[f"LegF{s}_Lower"] += t * q
			for b, v in flank.items():
				w[b] += t * (1 - q) * float(np.ravel(v)[0])
			top = sorted(w.items(), key=lambda e: -e[1])[:4]
			total = sum(v for _, v in top)
			out.append({b: v / total for b, v in top if v / total > 0.01})
		return out

	def wing_place(self, P, region):
		"""(along, across) of points on the blades and the sails."""
		out = np.zeros((2, len(P)))
		for name, mesh in (("wing", lambda: self.wing_mesh(1, 241, 49)), ("sail", lambda: self.web_mesh(1, 97, 41))):
			m = region == name
			if not m.any():
				continue
			if name + "tree" not in self.memo:
				V, _, place = mesh()
				self.memo[name + "tree"] = cKDTree(V), place
			tree, place = self.memo[name + "tree"]
			d, i = tree.query(np.stack([np.abs(P[m, 0]), P[m, 1], P[m, 2]], 1), 5)
			w = 1 / (d + 2e-3) ** 2
			out[:, m] = ((place[i] * w[..., None]).sum(1) / w.sum(1)[:, None]).T
		return out

	def extras(self):
		self.tongue(0.95, 1.9, 0.045, sink=0.6)
		for s, sx in SIDES.items():
			V, F, place = self.wing_mesh(sx)
			self.piece("wing" + s, V, F, f"Wing{s}1", lambda P, N, C: self.paint(P, N, np.full(len(P), "wing", object), self.variant), 0.85)
			web = self.web_mesh(sx)
			far = smoothstep(FOLD - 0.13, FOLD + 0.13, place[:, 0])
			self.pieces[-1]["each"] = [{f"Wing{s}1": 1 - w, f"Wing{s}2": w} if 0 < w < 1 else {f"Wing{s}{1 + round(float(w))}": 1.0} for w in map(float, far)]
			self.piece("web" + s, *web[:2], f"LegF{s}_Upper", lambda P, N, C: self.paint(P, N, np.full(len(P), "sail", object), self.variant), 0.85)
			self.pieces[-1]["each"] = self.web_w(s, sx, web[2])

	def smooth_crest(self, V, F):
		"""Thinning out leaves the edge of so thin a blade ragged: it gets even rings instead."""
		T, cut = self.crest, self.crest.length(CREST_CUT)

		def at(s, g, k=1.0):
			w, up, down, _ = T.radii(np.array([s]))[0]
			c, t = (np.array([np.interp(s, T.L, K[:, i]) for i in (0, 1)]) for K in (T.C, T.T))
			a, b = c + math.sin(g) * (up if math.sin(g) > 0 else down) * k * np.array([-t[1], t[0]])
			return self.hp(math.cos(g) * w * k, a, b)
		a, b = self.head_ab(V)
		Q = np.stack([V[:, 0], a, b], 1)
		s, v, _, R = T.coords(Q)
		turn = np.arctan2(v / np.where(v > 0, R[:, 1], R[:, 2]), V[:, 0] / R[:, 0]) % TAU
		return self.recast(V, F, (T(Q) < 0.06) & (s < cut), turn, at, cut)

	def smooth_beak(self, V, F):
		"""The same for the front of the beak, with points right on the lip line, so that the mouth is cut clean to the tip."""
		def size(a):
			top, low = (np.stack([np.interp(a, [q[0] for q in K], [q[i] for q in K]) for i in range(1, 5)]) for K in (UPPER, LOWER))
			lip = self.lip(a)
			return np.maximum(top[1], low[1]), top[0] + top[2] - lip, lip - low[0] + low[3], lip

		def at(s, g, k=1.0):
			a = np.array([BEAK_END - s])
			w, up, down, lip = (float(np.ravel(v)[0]) for v in size(a))
			return self.hp(math.cos(g) * w * k, float(a[0]), lip + math.sin(g) * (up if math.sin(g) > 0 else down) * k)
		a, b = self.head_ab(V)
		w, up, down, lip = size(a)
		h = b - lip
		turn = np.arctan2(h / np.where(h > 0, up, down), V[:, 0] / w) % TAU
		return self.recast(V, F, (V[:, 1] > 2.5) & (a > BEAK_END - BEAK_CUT), turn, at, BEAK_CUT, power=1.35, tip=0.1)

	def recast(self, V, F, off, turn, at, cut, rings=14, m=12, power=1.7, tip=0.16):
		"""Takes the points `off` out of the skin and goes on from there in even rings to a round tip. turn: the angle of each
		point round the middle line; at(s, angle, k): the point at s before the tip, k: share of the thickness there."""
		F = F[~off[F].any(1)]
		while True:
			edges = np.sort(F[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), 1)
			edges, uses = np.unique(edges, axis=0, return_counts=True)
			rim = np.unique(edges[uses == 1])
			flat = np.isin(F, rim).all(1)  # would lie across the cut
			if not flat.any():
				break
			F = F[~flat]
		rim = rim[np.argsort(turn[rim])]
		for g in np.arange(4) * math.pi / 2:  # points on the edges themselves and in the middle of the sides
			turn[rim[np.argmin(np.abs((turn[rim] - g + math.pi) % TAU - math.pi))]] = g
		rim = rim[np.argsort(turn[rim])]
		V[rim] = [at(cut - 0.05, g) for g in turn[rim]]
		out, more, row = list(V), [], rim.tolist()
		around = turn[rim]
		for q in np.linspace(1, 0, rings)[1:]:
			s = (cut - 0.05) * q ** power
			k = math.sqrt(max(1 - (1 - min(s / tip, 1)) ** 2, 0.004))
			angles = np.arange(m) * TAU / m
			ring = list(range(len(out), len(out) + m))
			out += [at(s, g, k) for g in angles]
			i = j = 0
			while i < len(row) or j < m:  # a belt of triangles between two rings, each side going on where it is behind
				p, c = row[i % len(row)], ring[j % m]
				if j == m or i < len(row) and around[(i + 1) % len(row)] + TAU * (i + 1 >= len(row)) <= angles[(j + 1) % m] + TAU * (j + 1 >= m):
					i += 1
					more.append((p, row[i % len(row)], c))
				else:
					j += 1
					more.append((p, ring[j % m], c))
			row, around = ring, angles
		more += [(row[0], row[i], row[i + 1]) for i in range(1, m - 1)]
		more = np.array(more)
		mid, n = np.array([at(cut - 0.05, 0), at(cut - 0.05, math.pi)]).mean(0), 0.0  # the new faces look outwards
		out = np.array(out)
		t = out[more]
		n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
		if ((t.mean(1) - mid) * n).sum() < 0:
			more = more[:, ::-1]
		return out, np.concatenate([F, more])

	@staticmethod
	def without_fins(F):
		"""Thinning out can pinch a fold of skin off into a tiny pocket that hangs on the skin by one edge, where four triangles
		meet. Closing up that edge sets the pocket free, and only the one large surface stays."""
		while True:
			F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
			_, twin, count = np.unique(np.sort(F, 1), axis=0, return_inverse=True, return_counts=True)
			F = F[count[twin.ravel()] == 1]  # two on the same three points: nothing between them
			edges, side, uses = np.unique(np.sort(F[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), 1), axis=0, return_inverse=True, return_counts=True)
			if (uses <= 2).all():
				break
			i, j = edges[np.argmax(uses)]
			F[F == j] = i
		order = np.argsort(side.ravel(), kind="stable")
		order = order[uses[side.ravel()[order]] == 2]
		a, b = order[::2] // 3, order[1::2] // 3
		_, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (len(F), len(F))), directed=False)
		return F[part == np.bincount(part).argmax()]

	def body_mesh(self):
		"""Thinning out folds a few triangles over on neck and face. There the points are smoothed and put back on the surface;
		where that is not enough, the shortest edge is closed up."""
		ob = super().body_mesh()
		V = np.array([v.co[:] for v in ob.data.vertices])
		every = [tuple(p.vertices) for p in ob.data.polygons]
		F = np.array([f for f in every if len(f) == 3 and self.kind[f[0]] == Z.BODY])
		rest = [f for f in every if self.kind[f[0]] != Z.BODY]
		F = self.without_fins(F)
		step = 1e-3 * np.eye(3)
		slope = lambda P: np.stack([self.sdf(P + e) - self.sdf(P - e) for e in step], 1) / 2e-3

		blade = (self.in_head(self.crest)(V) < 0.06) & (self.head_ab(V)[0] < -0.3) | (V[:, 1] > 2.5) & (self.head_ab(V)[0] > BEAK_END - BEAK_CUT)  # its edges are sharp by nature

		def folded():
			n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
			g = slope(V[F].mean(1))
			return ((n * g).sum(1) < 0.45 * _len(n) * _len(g)) & (V[F][:, :, 2].min(1) > 0.25) & (V[F][:, :, 1].min(1) > -1.9) & ~blade[F].any(1)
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
			F = self.without_fins(F)
		print(f"body: {int(bad.sum())} folded triangles left", flush=True)
		V, F = self.smooth_beak(*self.smooth_crest(V, F))
		new = len(V) - len(self.kind)
		self.kind, self.side = np.append(self.kind, [Z.BODY] * new), np.append(self.side, [""] * new)
		V[:, 2] = np.maximum(V[:, 2], 0)
		F = [tuple(f) for f in F.tolist()] + rest
		keep = np.unique([i for f in F for i in f])
		new = np.zeros(len(V), int)
		new[keep] = np.arange(len(keep))
		self.kind, self.side = self.kind[keep], self.side[keep]
		me = bpy.data.meshes.new("Body")
		me.from_pydata(V[keep].tolist(), [], [tuple(int(new[i]) for i in f) for f in F])
		ob.data = me
		return ob

	def build_mesh(self):
		ob = super().build_mesh()
		for k, p in enumerate(self.pieces):
			if "each" in p:
				self.fixed.update(zip(np.nonzero(self.kind == PIECE + k)[0].tolist(), p["each"]))
		return ob

	def paint_all(self, raster, variant):
		self.variant = variant  # the wings are painted like the skin next to them
		iris = self.COATS[variant]["iris"]
		return paint_eyes(self, super().paint_all(raster, variant), raster, iris, iris * 1.12, iris * (0.5, 0.5, 0.36), shadow=0.3)

	def cut_mouth(self, V, F):
		# A point of the skin moves to the corner of the mouth on each cheek, so that the cut begins right where the line ends.
		V, corner = [np.array(v, float) for v in V], self.LIP[0][0] + 0.004
		for sx in (-1, 1):
			x = np.linspace(0.02, 0.5, 400)
			line = np.stack([self.hp(sx * v, corner, float(self.lip(np.array([corner]))[0])) for v in x])
			at = line[np.nonzero(self.sdf(line) < 0)[0][-1]]
			i = int(np.argmin(_len(np.array(V) - at)))
			print(f"mouth: corner moved by {np.linalg.norm(V[i] - at):.3f}")
			V[i] = at
		V, F, skin = fit_lining(self, *super().cut_mouth(V, F))
		# The lip line reaches further back on one cheek than on the other: the two halves of the back wall meet here.
		n = len(self.rim)
		up, low = skin + 4 * n, skin + 9 * n
		ends = self.head_ab(self.rim[[0, -1]])[0]
		if abs(ends[0] - ends[1]) < 0.01:
			return V, F, skin
		q = (up, up + n - 1, low + n - 1, low)
		side = np.cross(V[q[2]] - V[q[0]], V[q[3]] - V[q[1]])[0]
		return V, F + [q if (side > 0) == (ends[1] < ends[0]) else q[::-1]], skin

	def detail(self, P):
		"""Face, crest, hands and feet keep more of their triangles."""
		a, b = self.head_ab(P)
		w = 1 - 0.68 * smoothstep(1.05, 0.7, np.hypot(a - 0.5, b + 0.15)) * smoothstep(-0.45, -0.25, a)
		w = np.minimum(w, smoothstep(0.03, 0.1, self.trunk(P)) * 0.2 + 0.6)
		w = np.where((self.in_head(self.crest)(P) < 0.06) & (a > -0.9), np.minimum(w, 0.32), w)
		Q = np.abs(P) * (1, 0, 0) + P * (0, 1, 1)
		joints = [(ARM["top"], 0.42), (ARM["joint"], 0.36)] + [((self.HIND["x"], *self.HIND[k]), 0.34) for k in ("knee", "ankle")]
		for at, r in joints:
			w = np.minimum(w, 0.42 + 0.6 * smoothstep(0.7 * r, r, _len(Q - at)))
		w = np.where(P[:, 1] < -2.1, np.where(P[:, 1] < -2.36, 0.1, 0.35), w)  # the stub of a tail
		w = np.where(a > 1.0, np.minimum(w, 0.42 - 0.16 * smoothstep(1.6, 2.8, a)), w)  # so thin a beak
		return np.where(P[:, 2] < 0.25, 0.36, w)

	def uv_scale(self, c):
		a, b = self.head_ab(c[None])
		if abs(a[0] - 0.45) < 0.65 and abs(b[0] + 0.15) < 0.6:
			return 1.9
		return 0.75 if a[0] < -0.4 and b[0] > 0.2 else 1.0  # the smooth crest

	# -- legs --
	def limb(self, leg):
		fresh = "D0" not in leg
		super().limb(leg)
		if fresh and not leg["front"]:  # hip, knee and a straight shin
			L = self.rig.length
			leg["shin"] = L[leg["lo"]] + L[leg["hk"]]
			leg["max"] = cat_legs.third(L[leg["up"]], leg["shin"], cat_legs.KNEE_MAX)
			leg["least"] = cat_legs.third(L[leg["up"]], leg["shin"], self.KNEE_MIN + 4)
		return leg

	def solve_back(self, basis, P, leg, F, theta):
		"""Two bones: the shin is stiff, and the sole stays flat until the foot rolls off its toes."""
		rig, up, lo, hk = self.rig, leg["up"], leg["lo"], leg["hk"]
		S = rig.frame0(P, up).translation.copy()
		over = max(0.0, (F - S).length - leg["max"])
		self.short = max(getattr(self, "short", 0.0), over)
		shift = (F - S).normalized() * over
		S = S + shift
		v = F - S
		a, b, d = rig.length[up], leg["shin"], v.length
		q = math.acos(max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d))))
		n = v.normalized()
		fwd = P["Hips"].to_3x3() @ rig.rest["Hips"].to_3x3().inverted() @ Vector((0, 1, 0))
		knee = S + a * (math.cos(q) * n + math.sin(q) * (fwd - fwd.dot(n) * n).normalized())
		self.aim(basis, P, up, knee - S, shift)
		self.aim(basis, P, lo, F - knee)
		basis[hk] = Matrix.Identity(4)
		P[hk] = rig.frame0(P, hk)

	def two_bones(self, basis, P, up, lo, F, bend, top):
		"""The elbow points back and out, as it does at rest."""
		leg = next(v for v in self.legs.values() if v["up"] == up)
		sh = leg["sh"]
		return super().two_bones(basis, P, up, lo, F, P[sh].to_3x3() @ self.rig.rest[sh].to_3x3().inverted() @ leg["pole"], top)

	def pose(self, clip, f):
		"""The wing tips hold their place while the arm swings below them; an arm that reaches forwards lifts its wing off the flank."""
		basis = super().pose(clip, f)
		if clip != "Squint":
			P = self.rig.fk(basis)
			for s, sx in SIDES.items():
				turned = (P[f"LegF{s}_Lower"] @ self.rig.rest[f"LegF{s}_Lower"].inverted()).to_quaternion()
				back = Quaternion().slerp(turned.inverted(), self.WING_STILL).to_matrix()
				ahead = math.degrees(math.asin(max(-1.0, min(1.0, (turned @ Vector((0, 0, -1))).y))))
				basis[f"Wing{s}1"] = self.rig.basis(f"Wing{s}1", back @ Rz(sx * self.WING_OUT * max(ahead, 0)))
				basis[f"Wing{s}2"] = self.rig.basis(f"Wing{s}2", Rx(-0.1 * ahead))
		return basis

	# -- paint --
	def smooth_skin(self, P, region):
		k = np.where(np.isin(region, WINGS), 0.42, 1.0) * (1 - self.once("crest", P, lambda: self.crest_place(P, region))[2])
		return k * (1 - self.horn(P, region))

	def in_face(self, P):
		return _len(P - self.hp(0, 2.0, 0)) < 2.5

	def paint(self, P, N, region, variant):
		"""The base draws the line of the mouth as wide as the head is long: here for a head of half the length."""
		long, self.HEAD_LONG = self.HEAD_LONG, 1.5
		try:
			return super().paint(P, N, region, variant)
		finally:
			self.HEAD_LONG = long

	def occlusion(self, P, N, reach=(0.06, 0.14, 0.3)):
		"""Measured from where P is: the middle of a large triangle lies a little under the exact surface, and would come out dark."""
		at, o = self.sdf(P), 0
		for d in reach:
			o = o + np.clip(1 - (self.sdf(P + N * d) - at) / d, 0, 1) / len(reach)
		return o * smoothstep(0.12, 0.03, at)  # nothing on the wings, which stand away from the body

	def horn(self, P, region):
		"""1 on the beak, passing into the skin of the face."""
		a, b = self.head_ab(P)
		return smoothstep(1.0, 1.35, a + 0.25 * (b + 0.3)) * np.isin(region, ["head", "jaw"])

	def pattern(self, P, N, region, C):
		s, h = self.along(P)
		a, b = self.head_ab(P)
		pied = C is self.COATS["Black"]
		big = self.once("big", P, lambda: fbm(P, 1.3, 3, 5) - 0.5)
		fine = self.once("fine", P, lambda: fbm(P, 4.2, 3, 6) - 0.5)
		limb = self.once("limbs", P, lambda: smoothstep(0.02, 0.3, self.trunk(P))) * ~np.isin(region, ["head", "jaw"])
		out = N[:, 0] * np.sign(P[:, 0])
		tone = (1 + 0.2 * big + 0.16 * fine)[:, None]
		# Trunk and neck: dark along the back, pale from throat to belly.
		up = h + 0.55 * big + 0.2 * fine
		col = mix(np.tile(C["hide"], (len(P), 1)), C["back"], smoothstep(0.1, 0.85, up))
		col = mix(col, C["belly"], 0.95 * smoothstep(-0.05, -0.7, up))
		# Limbs: the hide's colour, darker towards hands and feet, paler inside.
		leg = mix(np.tile(C["hide"], (len(P), 1)), C["back"], 0.55 * smoothstep(1.5, 0.3, P[:, 2] + 0.5 * big) + 0.3 * smoothstep(0.1, -0.9, N[:, 1]))
		leg = mix(leg, C["belly"], 0.5 * smoothstep(0.1, -0.9, out))
		col = mix(col, leg, limb) * tone
		# The face: pale below, darker over the brow, warmed by the crest's colour round the eye.
		face = mix(np.tile(C["hide"], (len(P), 1)), C["back"], 0.6 * smoothstep(0.0, 0.3, b + 0.2 * big))
		if pied:  # a black mask from the crest over brow and eye
			face = mix(face, C["crest"], 0.95 * smoothstep(-0.06, 0.1, b + 0.25 * a * (a > 0.4) - 0.1 + 0.25 * big + 0.12 * fine))
		face = mix(face, C["belly"], 0.95 * smoothstep(-0.12, -0.4, b + 0.25 * big + 0.1 * fine))
		m = C.get("mask", 0.35)  # how much of the crest's colour there is round the eye
		face = mix(face, C["crest"], m * smoothstep(0.34 + 0.12 * (m > 0.5), 0.12, np.hypot((a - 0.32) / 1.5, b - 0.06) + 0.1 * big + 0.05 * fine)) * tone
		col = mix(col, face, smoothstep(-0.1, 0.22, a + 0.4 * (b + 0.1)) * np.isin(region, ["head", "jaw"]))
		# The beak: pale horn, streaked along its length, dark at the tip and along its edges.
		k = self.horn(P, region)
		streak = noise3(np.stack([P[:, 0] * 11, a * 1.6, b * 15], 1) + 30) - 0.5
		g = mix(np.tile(C["beak"], (len(P), 1)), C["tip"], 0.95 * smoothstep(1.75, 3.05, a + 0.5 * streak))
		col = mix(col, g * (1 + 0.45 * streak)[:, None], k)
		# The crest: smooth horn in two tones, the second one a long flame from its root, with a dark upper edge and tip.
		r = self.once("crest", P, lambda: self.crest_place(P, region))
		if (r[2] > 0).any():
			u, v, on = r
			w = v + 0.5 * big + 0.25 * fine
			c = mix(np.tile(C["crest"], (len(P), 1)), C["crest2"], 0.92 * smoothstep(0.45, -0.35, w + 1.1 * smoothstep(0.75, 0.15, u)))
			c = mix(c, C["edge"], 0.92 * np.maximum(smoothstep(0.45, 0.95, w + 0.3 * fine), smoothstep(0.42, 0.12, u + 0.35 * big + 0.15 * fine)))
			grain = noise3(np.stack([P[:, 0] * 9, u * 5, v * 5], 1) + 50) - 0.5
			col = mix(col, c * (1 + 0.22 * grain + 0.2 * big)[:, None], on)
		m = np.isin(region, WINGS)
		if m.any():
			col[m] = self.wing_colour(P, region, C, big, fine)[m]
		return col

	def crest_place(self, P, region):
		"""(place from tip 0 to root 1, height across it -1..1, how much a point belongs to the crest)."""
		a, b = self.head_ab(P)
		Q = np.stack([P[:, 0], a, b], 1)
		s, v, _, R = self.crest.coords(Q)
		on = smoothstep(0.08, 0.0, self.crest(Q) + 0.05 * (fbm(P, 5, 2, 9) - 0.5)) * ~np.isin(region, WINGS) * smoothstep(0.62, 0.3, a)
		return s / self.crest.L[-1], v / np.maximum(R[:, 1], 0.02), on

	def wing_colour(self, P, region, C, big, fine):
		"""The finger in the arm's colour, the skin with long soft creases that run out from the hand, darker along its edges."""
		sail = (region == "sail").astype(float)
		u, t = self.wing_place(P, region)
		crease = noise3(np.stack([t * 7 + 40 * sail, u * 2.2, np.full(len(P), 3.0)], 1)) - 0.5
		vein = noise3(np.stack([t * 26 + 40 * sail, u * 3.5 + 0.8 * big, np.full(len(P), 8.0)], 1)) - 0.5
		skin = mix(np.tile(C["wing"], (len(P), 1)), C["hide"], np.clip(0.4 + 1.1 * crease, 0, 1) * smoothstep(0.98, 0.5, u))
		skin = mix(skin, C["dark"], np.clip(0.08 - 0.9 * crease, 0, 0.28)) * (1 + 0.35 * vein)[:, None]
		edge = np.maximum(smoothstep(0.86, 1.0, t + 0.08 * fine), 0.8 * sail * smoothstep(0.1, 0.0, u))
		skin = mix(skin, C["dark"], 0.55 * edge)
		finger = mix(np.tile(C["hide"], (len(P), 1)), C["back"], 0.35 + 0.45 * smoothstep(0.35, 0.9, u))
		c = mix(finger, skin, np.maximum(sail, smoothstep(0.02, 0.1, t)))
		return mix(c, C["dark"], 0.55 * (1 - sail) * smoothstep(0.72, 1.0, u + 0.25 * big)) * (1 + 0.25 * big + 0.15 * fine)[:, None]

	def lie(self, P, region):
		"""Few wrinkles on the wings."""
		U, A, share = super().lie(P, region)
		return U, A, np.where(np.isin(region, WINGS), 0.3, share)

	# -- motion --
	def act(self, A, T, clip, t, f):
		if clip in ("Run", "Flee"):  # a bound: the trunk rocks from the hind feet onto the hands and back
			fast = clip == "Flee"
			c = lambda at: math.cos(TAU * (t - at))
			rock = (8 if fast else 6) * c(0.24)
			A["Hips"][0] += rock
			A["Chest"][0] += 2 * c(0.4)
			self.spread(A, self.necks, 0, -0.75 * rock)
			A["Head"][0] += -0.25 * rock + 2 * c(0.5)
			T["Hips"].z += 0.05 * self.HIP * c(0.62)

	def m_startle(self, A, T, t, f):
		"""Rears on its hind legs with the arms spread, the furled wings lifting off its sides, and comes down again."""
		H = self.HIP
		q = lambda *p: spline(f, p)
		rear = q((0, 0), (4, -0.12), (12, 1), (17, 0.95), (23, 0.05), (27, -0.05), (33, 0))
		T["Hips"].z += H * q((0, 0), (4, -0.08), (11, 0.03), (17, 0.02), (24, -0.07), (33, 0))
		T["Hips"].y -= 0.1 * H * max(rear, 0)
		A["Hips"] = [27 * rear, 0, 0]
		A["Chest"] = [5 * rear, 0, 0]
		self.spread(A, self.necks, 0, -14 * rear + q((0, 0), (5, 8), (11, 0), (33, 0)))
		A["Head"] = [-10 * rear + q((0, 0), (11, 4), (17, -4), (23, 6), (33, 0)), q((0, 0), (9, 0), (13, 8), (18, -8), (23, 0), (33, 0)), 0]
		A["Jaw"][0] = -self.GAPE * q((0, 0), (5, 0.1), (11, 1), (18, 0.9), (24, 0.2), (29, 0), (33, 0))
		self.wag(A, 0, t, pitch=-60 * rear)
		self.breathe(T, 0.02 * H * q((0, 0), (6, 1), (13, -0.4), (22, 0.7), (33, 0)))

	def leg_target(self, clip, t, f, key, leg, P):
		if clip == "Startle":
			if not leg["front"]:
				return self.stance(P, leg)
			side = 1 if leg["ground"].x > 0 else -1
			up = spline(f, ((0, 0), (5, 0), (12, 1), (17, 1), (22.5, 0), (33, 0)))
			return self.air_follow(P, leg, dx=side * 0.62 * up, dy=-0.1 * up, dz=0.12 * up, pitch=-30 * up, blend=0.3)
		return super().leg_target(clip, t, f, key, leg, P)

	def self_check(self, clips=None, every=1):
		"""The base takes a point for inside when the nearest triangle faces away, which goes wrong behind a thin blade or in
		front of a toe: the nearest spot there is an edge between faces. So crest, wings, claws, beak and feet are tested here
		by winding number."""
		names = [p["name"] for p in self.pieces]
		for p in self.pieces:
			p["name"] = "tooth-" + p["name"]
		try:
			bad = super().self_check(clips, every)
		finally:
			for p, n in zip(self.pieces, names):
				p["name"] = n
		rest = np.array([v.co[:] for v in self.ob.data.vertices])
		body = self.kind == Z.BODY
		F = np.array([t for p in self.ob.data.polygons if max(self.kind[i] for i in p.vertices) in (Z.BODY, MOUTH)
			for t in ((p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1))])  # the skin, closed by the mouth's lining
		region = np.full(len(rest), "", object)
		region[body] = self.regions(rest[body])
		hard = np.array([k >= PIECE and names[k - PIECE] != "tongue" for k in self.kind])
		hard[hard] = self.sdf(rest[hard]) > 0.04  # not the roots, which sit in the skin
		for k, n in enumerate(names):
			if n.startswith("web"):  # nor the edge where the sail grows out of the flank, which may dip into it
				hard[np.nonzero(self.kind == PIECE + k)[0][self.web_mesh(1)[2][:, 0] == 0]] = False
		beak = np.isin(region, ["head", "jaw"]) & (np.abs(self.head_ab(rest)[0] - 0.2) > 0.8) & (self.head_ab(rest)[0] < BEAK_END - 0.12)  # and the crest, but not the points that meet at its tip
		own = beak | (region == "foot") & (rest[:, 2] < 0.42) & (rest[:, 2] > 0.1)
		idx = np.nonzero(hard | own)[0]
		part = lambda i: names[self.kind[i] - PIECE] if self.kind[i] >= PIECE else str(region[i])
		for clip in clips or [c for c in self.CLIPS if c != "Squint"]:
			hits = {}
			for f in range(0, self.CLIPS[clip] + 1, every):
				V = self.pose_verts(clip, f)
				tri = V[F]
				n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
				nv = np.zeros_like(V)
				for k in range(3):
					np.add.at(nv, F[:, k], n)
				P = V[idx] + 0.012 * nv[idx] / np.maximum(_len(nv[idx]), 1e-9)[:, None] * own[idx][:, None]
				a, b, c = (tri[None, :, k].astype(np.float32) - P[:, None].astype(np.float32) for k in range(3))
				la, lb, lc = (np.sqrt((v * v).sum(-1)) for v in (a, b, c))
				det = (a * np.cross(b, c)).sum(-1)
				den = la * lb * lc + (a * b).sum(-1) * lc + (b * c).sum(-1) * la + (c * a).sum(-1) * lb
				for i in idx[np.abs(np.arctan2(det, den).sum(1) / TAU) > 0.6]:
					hits.setdefault(part(i), []).append(f)
			for n, fs in hits.items():
				bad.append(f"{clip}: {n} is inside the body in frames {sorted(set(fs))}")
		print("\n".join("  WRONG " + b for b in bad) if bad else f"  {len(idx)} points of crest, wings, claws, beak and feet stay outside the skin", flush=True)
		return bad

	def view(self, name):
		"""The whole animal, wing tips and all."""
		c = np.array([0, 0.9, 3.05])
		d = dict(side=(1, 0.02, 0.06), q=(0.72, 0.75, 0.3), front=(0.02, 1, 0.12), top=(0.05, 0.05, 1), back=(0.6, -0.75, 0.35))[name]
		return Z.camera(tuple(c + unit(d) * 13.2), tuple(c), lens=42)


if __name__ == "__main__":
	main(Pteranodon)
