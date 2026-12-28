"""One large labelled picture per Lava Fields animal, for Alex to approve.

    python assets/blender/w2z8_sheets.py OUT_FOLDER TRex [samples] [only these tiles, by number: 0,3,14]

Needs the finished files: the four colours, the clips, <Species>_Diamond.glb and the baked gold (finishes.py). Tiles are kept
in /tmp/lava_sheets, so one can be made again without the rest. REFS is the folder with the pictures to compare the heads with.
"""

from __future__ import annotations

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402

plain = F.bring, F.eyes_of, F.load
import gem_pictures as P  # noqa: E402
import gem_sheets as G  # noqa: E402
import zone6_common as Z  # noqa: E402

F.bring, F.eyes_of, F.load = plain  # gem_finishes changes them for animals with a gold body of their own

W, H = G.W, G.H
TILES = "/tmp/lava_sheets"
REFS = os.environ.get("REFS", "/tmp/refs/crops")
# Name on the sheet, what it was, the four colours (first: the usual one), how much of the head a close-up shows, how far in front
# of the eyes and under them its middle is, and the pictures it is compared with
# (label, file, the part to show). None with spots, beads or pits: Alex has trypophobia.
ANIMALS = {
	"FireSalamander": ("Fire Salamander", "living amphibian, made giant", "Ember Lava Amber Blue", 2.7, 0.0, 0.15,
		(("Real body shape, drawn", "salamander_side_drawing.jpg", (0, 0, 1, 0.75)),)),
	"Concavenator": ("Concavenator", "hunter with a hump", "Orange Red Black Sand", 3.4, 0.25, 0.3,
		(("Skull of a relative, Acrocanthosaurus", "acro_life_skull.jpg", (0, 0.46, 1, 1)), ("Relative's body outline", "acrocanthosaurus_body_outline.jpg"))),
	"Carnotaurus": ("Carnotaurus", "horned hunter", "Red Orange Brown Ash", 3.9, 0.15, 0.35,
		(("Real skull", "carno_skull.jpg"), ("Drawn alive", "carno_body_life.jpg"))),
	"Spinosaurus": ("Spinosaurus", "sail-backed fish hunter", "Red Orange Swamp Blue", 5.0, 0.95, 0.35,
		(("Scientists' reconstruction", "spino_flesh.jpg", (0, 0.39, 1, 0.71)), ("Skulls of its family, drawn", "spinosaur_skulls_compared.jpg"))),
	"TRex": ("T. Rex", "king of the dinosaurs", "Black Red Ash Brown", 5.4, 0.35, 0.55,
		(("Real skull", "trex_skull_side.jpg"), ("Copy of a real skull", "trex_skull_print.jpg"))),
}
LABELS = ["Side", "Front", "Back, three-quarter", "Face close-up", "Face from the front", "Skin close-up", "Mouth open", "Squint",
	"Next to a player", "Walking", "Running"]


def main():
	folder, name = sys.argv[1:3]
	samples = int(sys.argv[3]) if len(sys.argv) > 3 else 24
	only = {int(i) for i in sys.argv[4].split(",")} if len(sys.argv) > 4 else set(range(19))
	os.makedirs(TILES, exist_ok=True)
	os.makedirs(folder, exist_ok=True)
	title, what, colours, size, ahead, under, compare = ANIMALS[name]
	colours = colours.split()
	usual = colours[0]
	tile = lambda i: f"{TILES}/{name}_{i:02d}.png"
	labels = LABELS + [f"Colour {i + 1}: {c}" for i, c in enumerate(colours)] + ["Gold", "Diamond", "Gold face", "Head comparison: ours"] + [c[0] for c in compare]

	def scene(colour=usual):
		P.stage((W, H), samples)
		return P.bring(name, colour, (0, 0, 0), 0)

	def rest(arm):
		arm.animation_data.action = None
		for pb in arm.pose.bones:
			pb.matrix_basis = Matrix.Identity(4)

	for i, way in ((0, G.SIDE), (1, (0, 1, 0.1)), (2, (1, -0.95, 0.3))):
		if i in only:
			scene()
			G.fit(way)
			Z.render(tile(i))
	if 8 in only:
		scene()
		P.player((0, G.points()[:, 1].max() + 1.6, 0))
		G.fit((1, 0.5, 0.12))
		Z.render(tile(8))
	for i, clip, part in ((9, "Walk", 0.25), (10, "Run", 0.3)):
		if i in only:
			arm = scene()
			for a in list(bpy.data.actions):
				bpy.data.actions.remove(a)
			act = G.clips_of(name, [clip])[clip]
			Z.pose_at(arm, act, round(act.frame_range[1] * part))
			G.fit((1, 0.2, 0.12))
			Z.render(tile(i))
	if only & {3, 4, 5, 6, 7, 18}:
		arm = scene()
		for a in list(bpy.data.actions):
			bpy.data.actions.remove(a)
		acts = G.clips_of(name, ("Startle", "Struggle", "Squint"))
		jaw = (0, None)
		for clip in ("Startle", "Struggle"):
			for f in range(int(acts[clip].frame_range[1]) + 1):
				Z.pose_at(arm, acts[clip], f)
				M = arm.pose.bones["Jaw"].matrix_basis.copy()
				jaw = max(jaw, (M.to_quaternion().angle, M), key=lambda v: v[0])
		at = lambda n: arm.matrix_world @ arm.data.bones[n].head_local
		eyes = (at("LidL") + at("LidR")) / 2
		look = eyes + Vector((0, ahead, -under))
		flank = at("Hips").lerp(at("Head"), 0.35)
		for i, aim, way, near in ((3, look, (0.9, 0.6, 0.1), 1), (4, look, (0.05, 1, 0.08), 1), (5, flank, (1, 0.1, 0.12), 0.75),
				(6, look, (0.95, 0.5, 0.05), 1), (7, eyes.lerp(look, 0.3), (0.75, 0.75, 0.15), 0.55), (18, look, (1, 0, 0.02), 1)):
			if i not in only:
				continue
			rest(arm)
			if i == 6:
				arm.pose.bones["Jaw"].matrix_basis = jaw[1]
			elif i == 7:
				Z.pose_at(arm, acts["Squint"], 48)
			Z.camera(aim + Vector(way).normalized() * size * 5 * near, aim, lens=36 * 5 / 1.3)
			Z.render(tile(i))
	for k, colour in enumerate(colours):
		if 11 + k in only:
			scene(colour)
			G.fit(G.THREE)
			Z.render(tile(11 + k))
	for i, finish in ((15, "Gold"), (16, "Diamond"), (17, "Gold")):
		if i in only:
			F.clear()
			F.stage(W, H, samples)
			roots, obj, head, hips = F.bring(f"{name}_{usual}", finish)
			turn = Matrix.Rotation(math.pi / 2 - math.atan2(head[1] - hips[1], head[0] - hips[0]), 4, "Z")
			for r in roots:
				r.matrix_world = turn @ r.matrix_world
			if i < 17:
				G.fit(G.THREE)
			else:
				bpy.context.view_layer.update()
				arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
				at = lambda n: arm.matrix_world @ arm.data.bones[n].head_local
				aim = (at("LidL") + at("LidR")) / 2 + Vector((0, ahead, -under))
				Z.camera(aim + Vector((0.9, 0.6, 0.1)).normalized() * size * 5, aim, lens=36 * 5 / 1.3)
			Z.render(tile(i))

	# The sheet
	big, sub, small = (ImageFont.truetype(G.FONT % w, s) for w, s in (("ExtraBold", 150), ("SemiBold", 62), ("Bold", 42)))
	gap, bar, top = 24, 76, 330
	sheet = Image.new("RGB", (W * 3 + gap * 4, top + 7 * (H + bar + gap)), (38, 26, 24))
	d = ImageDraw.Draw(sheet)
	d.text((gap + 10, 30), title, font=big, fill="white")
	d.text((gap + 16, 220), f"{what[0].upper()}{what[1:]}, World 2: Lava Fields", font=sub, fill=(255, 190, 140))
	for i, label in enumerate(labels):
		x, y = gap + (i % 3) * (W + gap), top + i // 3 * (H + bar + gap)
		d.rectangle((x, y, x + W - 1, y + bar - 1), fill=(92, 52, 42))
		d.text((x + 20, y + bar / 2), label, font=small, fill="white", anchor="lm")
		if i < 19:
			sheet.paste(Image.open(tile(i)).convert("RGB"), (x, y + bar))
			continue
		_, path, *part = compare[i - 19]
		im = Image.open(os.path.join(REFS, path)).convert("RGB")
		if part:
			im = im.crop([round(p * im.size[k % 2]) for k, p in enumerate(part[0])])
		k = min(W / im.width, H / im.height)
		im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
		d.rectangle((x, y + bar, x + W - 1, y + bar + H - 1), fill="white")
		sheet.paste(im, (x + (W - im.width) // 2, y + bar + (H - im.height) // 2))
	sheet.save(os.path.join(folder, name.lower() + ".jpg"), quality=90)


if __name__ == "__main__":
	main()
