"""One large labelled picture per Gem Tunnels animal, for Alex to approve.

    python assets/blender/gem_sheets.py OUT_FOLDER Dodo [samples] [only these tiles, by number: 0,3,14]

Tiles are kept in /tmp/gem_sheets, so one can be made again without the rest.
"""

from __future__ import annotations

import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finishes as F  # noqa: E402
import gem_finishes  # noqa: E402,F401  (teaches finishes these animals)
import gem_pictures as P  # noqa: E402
import zone6_common as Z  # noqa: E402

W, H = 880, 640
PLACE = "Gem Tunnels"
TILES = "/tmp/gem_sheets"
FONT = "/usr/share/fonts/opentype/inter/Inter-%s.otf"
# File name, name on the sheet, what it was, the four colours (first: the usual one), face size, how far the face sticks out,
# and which moments of Walk and Run to show.
ANIMALS = {
	"Dodo": ("dodo", "Dodo", "flightless bird", "Grey Brown Dark White", 0.75, 0.35, 0.25, 0.4),
	"Procoptodon": ("procoptodon", "Procoptodon", "giant kangaroo", "Tawny Grey Rust Cream", 1.5, 0.05, 0.25, 0.2),
	"IrishElk": ("irish-elk", "Irish Elk", "giant deer", "Chestnut Dark Dun White", 1.7, 0.3, 0.4, 0.2),
	"Andrewsarchus": ("andrewsarchus", "Andrewsarchus", "giant hoofed meat-eater", "Brown Grey Rust Pale", 3.4, 0.2, 0.25, 0.8),
	"Megatherium": ("megatherium", "Megatherium", "giant sloth", "Brown Rust Dark Blond", 2.1, 0.25, 0.5, 0.2),
}
# To compare the head with: a folder of pictures (REFS), and per animal two of them: label, file, the part to show (0 to 1), mirrored.
REFS = os.environ.get("REFS", "/tmp/gems/refs")
COMPARE = {
	"Dodo": (("Old scientific drawing of a dodo", "im/dodo_8452b0c7b506cec7.jpg", (0.04, 0.44, 0.99, 0.82), False),
		("Museum dodo", "im/dodo_ef14662cd1c2d115.jpg", (0.1, 0, 0.45, 0.36), True)),
	"Procoptodon": (("Your picture, side", "alex_procoptodon_side.jpg", (0, 0, 0.31, 0.23), True),
		("Your picture, front", "alex_procoptodon_front.jpg", (0.5, 0.03, 0.88, 0.4), False)),
	"IrishElk": (("Your picture, head", "alex_irish_elk.jpg", (0.54, 0.26, 0.8, 0.5), False), ("Your picture, body", "alex_irish_elk.jpg", (0, 0, 1, 1), False)),
	"Andrewsarchus": (("Your picture", "alex_andrewsarchus.jpg", (0.7, 0.04, 1, 0.66), False),
		("Skull of a relative, Archaeotherium", "t/ent_3f9dd17bb0e53681.jpg", (0, 0.05, 1, 1), False)),
	"Megatherium": (("Your picture, head", "alex_megatherium_head.jpg", (0.48, 0.03, 0.9, 0.27), False),
		("Your picture, side", "alex_megatherium_side.jpg", (0.01, 0.01, 0.3, 0.33), True)),
}
SIDE, THREE = (1, 0, 0.12), (1, 0.62, 0.28)


def points():
	"""Every corner of what is drawn, except the ground."""
	dg = bpy.context.evaluated_depsgraph_get()
	out = []
	for o in bpy.context.scene.objects:
		if o.type != "MESH" or o.hide_render or o.name.startswith(("Ground", "Icosphere")):
			continue
		me = o.evaluated_get(dg).data
		co = np.empty(len(me.vertices) * 3, np.float32)
		me.vertices.foreach_get("co", co)
		m = np.array(o.matrix_world)
		out.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
	return np.concatenate(out)


def fit(way, fill=0.86):
	"""A camera looking from `way` that has the whole animal in the picture."""
	bpy.context.view_layer.update()
	co = points()
	d = np.array(Vector(way).normalized())
	right = np.cross((0, 0, 1), d)
	right /= np.linalg.norm(right)
	up = np.cross(d, right)
	aim, away = (co.max(0) + co.min(0)) / 2, np.ptp(co, 0).max() * 3
	lens = 70
	half = np.array([18 / lens, 18 / lens * H / W])
	for _ in range(20):
		rel = co - (aim + d * away)
		deep = -(rel @ d)
		s = np.stack([rel @ right / deep, rel @ up / deep], 1)
		lo, hi = s.min(0), s.max(0)
		mid = (lo + hi) / 2
		aim = aim + (right * mid[0] + up * mid[1]) * away
		away *= max((hi - lo) / 2 / half) / fill
	Z.camera(aim + d * away, aim, lens=lens)


def clips_of(name, wanted):
	acts = {}
	for clip in wanted:
		had = set(bpy.data.objects)
		bpy.ops.import_scene.gltf(filepath=os.path.join(Z.OUT_CLIPS, f"{name}_{clip}.glb"))
		for o in [o for o in bpy.data.objects if o not in had]:
			bpy.data.objects.remove(o)
		acts[clip] = next(a for a in bpy.data.actions if a not in acts.values())
	return acts


def main():
	folder, name = sys.argv[1:3]
	samples = int(sys.argv[3]) if len(sys.argv) > 3 else 24
	only = {int(i) for i in sys.argv[4].split(",")} if len(sys.argv) > 4 else set(range(16))
	os.makedirs(TILES, exist_ok=True)
	os.makedirs(folder, exist_ok=True)
	file, title, what, colours, size, out, walk, run = ANIMALS[name]
	colours = colours.split()
	usual = colours[0]
	tile = lambda i: f"{TILES}/{name}_{i:02d}.png"
	labels = ["Side", "Front", "Back, three-quarter", "Face close-up", "Squint", "Next to a player", "Walking", "Running", "Mouth open"]
	labels += [f"Colour {i + 1}: {re.sub('(?<=[a-z])(?=[A-Z])', ' ', c)}" for i, c in enumerate(colours)] + ["Gold", "Diamond", "Head comparison: ours"] + [c[0] for c in COMPARE[name]]

	def scene(colour=usual):
		P.stage((W, H), samples)
		return P.bring(name, colour, (0, 0, 0), 0)

	for i, way in ((0, SIDE), (1, (0, 1, 0.1)), (2, (1, -0.95, 0.3))):
		if i in only:
			scene()
			fit(way)
			Z.render(tile(i))
	if 5 in only:
		scene()
		co = points()
		P.player((0, co[:, 1].max() + 1.6, 0))
		fit((1, 0.5, 0.12))
		Z.render(tile(5))
	for i, clip, part in ((6, "Walk", walk), (7, "Run", run)):
		if i in only:
			arm = scene()
			for a in list(bpy.data.actions):
				bpy.data.actions.remove(a)
			act = clips_of(name, [clip])[clip]
			Z.pose_at(arm, act, round(act.frame_range[1] * part))
			fit((1, 0.2, 0.12))
			Z.render(tile(i))
	if only & {3, 4, 8, 15}:
		arm = scene()
		for a in list(bpy.data.actions):
			bpy.data.actions.remove(a)
		acts = clips_of(name, ("Startle", "Struggle", "Squint"))
		jaw = (0, None)
		for clip in ("Startle", "Struggle"):
			for f in range(int(acts[clip].frame_range[1]) + 1):
				Z.pose_at(arm, acts[clip], f)
				M = arm.pose.bones["Jaw"].matrix_basis.copy()
				jaw = max(jaw, (M.to_quaternion().angle, M), key=lambda v: v[0])
		at = lambda n: arm.matrix_world @ arm.data.bones[n].head_local
		eyes = (at("LidL") + at("LidR")) / 2
		look = eyes + Vector((0, size * out, -size * 0.12))
		for i, way, near in ((3, (0.9, 0.6, 0.1), 1), (4, (0.75, 0.75, 0.15), 0.62), (8, (0.95, 0.5, 0.05), 1), (15, (1, 0, 0.02), 1)):
			if i not in only:
				continue
			arm.animation_data.action = None
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			if i == 4:
				Z.pose_at(arm, acts["Squint"], 48)
			elif i == 8:
				arm.pose.bones["Jaw"].matrix_basis = jaw[1]
			aim = look if near == 1 else eyes + (look - eyes) * 0.4
			Z.camera(aim + Vector(way).normalized() * size * 5 * near, aim, lens=36 * 5 / 1.95)
			Z.render(tile(i))
	for k, colour in enumerate(colours):
		if 9 + k in only:
			scene(colour)
			fit(THREE)
			Z.render(tile(9 + k))
	for i, finish in ((13, "Gold"), (14, "Diamond")):
		if i in only:
			F.clear()
			F.stage(W, H, samples)
			roots, obj, head, hips = F.bring(f"{name}_{usual}", finish)
			turn = Matrix.Rotation(math.pi / 2 - math.atan2(head[1] - hips[1], head[0] - hips[0]), 4, "Z")
			for r in roots:
				r.matrix_world = turn @ r.matrix_world
			fit(THREE)
			Z.render(tile(i))

	# The sheet
	big, sub, small = (ImageFont.truetype(FONT % w, s) for w, s in (("ExtraBold", 150), ("SemiBold", 62), ("Bold", 46)))
	gap, bar, top = 24, 76, 330
	sheet = Image.new("RGB", (W * 3 + gap * 4, top + 6 * (H + bar + gap)), (24, 28, 38))
	d = ImageDraw.Draw(sheet)
	d.text((gap + 10, 30), title, font=big, fill="white")
	d.text((gap + 16, 220), f"{what[0].upper()}{what[1:]}, World 2: {PLACE}", font=sub, fill=(160, 215, 255))
	note = os.environ.get("NOTE")  # e.g. "HEAD STILL BEING CORRECTED"
	if note:
		wide = d.textlength(note, font=small)
		d.rounded_rectangle((sheet.width - gap - wide - 60, 70, sheet.width - gap, 170), 20, fill=(255, 196, 60))
		d.text((sheet.width - gap - wide - 30, 120), note, font=small, fill=(30, 24, 0), anchor="lm")
	for i, label in enumerate(labels):
		x, y = gap + (i % 3) * (W + gap), top + i // 3 * (H + bar + gap)
		d.rectangle((x, y, x + W - 1, y + bar - 1), fill=(52, 62, 84))
		d.text((x + 20, y + bar / 2), label, font=small, fill="white", anchor="lm")
		if i < 16:
			sheet.paste(Image.open(tile(i)).convert("RGB"), (x, y + bar))
			continue
		_, path, part, mirrored = COMPARE[name][i - 16]
		im = Image.open(os.path.join(REFS, path)).convert("RGB")
		im = im.crop([round(p * im.size[k % 2]) for k, p in enumerate(part)])
		if mirrored:
			im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
		k = min(W / im.width, H / im.height)
		im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
		d.rectangle((x, y + bar, x + W - 1, y + bar + H - 1), fill="white")
		sheet.paste(im, (x + (W - im.width) // 2, y + bar + (H - im.height) // 2))
	sheet.save(os.path.join(folder, file + ".jpg"), quality=90)


if __name__ == "__main__":
	main()
