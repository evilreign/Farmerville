"""Farmerville toucan generator (Blender 5.x, run as a Python module).

    /tmp/bvenv/bin/python assets/blender/toucan.py              # textures + models + clips + checks
    /tmp/bvenv/bin/python assets/blender/toucan.py --preview    # ...and the preview sheets
    /tmp/bvenv/bin/python assets/blender/toucan.py --look       # quick look at /tmp/Toucan_look.png

Zone 4. Follows assets/blender/ANIMAL_SPEC.md (bird armature); the pipeline is
bird_common.py, eyes and eyelids are zone4_common.py. 1.95 studs tall: an
upright, plump body, a short thick neck, a long tail and a huge curved bill
that opens (the lower half is on Jaw).

Variants (colour only): Toco (black, white bib, orange bill), Rainbow (black,
yellow bib, bill in four colours), Emerald (green, blue throat, yellow and
black bill), Crimson (navy back, yellow bib, red belly, ivory bill).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
from scipy.interpolate import CubicSpline, PchipInterpolator  # noqa: E402

import bird_common as bc  # noqa: E402
import zone4_common as z4  # noqa: E402
from bird_common import (  # noqa: E402
	Part, SIDES, chain_w, const_w, mix, rgb, rot_x, scallops, sd_ellipsoid, sd_roundcone, sd_sphere, smax, smin, smoothstep, soft_ell,
)

LX = 0.17
NARROW = np.array([1.75, 1.0, 1.0])  # the bill is much narrower than it is deep
BILL = [((0, 0.46, 1.71), 0.15), ((0, 0.78, 1.745), 0.15), ((0, 1.08, 1.7), 0.115), ((0, 1.3, 1.575), 0.045)]
LOWER = [((0, 0.46, 1.59), 0.085), ((0, 0.82, 1.58), 0.075), ((0, 1.18, 1.545), 0.035)]


def curve(pts, n=11):
	"""The same line of balls, but smoothly curved."""
	k = np.linspace(0, 1, len(pts))
	t = np.linspace(0, 1, n)
	return [((0.0, float(CubicSpline(k, [p[1] for p, _ in pts])(u)), float(CubicSpline(k, [p[2] for p, _ in pts])(u))), float(PchipInterpolator(k, [r for _, r in pts])(u))) for u in t]


def bill_sdf(P, pts):
	Q = P * NARROW
	d = None
	for (a, ra), (b, rb) in zip(pts, pts[1:]):
		v = sd_roundcone(Q, a, b, ra, rb)
		d = v if d is None else smin(d, v, 0.012)
	return d / NARROW[0] ** 0.5


UPPER, UNDER = curve(BILL), curve(LOWER)


class Toucan(z4.EyedAnimal, bc.Bird):
	SPECIES = "Toucan"
	VARIANTS = ["Toco", "Rainbow", "Emerald", "Crimson"]
	VOXEL = 0.0145
	TARGET_TRIS = 3300
	LO = (-0.52, -1.2, -0.03)
	HI = (0.52, 1.45, 2.02)
	WALK = dict(duty=0.62, exc=0.4, lift=0.1, curl=45)
	RUN = dict(duty=0.40, exc=0.56, lift=0.16, curl=60)
	FLEE = dict(duty=0.34, exc=0.68, lift=0.18, curl=70)
	SIZE = ((0.6, 1.1), (2.0, 2.6), (1.8, 2.05))
	TRIS = (1500, 4500)
	BEAK_TIP = (0, 1.32, 1.53)
	PREVIEW_K = 1.15
	LOOK_Z = 0.85
	A = dict(bc.Bird.A)
	A.update(bob=0.12, bob_hold=0.5, waddle=6.0, waddle_yaw=6.0, sway=0.03, hop=0.6, scratch=False, tail_up=-1.0,
		peck_y=1.0, peck_pitch=-62.0, peck_z=0.02, graze_pitch=-30.0, graze_drop=0.14, neck_walk=(0.02, 0.0),
		run_head=(0.05, -0.05, -6.0), flee_head=(0.08, -0.1, -8.0))

	def bone_table(self):
		B = {
			"Root": ((0, 0, 0), (0, 0.3, 0), None),
			"Hips": ((0, -0.22, 0.8), (0, 0.0, 0.92), "Root"),
			"Spine": ((0, 0.0, 0.92), (0, 0.12, 1.02), "Hips"),
			"Chest": ((0, 0.12, 1.02), (0, 0.24, 1.14), "Spine"),
			"Neck": ((0, 0.06, 1.12), (0, 0.1, 1.4), "Chest"),
			"Neck2": ((0, 0.1, 1.4), (0, 0.22, 1.6), "Neck"),
			"Head": ((0, 0.22, 1.6), (0, 0.46, 1.7), "Neck2"),
			"Jaw": ((0, 0.44, 1.63), (0, 1.14, 1.55), "Head"),
			"Tail1": ((0, -0.5, 0.66), (0, -0.72, 0.52), "Hips"),
			"Tail2": ((0, -0.72, 0.52), (0, -1.0, 0.36), "Tail1"),
		}
		for s, sx in SIDES.items():
			B[f"Wing{s}_Upper"] = ((sx * 0.3, 0.12, 1.16), (sx * 0.35, -0.14, 0.94), "Chest")
			B[f"Wing{s}_Lower"] = ((sx * 0.35, -0.14, 0.94), (sx * 0.25, -0.52, 0.66), f"Wing{s}_Upper")
			x = sx * LX
			B[f"Leg{s}_Upper"] = ((sx * 0.14, -0.14, 0.66), (x, 0.02, 0.48), "Hips")
			B[f"Leg{s}_Lower"] = ((x, 0.02, 0.48), (x, -0.14, 0.25), f"Leg{s}_Upper")
			B[f"Leg{s}_Foot"] = ((x, -0.14, 0.25), (x, 0.0, 0.045), f"Leg{s}_Lower")
			B[f"Leg{s}_Toe"] = ((x, 0.0, 0.045), (x, 0.24, 0.02), f"Leg{s}_Foot")
		return self.add_lid_bones(B)

	def eyes(self):
		return {s: ((sx * 0.168, 0.36, 1.77), (sx * 0.93, 0.36, 0.06), 0.062) for s, sx in SIDES.items()}

	def torso_sdf(self, P):
		d = sd_ellipsoid(P, (0, -0.1, 0.9), (0.34, 0.5, 0.35), rot_x(32))
		return smin(d, sd_ellipsoid(P, (0, 0.08, 1.02), (0.32, 0.32, 0.36)), 0.14)

	def build_parts(self):
		B = self.bone_table()
		parts = []
		add = lambda *a, **k: parts.append(Part(*a, **k))

		def torso_w(P):
			y = P[:, 1] + 0.5 * (P[:, 2] - 0.9)
			wh, wc = smoothstep(0.0, -0.25, y), smoothstep(0.0, 0.22, y)
			return {"Hips": wh, "Chest": wc, "Spine": np.maximum(1 - wh - wc, 0)}
		add("torso", self.torso_sdf, 0, torso_w, "body")
		add("tail", lambda P: sd_roundcone(P * np.array([0.62, 1, 1.5]), (0, -0.42, 0.72 * 1.5), (0, -0.98, 0.37 * 1.5), 0.11, 0.09) / 1.5, 0.08,
			chain_w([(0, -0.34, 0.76), (0, -0.5, 0.66), (0, -0.72, 0.52), (0, -1.0, 0.36)], ["Hips", "Tail1", "Tail2"], blend=0.3), "tail")
		npts = [(0, 0.08, 1.12), (0, 0.13, 1.4), (0, 0.24, 1.62), (0, 0.3, 1.72)]
		add("neck", lambda P: smin(sd_roundcone(P, npts[0], npts[1], 0.27, 0.215), sd_roundcone(P, npts[1], npts[2], 0.215, 0.2), 0.08), 0.1,
			chain_w(npts, ["Neck", "Neck2", "Head"], blend=0.35, start="Chest"), "neck")
		add("head", lambda P: sd_ellipsoid(P, (0, 0.29, 1.71), (0.215, 0.25, 0.21)), 0.07, const_w(Head=1), "head")
		add("bill", lambda P: bill_sdf(P, UPPER), 0.02, const_w(Head=1), "bill", tau=0.01)
		add("lowbill", lambda P: bill_sdf(P, UNDER), 0.006, const_w(Jaw=1), "lower", tau=0.006)
		slope = rot_x(36)
		for s, sx in SIDES.items():
			wa, wb, wc = B[f"Wing{s}_Upper"][0], B[f"Wing{s}_Lower"][0], B[f"Wing{s}_Lower"][1]

			def wing_sdf(P, sx=sx):
				gap = 0.03 * smoothstep(1.12, 0.98, P[:, 2] - 0.5 * (P[:, 1] + 0.1))
				shell = np.abs(self.torso_sdf(P) - gap - 0.026) - 0.026
				return smax(shell, sd_ellipsoid(P, (sx * 0.33, -0.16, 0.92), (0.24, 0.47, 0.2), slope), 0.03)
			base = chain_w([wa, wb, wc], [f"Wing{s}_Upper", f"Wing{s}_Lower"], blend=0.35)

			def wing_w(P, base=base):
				W = base(P)
				hinge = smoothstep(1.13, 1.2, P[:, 2] - 0.5 * (P[:, 1] + 0.1))
				W = {k: w * (1 - hinge) for k, w in W.items()}
				W["Chest"] = W.get("Chest", 0) + hinge
				return W
			add("wing" + s, wing_sdf, 0.012, wing_w, "wing", tau=0.008)
			x = sx * LX
			lo, ft, toe = (f"Leg{s}_{n}" for n in ("Lower", "Foot", "Toe"))
			knee, ank, sole = (x, -0.03, 0.44), (x, -0.14, 0.25), (x, 0.0, 0.045)
			add("thigh" + s, lambda P, x=x: sd_ellipsoid(P, (x * 0.95, -0.06, 0.52), (0.12, 0.15, 0.14)), 0.08, const_w(**{lo: 0.6, "Hips": 0.4}), "body")
			lw = chain_w([knee, ank, sole], [lo, ft], blend=0.25)
			add("drum" + s, lambda P, a=knee, b=ank: sd_roundcone(P, a, b, 0.075, 0.045), 0.04, lw, "leg")
			add("shank" + s, lambda P, a=ank, b=sole: sd_roundcone(P, a, b, 0.043, 0.038), 0.02, lw, "leg")
			add("ball" + s, lambda P, b=sole: sd_sphere(P, b, 0.045), 0.02, const_w(**{ft: 0.6, toe: 0.4}), "leg")
			tw = chain_w([(x, 0.0, 0.04), (x, 0.24, 0.02)], [toe], blend=0.25, start=ft)
			for dx, y1 in ((-0.075, 0.23), (0.075, 0.23), (-0.05, -0.17), (0.05, -0.17)):  # two toes forward, two back
				add("toe" + s, lambda P, a=(x, 0.0, 0.038), b=(x + dx, y1, 0.026): sd_roundcone(P, a, b, 0.036, 0.026), 0.012,
					tw if y1 > 0 else const_w(**{toe: 1}), "leg", tau=0.01)
		return parts

	def is_face(self, c):
		return c[1] > 0.2 and c[2] > 1.45

	COATS = {
		"Toco": dict(back=rgb(38, 38, 48), sheen=rgb(74, 80, 108), bib=rgb(252, 250, 244), belly=rgb(40, 40, 50), rump=rgb(250, 248, 242), vent=rgb(222, 52, 44),
			skin=rgb(250, 146, 40), ring=rgb(44, 118, 220), leg=rgb(92, 134, 180), iris=rgb(70, 40, 28)),
		"Rainbow": dict(back=rgb(34, 36, 44), sheen=rgb(60, 104, 92), bib=rgb(255, 222, 60), belly=rgb(36, 38, 46), rump=rgb(250, 248, 242), vent=rgb(224, 48, 46),
			skin=rgb(110, 206, 92), ring=rgb(70, 170, 90), leg=rgb(70, 170, 210), iris=rgb(60, 110, 70)),
		"Emerald": dict(back=rgb(38, 156, 86), sheen=rgb(110, 220, 116), bib=rgb(54, 120, 226), belly=rgb(130, 214, 106), rump=rgb(60, 180, 96), vent=rgb(186, 92, 46),
			skin=rgb(34, 110, 70), ring=rgb(26, 80, 60), leg=rgb(96, 120, 110), iris=rgb(196, 70, 40)),
		"Crimson": dict(back=rgb(40, 56, 112), sheen=rgb(84, 118, 190), bib=rgb(255, 208, 74), belly=rgb(222, 48, 52), rump=rgb(222, 48, 52), vent=rgb(190, 34, 44),
			skin=rgb(226, 62, 60), ring=rgb(120, 200, 236), leg=rgb(92, 104, 128), iris=rgb(240, 206, 90)),
	}

	def eye_look(self, variant):
		return dict(iris=self.COATS[variant]["iris"], pupil=rgb(16, 14, 18), shape="round", size=0.6)

	# A pale off-white band round the edge of the eyeball (wider at the front and back corners), so the
	# corners of the eye stay white in the Squint slit of the stand-off close-up.
	# where the band starts (sine off the line of sight): above, at the front (bill-side) corner, at the
	# back corner, below. The front corner is the one the stand-off camera sees best.
	SCLERA = (0.92, 0.64, 0.74, 0.8)

	def paint(self, parts, P, N, variant, fp=None):
		col = super().paint(parts, P, N, variant, fp)
		for sh in self.shells:
			if sh.kind != "eye":
				continue
			m = self.shell_ids == sh.id
			if not m.any():
				continue
			c, g, r = self.eyes()[sh.side]
			g = z4.unit(g)
			q = P[m] - np.asarray(c)
			q = q / np.maximum(np.linalg.norm(q, axis=1), 1e-9)[:, None]
			ax = z4.eye_axis(g)
			up = np.cross(ax, g)
			u, w, f = q @ up, q @ ax, q @ g
			ring = np.sqrt(u * u + w * w)
			corner = (w / np.maximum(ring, 1e-6)) ** 2
			top, front, back, low = self.SCLERA
			side = np.where(w * ax[1] > 0, front, back)
			rin = np.where(u > 0, top, low) * (1 - corner) + side * corner
			band = smoothstep(rin - 0.05, rin + 0.03, ring) * smoothstep(-0.05, 0.05, f)
			sc = mix(np.tile(bc.SCLERA, (m.sum(), 1)), rgb(196, 198, 206), 0.12 * smoothstep(-0.3, 0.9, u) + 0.08 * smoothstep(0.85, 1.0, ring))
			col[m] = mix(col[m], sc, band)
		return col

	# The lids slide out over the eye only in Squint, so they wear a warm colour that stands out
	# against the coloured ring round the eye and the dark eye (the ring colour itself hid them).
	LID_COLORS = {"Toco": rgb(255, 172, 62), "Rainbow": rgb(255, 216, 70), "Emerald": rgb(176, 230, 122), "Crimson": rgb(255, 210, 80)}
	LID_EDGE = 0.22  # a dark lash line along the free edge
	SQUINT_TO = (92.0, 46.0)  # a touch less closed than the kit's (98, 50): the slit keeps the white corners of the eye
	LID_REST = (6.0, 0.0)  # tucked further back than the kit's (32, 12), so no lid edge shows above the eye at rest

	def lid_color(self, variant):
		return self.LID_COLORS[variant]

	def coat(self, parts, P, N, variant):
		c = self.COATS[variant]
		n = len(P)
		x, y, z = P.T
		nz = N[:, 2]
		region = np.array([p.region for p in parts])[np.argmin(np.stack([p.sdf(P) for p in parts], 1), 1)]
		# The bill starts at a clean ring round its base; its root inside the face is painted as face.
		region = np.where(np.isin(region, ["bill", "lower"]) & (y < 0.5), "head", region)
		se = lambda o, r, e=0.25: soft_ell(P, o, r, e)
		col = mix(np.tile(c["back"], (n, 1)), c["sheen"], 0.5 * smoothstep(0.2, 0.95, nz))
		trunk = np.isin(region, ["body", "neck", "head"])
		front = smoothstep(-0.15, 0.3, N[:, 1] - 0.35 * nz)
		col = mix(col, c["belly"], trunk * front * smoothstep(1.2, 1.1, z) * (region == "body"))
		col = mix(col, c["belly"], (region == "body") * smoothstep(-0.2, -0.6, nz) * smoothstep(-0.2, 0.0, y))
		# Bib: throat and breast, with a red edge under it.
		o = (0, 0.42, 1.36)
		col = mix(col, c["vent"], trunk * se(o, (0.29, 0.32, 0.33), 0.05) * (region != "head"))
		col = mix(col, c["bib"], trunk * se(o, (0.27, 0.32, 0.3), 0.05))
		col = mix(col, c["vent"], np.isin(region, ["body", "tail"]) * smoothstep(-0.25, -0.65, nz) * smoothstep(-0.28, -0.4, y) * smoothstep(-0.78, -0.7, y))
		col = mix(col, c["rump"], np.isin(region, ["body", "tail"]) * se((0, -0.44, 0.86), (0.2, 0.16, 0.16), 0.3) * (nz > 0))
		wing = region == "wing"
		u, v = y * 0.81 + z * 0.59, z * 0.81 - y * 0.59
		edge, _ = scallops(u, v, 0.11, 0.075)
		col = mix(col, c["sheen"], 0.45 * edge * wing)
		if variant == "Emerald":
			col = mix(col, rgb(40, 104, 196), wing * smoothstep(-0.36, -0.44, y))
			col = mix(col, rgb(196, 98, 46), (region == "tail") * smoothstep(-0.82, -0.88, y))
		# Bare skin round the eye.
		for s, sx in SIDES.items():
			col = mix(col, c["skin"], (region == "head") * se((sx * 0.18, 0.38, 1.765), (0.12, 0.125, 0.115), 0.12))
			col = mix(col, c["ring"], (region == "head") * se((sx * 0.18, 0.365, 1.77), (0.09, 0.088, 0.088), 0.1))
		# Small feathers on the body, and barbs along the wings and the tail.
		plume = np.where(trunk[:, None], (0, -0.35, -1.0), (0, -0.81, -0.59))
		col = np.where((region != "leg")[:, None], z4.fur(col, P, N, plume, 0.13, 0.1, 0.02), col)
		col = z4.light(col, N)
		upper, lower = region == "bill", region == "lower"
		dark = rgb(34, 28, 34)
		t = smoothstep(0.45, 1.3, y)[:, None]
		if variant == "Toco":
			bu = mix(np.tile(rgb(252, 138, 28), (n, 1)), rgb(255, 196, 52), smoothstep(1.74, 1.84, z))
			bu = mix(bu, rgb(232, 72, 30), 0.5 * smoothstep(1.68, 1.6, z))
			bl = np.tile(rgb(244, 104, 28), (n, 1))
			bu = mix(bu, dark, np.maximum(se((0, 1.27, 1.56), (0.2, 0.15, 0.12), 0.08), smoothstep(0.55, 0.53, y)))
			bl = mix(bl, dark, smoothstep(0.55, 0.53, y))
		elif variant == "Rainbow":
			bu = mix(np.tile(rgb(126, 214, 66), (n, 1)), rgb(255, 226, 60), smoothstep(1.78, 1.85, z))
			bu = mix(bu, rgb(252, 142, 40), se((0, 0.76, 1.67), (0.2, 0.24, 0.06), 0.2))
			bu = mix(bu, rgb(214, 40, 60), smoothstep(1.1, 1.16, y))
			bl = mix(np.tile(rgb(92, 204, 118), (n, 1)), rgb(60, 160, 236), smoothstep(0.62, 0.84, y))
			bl = mix(bl, rgb(214, 40, 60), smoothstep(1.06, 1.12, y))
			bu, bl = mix(bu, dark, smoothstep(0.53, 0.51, y)), mix(bl, dark, smoothstep(0.53, 0.51, y))
		elif variant == "Emerald":
			bu = mix(np.tile(rgb(255, 214, 56), (n, 1)), dark, smoothstep(1.67, 1.64, z + 0.12 * smoothstep(0.9, 1.3, y)[:]))
			bl = np.tile(dark, (n, 1))
			bu, bl = mix(bu, z4.WHITE, smoothstep(0.54, 0.52, y)), mix(bl, z4.WHITE, smoothstep(0.54, 0.52, y))
		else:
			bu = mix(np.tile(rgb(252, 240, 206), (n, 1)), rgb(250, 184, 84), smoothstep(0.95, 1.2, y))
			teeth = smoothstep(0.1, 0.5, np.sin(y * 62)) * smoothstep(1.665, 1.645, z) * smoothstep(0.6, 0.66, y)
			bu = mix(bu, dark, np.maximum(teeth, smoothstep(0.54, 0.52, y)))
			bl = np.tile(dark, (n, 1))
		bshade = (0.92 + 0.12 * smoothstep(-0.3, 0.8, nz))[:, None]
		col = np.where(upper[:, None], bu * bshade, col)
		col = np.where(lower[:, None], bl * bshade, col)
		nostril = np.stack([np.sign(x) * 0.05, np.full(n, 0.56), np.full(n, 1.83)], 1)
		col = mix(col, dark, 0.7 * upper * smoothstep(1.2, 0.8, np.linalg.norm((P - nostril) / np.array([0.03, 0.03, 0.014]), axis=1)))
		return np.where((region == "leg")[:, None], mix(np.tile(c["leg"], (n, 1)), c["leg"] * 0.8, smoothstep(0.3, -0.6, nz)), col)


SP = Toucan()

if __name__ == "__main__":
	z4.run(SP)
