"""Gaits for big, straight-legged animals (elephant, giraffe): mix in before Zone9Animal.

The pipeline's own gait keeps the shoulders still, so a long leg can only clear the ground by folding. Here, as in
the real animals:

  * the shoulder blade (and the hip a little) swings with the leg and lifts it, so a planted leg stays a straight
    pillar and a swinging one hardly bends;
  * the foot rolls off its toe at the end of a step and lands a touch heel first;
  * a foot leaves and meets the ground at the speed of the ground, without a jerk.

GAITS takes these keys on top of duty, exc, phase, lift and flex (see zone6_common.py), each a number or a
(front, back) pair:
  swing: share of the foot's travel the shoulder or hip follows;  hike: how high it lifts in the swing (studs)
  off, land: degrees the heel is up at lift-off, and the toe at touch-down;  narrow: how far each foot is set
  inwards of its place at rest.
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from zone6_common import rot2, smoothstep

ROLL_OFF, SETTLE = 0.72, 0.1  # shares of the time on the ground: when the heel starts to rise, when the sole is flat


def bump(s):
	return (4 * s * (1 - s)) ** 2


def hermite(a, b, va, vb, s):
	s2, s3 = s * s, s * s * s
	return a * (2 * s3 - 3 * s2 + 1) + va * (s3 - 2 * s2 + s) + b * (3 * s2 - 2 * s3) + vb * (s3 - s2)


class SteadyLegs:
	slides: dict = {}  # leg -> how far its shoulder or hip is out of its rest place, for the pose being made
	ROLL_TOE: float | None = None  # where the foot rolls off, if the front of the sole is further out than TOE

	def pose(self, clip, f):
		self.slides = {}
		return super().pose(clip, f)

	def shoulder(self, P, leg):
		return super().shoulder(P, leg) + self.slides.get(leg["key"], Vector((0, 0, 0)))

	@staticmethod
	def of(g, name, leg, default=0.0):
		v = g.get(name, default)
		return v if isinstance(v, (int, float)) else v[0 if leg["front"] else 1]

	def planted(self, g, leg, k):
		"""Ankle and pitch (radians) of a foot on the ground, k = 0..1 of the way through its step."""
		dy = g["exc"] * (0.5 - k)
		x = -math.copysign(self.of(g, "narrow", leg), leg["ground"].x)
		up = self.of(g, "off", leg) * smoothstep(ROLL_OFF, 1.12, k) / smoothstep(ROLL_OFF, 1.12, 1.0)  # still rising as it leaves
		toe = self.of(g, "land", leg) * (1 - smoothstep(-SETTLE, SETTLE, k)) * 2
		th = math.radians(toe - up)
		F = leg["fet"] + Vector((x, dy, 0))
		piv = leg["ground"].y + dy + (self.HEEL if th > 0 else self.ROLL_TOE or self.TOE)
		q = rot2((F.y - piv, F.z), th)
		return Vector((F.x, piv + q[0], q[1])), th

	def gait_target(self, clip, g, leg, t, P):
		duty, air = g["duty"], 1 - g["duty"]
		u = (t - g["phase"][leg["key"]]) % 1.0
		if u < duty:
			F, th = self.planted(g, leg, u / duty)
			hike = 0.0
		else:
			s, e = (u - duty) / air, 1e-3
			(F1, a1), (F1b, a1b) = self.planted(g, leg, 1.0), self.planted(g, leg, 1.0 - e)
			(F0, a0), (F0b, a0b) = self.planted(g, leg, 0.0), self.planted(g, leg, e)
			k = air / duty / e  # speed on the ground, per swing
			F = hermite(F1, F0, (F1 - F1b) * k, (F0b - F0) * k, s)
			th = hermite(a1, a0, (a1 - a1b) * k, (a0b - a0) * k, s) - math.radians(self.of(g, "flex", leg)) * bump(s ** 0.85)
			F.z += self.of(g, "lift", leg) * bump(s ** 0.8)
			hike = self.of(g, "hike", leg) * bump(s)
		self.slides[leg["key"]] = Vector((0, self.of(g, "swing", leg) * (F.y - leg["fet"].y), hike))
		return F, th

	def solve_leg(self, basis, P, leg, F, theta):
		"""The pipeline's leg solver, starting from where the shoulder or hip has slid to."""
		slide = self.slides.get(leg["key"])
		if slide is None:
			return super().solve_leg(basis, P, leg, F, theta)
		rig, up, lo, ho = self.rig, leg["up"], leg["lo"], leg["ho"]
		M0 = rig.frame0(P, up)
		shift = slide.copy()
		S = M0.translation + shift
		out = (F - S).length - self.reach(leg)
		if out > 0:
			more = (F - S).normalized() * min(out, self.SHIFT_MAX)
			S, shift = S + more, shift + more
		L1, L2 = rig.length[up], rig.length[lo]
		d = max(min((F - S).length, L1 + L2 - 1e-4), abs(L1 - L2) + 1e-4)
		dn = (F - S).normalized()
		a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
		pole = (leg["pole"] - leg["pole"].dot(dn) * dn).normalized()
		K = S + dn * L1 * math.cos(a) + pole * L1 * math.sin(a)
		F = S + dn * d

		def aim(M, to):
			r3 = M.to_3x3()
			q = (r3 @ Vector((0, 1, 0))).rotation_difference(to.normalized())
			return (r3.inverted() @ q.to_matrix() @ r3).to_4x4()
		B = aim(M0, K - S)
		B.translation = M0.to_3x3().inverted() @ shift
		basis[up], P[up] = B, M0 @ B
		M1 = rig.frame0(P, lo)
		B = aim(M1, F - M1.translation)
		basis[lo], P[lo] = B, M1 @ B
		M2 = rig.frame0(P, ho)
		want = Matrix.Rotation(theta, 3, "X") @ rig.rest[ho].to_3x3()
		basis[ho] = (M2.to_3x3().inverted() @ want).to_4x4()
		P[ho] = M2 @ basis[ho]
