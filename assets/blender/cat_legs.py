"""Legs and gaits of the big cats (lion, lioness, cheetah), on top of zone6_common.py's pipeline.

CatLegs is a mixin: put it first in the class line (`class Lion(CatLegs, Zone9Animal, BigCat)`), give it a leg
shape and a gait style, and call three methods:

    CAT, GAIT = cat_legs.LION, cat_legs.LION_GAITS                              # or LIONESS, CHEETAH, CHEETAH_GAITS
    CLIPS, GAITS0 = cat_legs.clips(GAIT, {...}), cat_legs.gaits(GAIT)           # (GAITS where a species has no scale K)
    bones():  B.update(self.leg_bones())                                        # after the trunk's bones, design units
    parts():  self.leg_parts(add)                                               # every leg, shoulder and haunch part
    body():   if clip in self.GAIT: return self.gait_body(clip, t)

What it adds to the shared rig:
  * the hind leg has a knee and a hock: LegB*_Upper hip to knee, _Lower knee to hock, _Hock hock to the ball of the
    foot, _Hoof the paw. Knee and hock open and fold together, as in a real cat, whose muscles couple them;
  * the shoulder blade is a bone (LegF*_Shoulder under Chest) that swings after its foreleg. It rides up under the weight
    and sinks when the leg reaches, just so far that the elbow hardly moves: the foreleg stands like a column;
  * the paws roll off their toes and come down with the speed of the ground, so nothing jerks at lift-off or touch-down;
  * the trunk is posed by the pitch of pelvis and ribs in the world and by the heights of ribs and hips; the loin bends as
    it must between them. So the back can round without the rump sinking, while the chest and the head stay level.

What makes a gait look at ease (and pained when it is off): the stance leg stays open and hardly changes, only the swing
leg folds; the paw stays flat until the last quarter of the stance; hips and withers keep their standing height; each hip
goes forwards with its own leg, and the trunk leans over the legs that stand. A stride the legs can't reach shows up as a
low trunk and elbows and knees at their limits.

Angles: + lifts the front end (nose, toes).
"""

from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix, Vector
from zone6_common import (SIDES, TAU, Animal, Rx, Ry, Rz, _len, rot2, rot_x, sd_ellipsoid,
	sd_roundcone, smoothstep, unit)

FRONTS, BACKS = ("FL", "FR"), ("BL", "BR")
KNEE_MAX, HOCK_MAX, ELBOW_MAX = 156, 164, 168  # degrees: the straightest a joint gets


def smax(a, b, k):
	return max(a, b) + max(k - abs(a - b), 0.0) ** 2 / (4 * k)


def third(a, b, deg):
	"""The side opposite the angle `deg` between sides a and b."""
	return math.sqrt(a * a + b * b - 2 * a * b * math.cos(math.radians(deg)))


def curve(x, keys, period=1.0):
	"""Smooth loop through (x, value) keys that never overshoots them (monotone cubic)."""
	keys = sorted(keys)
	x = keys[0][0] + (x - keys[0][0]) % period
	n = len(keys)
	at = lambda j: (keys[j % n][0] + period * (j // n), keys[j % n][1])
	i = max(j for j in range(n) if keys[j][0] <= x)
	(x0, y0), (x1, y1) = at(i), at(i + 1)
	h = x1 - x0

	def slope(j):
		(a, p), (b, q), (c, r) = at(j - 1), at(j), at(j + 1)
		d0, d1 = (q - p) / (b - a), (r - q) / (c - b)
		if d0 * d1 <= 0:
			return 0.0
		w0, w1 = 2 * (c - b) + (b - a), (c - b) + 2 * (b - a)
		return (w0 + w1) / (w0 / d0 + w1 / d1)
	m0, m1, u = slope(i) * h, slope(i + 1) * h, (x - x0) / h
	return ((2 * u - 3) * u * u + 1) * y0 + ((u - 2) * u + 1) * u * m0 + (3 - 2 * u) * u * u * y1 + (u - 1) * u * u * m1


def wave(t, mean, *parts):
	"""mean + the sum of size * cos(turns a loop, peak at `at`)."""
	return mean + sum(a * math.cos(TAU * n * (t - at)) for n, a, at in parts)


# ---------------------------------------------------------------------------
# Leg shapes, in each species' design units: (y, z) of the joints, radii of the muscles
# ---------------------------------------------------------------------------

LION = dict(
	x=0.4,
	front=dict(blade=(0.74, 2.84), top=(1.12, 2.2), joint=(0.74, 1.5), foot=(0.87, 0.4), ground=1.0),
	back=dict(top=(-1.32, 2.38), knee=(-1.02, 1.48), joint=(-1.62, 0.68), foot=(-1.53, 0.2), ground=-1.43),
	haunch=(0.31, 0.62, 0.73), haunch_x=0.34, thigh=(0.42, 0.28), ham=(0.33, 0.19), calf=(0.235, 0.125), shin=(0.2, 0.125),
	heel=(0.1, 0.07), cannon=(0.128, 0.14), back_paw=(0.255, 0.32, 0.18),
	blade=(0.15, 0.36, 0.3), shoulder=(0.25, 0.42, 0.64), shoulder_x=0.4, triceps=(0.2, 0.35, 0.42), arm=(0.27, 0.21), elbow=0.145,
	forearm=(0.24, 0.27, 0.42), bone=(0.205, 0.16), wrist=(0.175, 0.19, 0.16), front_paw=(0.28, 0.345, 0.19), toe=0.108)
LIONESS = dict(LION,
	haunch=(0.285, 0.6, 0.71), haunch_x=0.325, thigh=(0.39, 0.25), ham=(0.31, 0.17), calf=(0.215, 0.112), shin=(0.18, 0.112),
	heel=(0.092, 0.063), cannon=(0.115, 0.128), back_paw=(0.232, 0.305, 0.168),
	shoulder=(0.235, 0.4, 0.62), shoulder_x=0.38, triceps=(0.18, 0.33, 0.4), arm=(0.245, 0.185), elbow=0.13,
	forearm=(0.21, 0.24, 0.4), bone=(0.182, 0.143), wrist=(0.155, 0.17, 0.15), front_paw=(0.25, 0.325, 0.176), toe=0.1)
CHEETAH = dict(  # the flesh is drawn in cheetah.py's own leg_parts; thigh and front_paw still scale the engine's sizes
	x=0.24,
	front=dict(blade=(0.92, 2.8), top=(1.36, 2.1), joint=(1.03, 1.52), foot=(1.13, 0.34), ground=1.25),
	back=dict(top=(-1.32, 2.36), knee=(-1.08, 1.54), joint=(-1.7, 0.76), foot=(-1.57, 0.17), ground=-1.48),
	thigh=(0.26, 0.165), front_paw=(0.15, 0.22, 0.13), back_paw=(0.14, 0.21, 0.125), toe=0.075)


# ---------------------------------------------------------------------------
# Gaits. exc, lift, centre and the body's y and z are in design units, angles in degrees.
#   paw, pair, elbow, load: keys along a leg's own loop: 0 to 1 the stance, 1 to 2 the swing. paw: its pitch; pair: how much
#   wider the hock stands open than the knee; elbow: its angle, kept by the sliding blade; load: how strictly.
#   lift: how high the toes swing; over: the higher, the less a foot runs on past the front end of its stroke, trail: past
#   the back end; centre: the stroke's middle; track: how far in from the hip or shoulder the paw is set down; wide: how far out it swings.
#   pelvis, ribs: their pitch in the world; y, z: where the ribs hang; hip: the height of the hips (0: as when standing).
# Phases are touch-downs.
# ---------------------------------------------------------------------------

LION_GAITS = {
	"Walk": dict(frames=30, duty=0.65, exc=2.2, phase={"BL": 0.0, "FL": 0.21, "BR": 0.5, "FR": 0.71},
		back=dict(lift=0.1, over=4, trail=3, centre=-0.06, track=-0.03,
			paw=[(0, 4), (0.1, 0), (0.74, 0), (0.88, -11), (1, -34), (1.25, -58), (1.62, -28), (1.95, 3)],
			pair=[(0, 6), (0.35, -2), (0.7, 4), (1, 14), (1.35, 14), (1.8, 8)]),
		front=dict(lift=0.1, over=4, trail=3, centre=-0.08, track=0.11,
			paw=[(0, 5), (0.1, 0), (0.76, 0), (0.9, -14), (1, -38), (1.28, -72), (1.63, -42), (1.95, 5)],
			elbow=[(0, 150), (0.3, 144), (0.75, 146), (1, 142), (1.4, 120), (1.8, 146)], load=[(0, 1), (1, 1), (1.45, 0.4)]),
		body=dict(z=(-0.03, (2, 0.018, 0.06)), hip=(0.0, (2, 0.02, 0.33)), ribs=(0,), pelvis=(0, (2, 0.5, 0.05)), roll=3.5, yaw=5, sway=0.04, neck=-12, head=11)),
	"Run": dict(frames=16, duty=0.32, exc=2.45, phase={"BL": 0.0, "BR": 0.1, "FL": 0.38, "FR": 0.49},
		back=dict(lift=0.32, early=0.8, soft=1.2, over=8, trail=4, centre=0.0, track=-0.14, wide=0.17,
			paw=[(0, 4), (0.12, 0), (0.55, 0), (0.8, -18), (1, -48), (1.25, -80), (1.6, -50), (1.9, 4)],
			pair=[(0, 4), (0.4, -8), (0.75, 4), (1, 10), (1.4, 16), (1.8, 6)]),
		front=dict(lift=0.36, early=0.7, soft=1.2, over=5, centre=-0.17, track=0.09,
			paw=[(0, 5), (0.12, 0), (0.58, 0), (0.82, -18), (1, -48), (1.25, -92), (1.58, -60), (1.88, 5)],
			elbow=[(0, 150), (0.4, 138), (0.8, 146), (1, 140), (1.4, 110), (1.8, 148)], load=[(0, 1), (1, 1), (1.35, 0.3), (1.75, 1)]),
		body=dict(pelvis=(4, (1, 12, 0.94)), ribs=(-1, (1, 4.5, 0.27)), tuck=(0.06, (1, 0.1, 0.94)), y=(0, (1, 0.04, 0.95)),
			z=(-0.03, (1, 0.06, 0.1)), hip=(0.03, (1, 0.06, 0.62)), roll=2, yaw=2, neck=-8, head=7, tail=-16)),
	"Flee": dict(frames=13, duty=0.29, exc=2.6, phase={"BL": 0.0, "BR": 0.09, "FL": 0.4, "FR": 0.5},
		back=dict(lift=0.38, early=0.8, soft=1.2, over=8, trail=4, centre=0.03, track=-0.14, wide=0.17,
			paw=[(0, 4), (0.12, 0), (0.55, 0), (0.8, -20), (1, -52), (1.25, -86), (1.6, -54), (1.9, 4)],
			pair=[(0, 4), (0.4, -10), (0.75, 4), (1, 12), (1.4, 18), (1.8, 6)]),
		front=dict(lift=0.42, early=0.7, soft=1.2, over=5, centre=-0.22, track=0.09,
			paw=[(0, 5), (0.12, 0), (0.58, 0), (0.82, -20), (1, -52), (1.25, -98), (1.58, -64), (1.88, 5)],
			elbow=[(0, 150), (0.4, 136), (0.8, 146), (1, 140), (1.4, 106), (1.8, 148)], load=[(0, 1), (1, 1), (1.35, 0.3), (1.75, 1)]),
		body=dict(pelvis=(5, (1, 15, 0.94)), ribs=(-2, (1, 4.5, 0.27)), tuck=(0.06, (1, 0.13, 0.94)), y=(0, (1, 0.05, 0.95)),
			z=(-0.04, (1, 0.06, 0.1)), hip=(0.03, (1, 0.07, 0.62)), roll=2, yaw=2, neck=-14, head=12, tail=-24)),
}

# The cheetah's rotary gallop: hind left, hind right, stretched flight, front right, front left, gathered flight.
CHEETAH_GAITS = {
	"Walk": dict(frames=27, duty=0.63, exc=2.25, phase={"BL": 0.0, "FL": 0.22, "BR": 0.5, "FR": 0.72},
		back=dict(lift=0.12, over=4, trail=3, centre=0.03, track=0.03,
			paw=[(0, 4), (0.1, 0), (0.72, 0), (0.87, -12), (1, -36), (1.25, -64), (1.62, -32), (1.95, 3)],
			pair=[(0, 6), (0.35, -2), (0.7, 4), (1, 12), (1.35, 16), (1.8, 8)]),
		front=dict(lift=0.12, over=4, trail=3, centre=-0.14, track=0.05,
			paw=[(0, 5), (0.1, 0), (0.75, 0), (0.9, -15), (1, -40), (1.28, -80), (1.63, -46), (1.95, 5)],
			elbow=[(0, 153), (0.3, 148), (0.75, 150), (1, 146), (1.4, 116), (1.8, 150)], load=[(0, 1), (1, 1), (1.45, 0.4)]),
		body=dict(z=(-0.03, (2, 0.018, 0.06)), hip=(0.005, (2, 0.022, 0.33)), ribs=(0,), pelvis=(0, (2, 0.6, 0.05)), roll=4.5, yaw=6, sway=0.03, neck=-20, head=16)),
	"Run": dict(frames=13, duty=0.25, exc=2.5, phase={"BL": 0.0, "BR": 0.09, "FR": 0.45, "FL": 0.55},
		back=dict(lift=0.42, early=0.8, soft=1.2, over=8, trail=2.8, centre=-0.02, track=-0.08, wide=0.12,
			paw=[(0, 4), (0.12, 0), (0.6, 0), (0.82, -14), (1, -44), (1.22, -86), (1.6, -56), (1.9, 4)],
			pair=[(0, 4), (0.4, -10), (0.75, 4), (1, 10), (1.2, 10), (1.5, 20), (1.8, 6)]),
		front=dict(lift=0.5, early=0.7, soft=1.2, over=4.3, trail=5, centre=-0.38, track=0.05,
			paw=[(0, 5), (0.12, 0), (0.6, 0), (0.83, -15), (1, -46), (1.22, -98), (1.58, -66), (1.88, 5)],
			elbow=[(0, 152), (0.4, 138), (0.8, 148), (1, 142), (1.4, 104), (1.8, 150)], load=[(0, 1), (1, 1), (1.35, 0.3), (1.75, 1)]),
		body=dict(pelvis=(4, (1, 17, 0.93)), ribs=(-2, (1, 5, 0.27)), tuck=(0.04, (1, 0.15, 0.93)), y=(0, (1, 0.05, 0.93)),
			z=(-0.07, (1, 0.04, 0.12), (2, 0.03, 0.88)), hip=(0.02, (1, 0.04, 0.65), (2, 0.045, 0.9)), roll=1.5, yaw=2, neck=-12, head=11, tail=-16)),
	"Flee": dict(frames=11, duty=0.21, exc=2.7, phase={"BL": 0.0, "BR": 0.08, "FR": 0.45, "FL": 0.54},
		back=dict(lift=0.48, early=0.8, soft=1.2, over=8, trail=3.5, centre=-0.02, track=-0.08, wide=0.12,
			paw=[(0, 4), (0.12, 0), (0.55, 0), (0.8, -20), (1, -56), (1.22, -94), (1.6, -60), (1.9, 4)],
			pair=[(0, 4), (0.4, -10), (0.75, 4), (1, 10), (1.2, 10), (1.5, 22), (1.8, 6)]),
		front=dict(lift=0.56, early=0.7, soft=1.2, over=5, trail=5, centre=-0.38, track=0.05,
			paw=[(0, 5), (0.12, 0), (0.58, 0), (0.82, -20), (1, -56), (1.22, -106), (1.58, -70), (1.88, 5)],
			elbow=[(0, 152), (0.4, 136), (0.8, 148), (1, 142), (1.4, 100), (1.8, 150)], load=[(0, 1), (1, 1), (1.35, 0.3), (1.75, 1)]),
		body=dict(pelvis=(5, (1, 20, 0.93)), ribs=(-3, (1, 5.5, 0.26)), tuck=(0.04, (1, 0.18, 0.93)), y=(0, (1, 0.07, 0.93)),
			z=(-0.09, (1, 0.045, 0.12), (2, 0.035, 0.88)), hip=(0.02, (1, 0.05, 0.65), (2, 0.055, 0.9)), roll=1.5, yaw=2, neck=-14, head=13, tail=-18)),
}


def clips(gaits, base):
	"""The clip lengths `base` with the gaits' own."""
	return dict(base, **{c: g["frames"] for c, g in gaits.items()})


def gaits(table):
	"""The gaits in the form the pipeline's checks and speeds read (GAITS or GAITS0)."""
	return {c: dict(duty=g["duty"], exc=g["exc"], lift=g["back"]["lift"], flex=0, phase=g["phase"]) for c, g in table.items()}


class CatLegs(Animal):
	CAT: dict = LION
	GAIT: dict = LION_GAITS
	SLIDE = 0.2  # how far a shoulder blade rides up or down (design units)

	# -- shape --
	def leg_bones(self):
		"""{bone: (head, tail, parent)} of all four legs, design units, parents first."""
		C, F, H, B = self.CAT, self.CAT["front"], self.CAT["back"], {}
		for s, sx in SIDES.items():
			x = sx * C["x"]
			chain = [("Shoulder", F["blade"], F["top"]), ("Upper", F["top"], F["joint"]), ("Lower", F["joint"], F["foot"]), ("Hoof", F["foot"], (F["ground"], 0.0))]
			par = "Chest"
			for n, a, b in chain:
				B[f"LegF{s}_{n}"] = ((x, *a), (x, *b), par)
				par = f"LegF{s}_{n}"
			chain = [("Upper", H["top"], H["knee"]), ("Lower", H["knee"], H["joint"]), ("Hock", H["joint"], H["foot"]), ("Hoof", H["foot"], (H["ground"], 0.0))]
			par = "Hips"
			for n, a, b in chain:
				B[f"LegB{s}_{n}"] = ((x, *a), (x, *b), par)
				par = f"LegB{s}_{n}"
		return B

	def leg_w(self, key):
		"""P -> weights of the leg's bones: every part of a leg shares this field, so the skin bends in one place, across
		the plane that halves each joint."""
		C = self.CAT
		front = key[0] == "F"
		L = C["front" if front else "back"]
		names = [f"Leg{key}_{n}" for n in (("Shoulder", "Upper", "Lower", "Hoof") if front else ("Upper", "Lower", "Hock", "Hoof"))]
		pts = [np.array(L[n]) for n in (("blade", "top", "joint", "foot") if front else ("top", "knee", "joint", "foot"))] + [np.array((L["ground"], 0.0))]
		k = C["thigh"][1] / 0.2
		wide = (0.42, 0.24 * k, 0.17 * k) if front else (0.3 * k, 0.17 * k, 0.14 * k)

		def f(P):
			q = P[:, 1:]
			w, left = {}, np.ones(len(P))
			for i, r in enumerate(wide):
				n = unit(unit(pts[i + 1] - pts[i]) + unit(pts[i + 2] - pts[i + 1]))
				past = smoothstep(-r, r, (q - pts[i + 1]) @ n)
				w[names[i]] = left * (1 - past)
				left = left * past
			w[names[3]] = left
			if front:  # the shoulder's skin slides over the ribs, less so near the spine
				own = 0.35 + 0.5 * smoothstep(2.75, 2.3, P[:, 2]) + 0.15 * smoothstep(2.0, 1.75, P[:, 2])
			else:
				own = 0.12 + 0.88 * smoothstep(L["top"][1] + 0.3, L["knee"][1] + 0.22, P[:, 2] - 0.18 * (P[:, 1] - L["top"][0]))
			w = {b: v * own for b, v in w.items()}
			w["Chest" if front else "Hips"] = 1 - own
			return w
		return f

	def leg_parts(self, add):
		"""Every part of the legs. add(name, sdf, blend, weights, region) takes design units."""
		C, F, H = self.CAT, self.CAT["front"], self.CAT["back"]

		def ell(c, r, rot=None):
			return lambda P: sd_ellipsoid(P, c, r, rot)

		def cone(a, b, r1, r2):
			return lambda P: sd_roundcone(P, a, b, r1, r2)
		def low(f):
			"""The same muscle below z = 2, a hair fuller: painted as leg, so the pale belly paint stops above it. It ends softly:
			a step in the skin would leave torn faces."""
			return lambda P: f(P) - 0.012 + 0.07 * smoothstep(1.85, 2.1, P[:, 2])
		k = C["thigh"][1] / 0.2
		mid = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
		off = lambda p, dy, dz: (p[0] + dy, p[1] + dz)
		for s, sx in SIDES.items():
			x = sx * C["x"]
			at = lambda p, dx=0.0: (x + sx * dx, *p)
			# Behind: a full haunch, a thigh forward to the knee, the calf back to a sharp hock, a long upright foot.
			w = self.leg_w("B" + s)
			hip, knee, hock, ball = H["top"], H["knee"], H["joint"], H["foot"]
			haunch = ell((sx * C["haunch_x"], hip[0] - 0.05, hip[1] - 0.2), C["haunch"], rot_x(10))
			add("haunch" + s, haunch, 0.14, w, "torso")
			add("haunchlow" + s, low(haunch), 0.02, w, "leg")
			add("thigh" + s, cone((sx * C["haunch_x"] * 1.06, *off(hip, 0.06, -0.12)), at(off(knee, -0.05, 0.04)), *C["thigh"]), 0.14, w, "leg")
			add("ham" + s, cone((sx * C["haunch_x"], *off(hip, -0.3 * k, -0.2)), at(off(mid(knee, hock, 0.24), -0.03, 0.06)), *C["ham"]), 0.13 * k, w, "leg")
			add("knee" + s, ell(at(off(knee, 0.01, 0.02)), (0.17 * k, 0.17 * k, 0.21 * k), rot_x(20)), 0.1 * k, w, "leg")
			add("calf" + s, cone(at(off(knee, -0.12 * k, -0.02)), at(off(mid(knee, hock, 0.72), -0.01, 0.045)), *C["calf"]), 0.08 * k, w, "leg")
			add("shin" + s, cone(at(knee), at(hock), *C["shin"]), 0.08 * k, w, "leg")
			add("heel" + s, cone(at(off(hock, -0.03 * k, 0.0)), at(off(hock, -0.115 * k, 0.12 * k)), *C["heel"]), 0.05 * k, w, "leg")
			add("tendon" + s, cone(at(off(hock, -0.105 * k, 0.12 * k)), at(off(mid(knee, hock, 0.5), -0.09 * k, 0.05)), C["heel"][1] * 0.85, C["heel"][1] * 1.4), 0.09 * k, w, "leg")
			add("cannon" + s, cone(at(hock), at(ball), *C["cannon"]), 0.05 * k, w, "leg")
			# In front: the blade under the withers, the point of the shoulder, an elbow against the ribs, a straight forearm.
			w = self.leg_w("F" + s)
			blade, top, elbow, wrist = F["blade"], F["top"], F["joint"], F["foot"]
			add("blade" + s, ell((sx * C["x"] * 0.5, *off(mid(blade, top, 0.12), 0.06, -0.03)), C["blade"], rot_x(-24)), 0.14, w, "torso")
			shoulder = ell((sx * C["shoulder_x"], *off(mid(blade, top, 0.9), -0.04, -0.1)), C["shoulder"], rot_x(-20))
			add("shoulder" + s, shoulder, 0.13, w, "torso")
			add("shoulderlow" + s, low(shoulder), 0.02, w, "leg")
			add("triceps" + s, ell((sx * C["shoulder_x"], *off(mid(top, elbow, 0.55), -0.12, 0.03)), C["triceps"], rot_x(22)), 0.17, w, "leg")
			add("arm" + s, cone(at(off(top, 0, -0.1)), at(elbow), *C["arm"]), 0.14, w, "leg")
			add("elbow" + s, cone(at(off(elbow, -0.05 * k, 0.02)), at(off(elbow, -0.2 * k, 0.1 * k)), C["elbow"], C["elbow"] * 0.58), 0.08, w, "leg")
			add("forearm" + s, ell(at(off(mid(elbow, wrist, 0.24), 0.02, 0), 0.02), C["forearm"], rot_x(9)), 0.08, w, "leg")
			add("bone" + s, cone(at(elbow), at(wrist), *C["bone"]), 0.06, w, "leg")
			add("wrist" + s, ell(at(off(wrist, -0.01, 0.03)), C["wrist"]), 0.05, w, "leg")
			add("pastern" + s, cone(at(wrist), at((F["ground"] - 0.03, 0.17)), C["bone"][1], C["bone"][1]), 0.05, w, "leg")
			for fb, L, r in (("F", F, C["front_paw"]), ("B", H, C["back_paw"])):
				w, g, t = self.leg_w(fb + s), L["ground"], C["toe"]
				add("paw" + fb + s, ell(at((g + 0.02 * k, r[2] * 0.88)), r), 0.05 * k, w, "paw")
				for i in (-1.5, -0.5, 0.5, 1.5):
					toe = (t * 0.63, t * 1.2, t * 1.12)
					add(f"toe{fb}{s}{i}", ell((x + i * t * r[0] / C["front_paw"][0], g + r[1] * 0.8 - t * 0.5 * abs(i), t * 1.08), toe), 0.3 * t, w, "paw")

	# -- the legs' measures, once the rig stands --
	def limb(self, leg):
		if "D0" not in leg:
			rest = lambda n: self.rig.rest[n].translation
			key = leg["key"]
			if leg["front"]:
				leg["sh"] = f"Leg{key}_Shoulder"
				leg["mid"] = leg["lo"]
				S, F = rest(leg["up"]), leg["fet"]
				leg["max"] = third(self.rig.length[leg["up"]], self.rig.length[leg["lo"]], ELBOW_MAX)
			else:
				leg["hk"] = f"Leg{key}_Hock"
				S, F, J = rest(leg["up"]), leg["fet"], rest(leg["hk"])
				leg["shank"] = third(self.rig.length[leg["up"]], self.rig.length[leg["lo"]], KNEE_MAX)
				leg["fold"] = third(self.rig.length[leg["up"]], self.rig.length[leg["lo"]], 38)
				leg["max"] = third(leg["shank"], self.rig.length[leg["hk"]], HOCK_MAX)
				leg["pair0"] = self.pair(leg, (F - S).length, math.atan2(F.y - J.y, J.z - F.z) - math.atan2(F.y - S.y, S.z - F.z))
			leg["S0"], leg["D0"] = S.copy(), (F - S).length
			leg["dir0"] = math.atan2(F.y - S.y, S.z - F.z)
		return leg

	def reach(self, leg):
		return self.limb(leg)["max"] * 0.997 + (0.6 * self.SLIDE * self.K if leg["front"] else 0)

	# -- feet --
	def roll(self, leg, th):
		"""Where the ankle goes, (y, z) from where it rests, when the paw rolls by th over the edge of its sole, without
		slipping: over the toes (th < 0) or the heel."""
		if "sole" not in leg:
			V, g = np.array([v.co[:] for v in self.ob.data.vertices]), leg["ground"]
			mine = (V[:, 2] < leg["fet"].z) & (V[:, 0] * g.x > 0) & (np.abs(V[:, 1] - g.y) < 1.6 * self.SOLE)
			Q, leg["sole"] = V[mine][:, 1:], {}
			for d in (-1, 1):  # the paw's outline from the edge of the sole upwards, and how far it has rolled at each point
				q = Q * (-d, 1)
				at = q[q[:, 1] < q[:, 1].min() + 0.004]
				run = [at[at[:, 0].argmax()]]
				while True:
					e = q - run[-1]
					on = (e[:, 0] > 1e-5) & (e[:, 1] > -1e-5)
					if not on.any():
						break
					run.append(q[on][np.argmin(e[on, 1] / e[on, 0])])
				run = np.array(run)
				run[0, 1] = q[:, 1].min()
				far = run[0, 0] + np.concatenate([[0], np.cumsum(_len(np.diff(run, axis=0)))])
				leg["sole"][d] = run * (-d, 1), far * -d
		run, far = leg["sole"][1 if th > 0 else -1]
		c, s = math.cos(th), math.sin(th)
		z = run[:, 0] * s + run[:, 1] * c
		i = int(z.argmin())
		F = leg["fet"]
		r = rot2((F.y, F.z), th)
		return Vector((r[0] - (run[i, 0] * c - run[i, 1] * s) + far[i] - F.y, r[1] - z[i] - F.z))

	def gait_target(self, clip, g, leg, t, P):
		"""Where the ankle is and how the paw is pitched. The edge of the sole is led along the stroke and the swing; the paw
		rolls over it."""
		G = self.GAIT[clip]
		L = G["front" if leg["front"] else "back"]
		k, duty, E = self.K, g["duty"], g["exc"]
		u = (t - g["phase"][leg["key"]]) % 1.0
		x = u / duty if u < duty else 1 + (u - duty) / (1 - duty)
		th = math.radians(self.leg_curve(L["paw"], x, duty))
		mid = L["centre"] * k
		side = 1 if leg["ground"].x > 0 else -1
		if x < 1:
			y, z, wide = E * (0.5 - x), 0.0, 0.0
		else:
			s, n, m = x - 1, L["over"], L.get("trail", L["over"])
			go = s * s * s * (s * (6 * s - 15) + 10)
			V = E * (1 - duty) / duty  # it leaves and meets the ground at the ground's own speed
			y = -E / 2 + E * go - V * s * (1 - s) ** m + V * (1 - s) * s ** n
			z = L["lift"] * k * math.sin(math.pi * s ** L.get("early", 0.85)) ** L.get("soft", 1.5)
			wide = L.get("wide", 0.0) * k * math.sin(math.pi * s ** 1.6) ** 2 * side  # round the forepaws, late in the swing
		r = self.roll(leg, th)
		F = leg["fet"] + Vector((wide - side * L.get("track", 0.0) * k, y + mid + r[0], z + r[1]))
		if leg["front"]:
			leg["hold"] = self.leg_curve(L["elbow"], x, duty), self.leg_curve(L["load"], x, duty)
		else:
			leg["pair"] = math.radians(self.leg_curve(L["pair"], x, duty))
		return F, th

	@staticmethod
	def leg_curve(keys, x, duty):
		"""Keys in (stance 0..1, swing 1..2) read at x, smooth in time."""
		to = lambda v: v * duty if v <= 1 else duty + (v - 1) * (1 - duty)
		return curve(to(x), [(to(a), v) for a, v in keys])

	def aim(self, basis, P, bone, to, shift=None):
		"""Point `bone` along `to`, by the shortest turn from where its parent leaves it."""
		M = self.rig.frame0(P, bone)
		r3 = M.to_3x3()
		q = (r3 @ Vector((0, 1, 0))).rotation_difference(to.normalized())
		B = (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		if shift is not None:
			B.translation = r3.inverted() @ shift
		basis[bone], P[bone] = B, M @ B

	def two_bones(self, basis, P, up, lo, F, bend, top):
		"""Bones `up` and `lo` from their joint to F, the middle joint towards `bend`. No straighter than `top` long: what is
		missing, the first joint gives."""
		S = self.rig.frame0(P, up).translation.copy()
		L1, L2 = self.rig.length[up], self.rig.length[lo]
		d = (F - S).length
		over = max(0.0, d - top)
		self.short = max(getattr(self, "short", 0.0), over)
		shift = (F - S).normalized() * over
		S, d = S + shift, max(d - over, abs(L1 - L2) + 1e-4)
		dn = (F - S).normalized()
		a = math.acos(max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		pole = (bend - bend.dot(dn) * dn).normalized()
		J = S + dn * L1 * math.cos(a) + pole * L1 * math.sin(a)
		self.aim(basis, P, up, J - S, shift)
		self.aim(basis, P, lo, F - J)
		return a

	def solve_leg(self, basis, P, leg, F, theta):
		self.limb(leg)
		(self.solve_front if leg["front"] else self.solve_back)(basis, P, leg, F, theta)
		ho = leg["ho"]
		M = self.rig.frame0(P, ho)
		want = Matrix.Rotation(theta, 3, "X") @ self.rig.rest[ho].to_3x3()
		basis[ho] = (M.to_3x3().inverted() @ want).to_4x4()
		P[ho] = M @ basis[ho]
		leg["pair"] = leg["hold"] = None

	def solve_front(self, basis, P, leg, F, theta):
		"""The blade swings after the foot. In a gait it also slides, up under the weight and down when the leg reaches, so
		that the elbow keeps the angle in the gait's table: the leg stands like a column. In other clips it gives a little."""
		rig, sh, k = self.rig, leg["sh"], self.K
		M = rig.frame0(P, sh)
		carry = M @ rig.rest[sh].inverted()  # the chest
		back = carry.to_3x3().transposed()
		v = back @ (F - carry @ leg["S0"])
		turn = math.atan2(v.y, -v.z) if v.z < 0 else math.copysign(math.pi / 2, v.y)
		most = math.radians(28)
		hold = leg.get("hold")
		turn = most * math.tanh((0.6 if hold else 0.48) * (turn - leg["dir0"]) / most)
		R = Matrix.Rotation(turn, 3, "X")
		up = Vector((0, -0.25, 1))
		if hold:
			piv = rig.rest[sh].translation
			a = piv + R @ (leg["S0"] - piv) - leg["S0"] - v  # foot to shoulder, before the slide
			far = third(rig.length[leg["up"]], rig.length[leg["lo"]], hold[0])
			b, c = a.dot(up), a.length_squared - far * far
			slide = (math.sqrt(max(b * b - up.length_squared * c, 0.0)) - b) / up.length_squared
			slide = self.SLIDE * k * math.tanh(slide * hold[1] / (self.SLIDE * k))
		else:
			slide = -0.75 * self.SLIDE * k * math.tanh((v.length - leg["D0"]) * 0.6 / (self.SLIDE * k))
		basis[sh] = rig.basis(sh, R, slide * up)
		P[sh] = M @ basis[sh]
		self.two_bones(basis, P, leg["up"], leg["lo"], F, P[sh].to_3x3() @ rig.rest[sh].to_3x3().inverted() @ Vector((0, -1, 0)), leg["max"])

	def pair(self, leg, D, d):
		"""How much wider the hock stands open than the knee (radians), with the ball D from the hip and the foot bone
		turned d back from that line."""
		L1, L2, L3 = (self.rig.length[leg[n]] for n in ("up", "lo", "hk"))
		e2 = L3 * L3 + D * D - 2 * L3 * D * math.cos(d)
		e = math.sqrt(max(e2, 1e-9))
		c = lambda v: math.acos(max(-1.0, min(1.0, v)))
		knee = c((L1 * L1 + L2 * L2 - e2) / (2 * L1 * L2))
		at_hock = c((L2 * L2 + e2 - L1 * L1) / (2 * L2 * e))  # shin against the line to the hip
		line = c((L3 * L3 + e2 - D * D) / (2 * L3 * e))  # that line against the foot bone
		return (line if d >= 0 else 2 * math.pi - line) - at_hock - knee

	def solve_back(self, basis, P, leg, F, theta):
		"""Knee and hock fold and open together, as a cat's do: the foot bone leans back just so far that the hock stands
		open wider than the knee by the angle in the gait's table (as when standing, in other clips)."""
		rig, hk = self.rig, leg["hk"]
		S = rig.frame0(P, leg["up"]).translation
		v = F - S
		D, way = v.length, math.atan2(v.y, -v.z)  # way: + with the foot ahead of the hip
		over = max(0.0, D - leg["max"])  # out of reach: two_bones lets the hip give
		D -= over
		L1, L2, Lm = (rig.length[leg[n]] for n in ("up", "lo", "hk"))
		corner = lambda far: math.acos(max(-1.0, min(1.0, (Lm * Lm + D * D - far * far) / (2 * Lm * D))))
		want = leg.get("pair")
		if want is None:
			want = leg["pair0"]
		a, b = corner(leg["fold"]), corner(L1 + L2 - 1e-4)
		for _ in range(30):  # the further back the foot bone leans, the wider the knee and the narrower the hock
			m = (a + b) / 2
			a, b = (m, b) if self.pair(leg, D, m) > want else (a, m)
		lean = way + (a + b) / 2
		J = F + Lm * Vector((0, -math.sin(lean), math.cos(lean)))
		fwd = P["Hips"].to_3x3() @ rig.rest["Hips"].to_3x3().inverted() @ Vector((0, 1, 0))
		self.two_bones(basis, P, leg["up"], leg["lo"], J, fwd, leg["shank"])
		self.aim(basis, P, hk, F - J)

	# -- the trunk in Walk, Run and Flee --
	def gait_body(self, clip, t):
		"""Everything but the legs: bones -> (rotation, translation) for body()."""
		G, k = self.GAIT[clip], self.K
		B = G["body"]
		walk, fast = clip == "Walk", clip == "Flee"
		s = lambda n, ph=0.0: math.sin(TAU * (n * t + ph))
		lag = lambda at: math.cos(TAU * (t - at))
		pitch = {n: wave(t, *B[n]) if n in B else 0.0 for n in ("pelvis", "ribs", "tuck", "y", "z", "hip")}
		# Each girdle turns its right side forwards as that leg lands, and sinks where the leg swings; the trunk sways over
		# the side that stands.
		ph, off = G["phase"], (1 - G["duty"]) / 2
		roll, yaw = B["roll"], B["yaw"]
		turn = dict(Hips=(yaw * lag(ph["BR"] + 0.04), roll * lag(ph["BR"] - off)), Chest=(0.8 * yaw * lag(ph["FR"] + 0.04), 0.8 * roll * lag(ph["FR"] - off)))
		turn["Spine"] = tuple((a + b) / 2 for a, b in zip(turn["Hips"], turn["Chest"]))
		stand = (ph["BR"] + ph["FR"]) / 2 + G["duty"] / 2
		at = {n: Vector(self.B[n][0]) for n in ("Hips", "Spine", "Chest", "Neck", "Head")}
		tuck = Vector((0, -pitch["tuck"] * k / 2, 0))  # the back shortens as it rounds
		# Hang the trunk on the front of the ribs; the loin bends as it must for the hips to be at their own height.
		hold = at["Chest"] + 0.4 * (at["Neck"] - at["Chest"])
		sway = Vector((B.get("sway", 0.0) * k * lag(stand), pitch["y"] * k, pitch["z"] * k))
		chest = hold + sway - Rx(pitch["ribs"]) @ (hold - at["Chest"])
		hip = Vector((0, *self.CAT["back"]["top"])) * k
		v = at["Chest"] - at["Spine"] + tuck
		rise = chest.z + (Rx(pitch["pelvis"]) @ (hip - at["Spine"] - tuck)).z - hip.z - pitch["hip"] * k
		pitch["loin"] = math.degrees(math.asin(max(-1.0, min(1.0, rise / v.length))) - math.atan2(v.z, v.y))
		W = {b: Rz(turn[b][0]) @ Ry(turn[b][1]) @ Rx(pitch[n]) for b, n in (("Hips", "pelvis"), ("Spine", "loin"), ("Chest", "ribs"))}
		out, prev = {}, Matrix.Identity(3)
		for n in ("Hips", "Spine", "Chest"):
			out[n] = (prev.inverted() @ W[n], None if n == "Hips" else tuck)
			prev = W[n]
		p = {"Spine": at["Hips"] + W["Hips"] @ (at["Spine"] - at["Hips"] + tuck)}
		p["Chest"] = p["Spine"] + W["Spine"] @ v
		T = hold + sway - (p["Chest"] + W["Chest"] @ (hold - at["Chest"]))
		out["Hips"] = (out["Hips"][0], T)
		# The neck keeps the head at one height, the head looks straight ahead.
		neck = p["Chest"] + T + W["Chest"] @ (at["Neck"] - at["Chest"])
		arm = at["Head"] - at["Neck"]
		len2, up0 = math.hypot(arm.y, arm.z), math.atan2(arm.z, arm.y)
		calm = Matrix.Rotation(math.radians(B["neck"]), 3, "X") @ arm
		z0 = at["Neck"].z + wave(t, *B["z"][:1], *[(n, 0.35 * a, ph) for n, a, ph in B["z"][1:]]) * k + calm.z
		nod = math.asin(max(-1.0, min(1.0, (z0 - neck.z) / len2))) - up0
		aside = math.asin(max(-0.5, min(0.5, 0.7 * neck.x / len2)))  # and near the middle, whatever the shoulders do
		Wn = Matrix.Rotation(aside, 3, "Z") @ Matrix.Rotation(nod, 3, "X")
		dip = (0.8 if walk else 0.6) * s(2, 0.1)
		Wh = Rx(B["neck"] + B["head"] + dip)
		out["Neck"] = (W["Chest"].inverted() @ Wn, None)
		out["Head"] = (Wn.inverted() @ Wh, None)
		if walk:
			ears = Rx(4 * s(2, 0.3))
			for i, (a, b) in enumerate(((4, 0), (6, -2), (9, -3), (13, -5))):  # it hangs and swings, each piece later than the one before
				out[f"Tail{i + 1}"] = (Rz(a * lag(ph["BR"] + 0.22 + 0.12 * i)) @ Rx(b + 0.25 * a * s(2, -0.1 * i)), None)
		else:  # the tail streams out behind and lags the pelvis
			ears = Rx(48 + 5 * s(2)) if fast else Rx(18 + 6 * lag(0.4))
			up = B["tail"] - 0.9 * pitch["pelvis"]
			w = 1.0 if fast else 0.7
			out["Tail1"] = (Rz(w * 6 * s(1)) @ Rx(up), None)
			out["Tail2"] = (Rz(w * 8 * s(1, -0.1)) @ Rx(0.55 * B["tail"] - 4 * lag(0.12)), None)
			out["Tail3"] = (Rz(w * 10 * s(1, -0.2)) @ Rx(-4 - 5 * lag(0.27)), None)
			out["Tail4"] = (Rz(w * 12 * s(1, -0.3)) @ Rx(18 - 6 * lag(0.42)), None)
			out["Jaw"] = (Rx(-9 - 3 * lag(0.3) if fast else -3), None)
		out["EarL"], out["EarR"] = (ears, None), (ears, None)
		return out
