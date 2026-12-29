"""One large labelled picture per Bone Canyon animal, and one of all five together, for Alex to approve.

    /tmp/bvenv/bin/python assets/blender/w2z7_sheets.py Velociraptor [samples] [only these tiles, by number: 0,3,14]
    /tmp/bvenv/bin/python assets/blender/w2z7_sheets.py overview [samples]     after the five sheets: their tiles and a line-up

Written to /mnt/project-files/world2-animals/bone-canyon (or OUT_FOLDER). Tiles are kept in /tmp/w2z7_sheets, so one can be
made again without the rest; 99 as tile number only puts the sheet together. Gold needs `w2z7_finishes.py bake`.
"""

from __future__ import annotations

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finishes as F  # noqa: E402
import gem_pictures as P  # noqa: E402
import w2z7_finishes as W2  # noqa: E402  (teaches finishes these animals)
import zone6_common as Z  # noqa: E402

W, H = 880, 640
TILES = "/tmp/w2z7_sheets"
FOLDER = os.environ.get("OUT_FOLDER", "/mnt/project-files/world2-animals/bone-canyon")
FONT = "/usr/share/fonts/opentype/inter/Inter-%s.otf"
SAND, SAND_IN_SUN, SKY = (0.43, 0.27, 0.15, 1), (0.36, 0.27, 0.19, 1), (0.45, 0.67, 0.92, 1)  # the second under the light of finishes.py
FOOT = ("Foot", "foot", (0.85, 0.75, 0.4))
HAND = ("Hand", ("LegFR_Hoof",), (1, 0.45, 0.1))
# File name, name on the sheet, what it was, the four colours (first: the usual one), and
# two close-ups: label, what to frame (bones, or a function of the points), and where to look from.
ANIMALS = {
	"Velociraptor": ("velociraptor", "Velociraptor", "small, quick hunter", "Tan Olive Slate Rust", FOOT, HAND),
	"Utahraptor": ("utahraptor", "Utahraptor", "the biggest raptor", "Brown Sand Red Grey", FOOT, HAND),
	"Pachycephalosaurus": ("pachycephalosaurus", "Pachycephalosaurus", "plant-eater with a domed skull", "Sandy Blue Clay Moss", FOOT, HAND),
	"Stegosaurus": ("stegosaurus", "Stegosaurus", "plant-eater with plates and tail spikes", "Olive Slate Sandy Rust",
		("Plates", "plates", (1, 0.45, 0.3)), ("Tail spikes", "tail", (1, -0.1, 0.5))),
	"Pteranodon": ("pteranodon", "Pteranodon", "flying reptile, on the ground", "Red Blue Yellow Black",
		("Folded wing", ("LegFR_Lower", "WingR1", "WingR2"), (1, -0.25, 0.12)), ("Hand", ("LegFR_Hoof",), (1, 0.6, 0.25))),
}
COLOUR_NAMES = {("Pteranodon", "Black"): "Black and white"}
CLOSER = {"Pteranodon": 0.95}  # so long a head: from in front only what lies this near to the eyes, in studs, has to be in the picture
SIDE, THREE = (1, 0, 0.1), (1, 0.62, 0.26)
FACE = ("Head", "Jaw", "LidR", "LidLowR", "LidL", "LidLowL")
N = 20


def points(bones=None):
	"""Every corner of what is drawn, except the ground; or only what hangs on these bones."""
	dg = bpy.context.evaluated_depsgraph_get()
	out = []
	for o in bpy.context.scene.objects:
		if o.type != "MESH" or o.hide_render or o.name.startswith(("Ground", "Icosphere")):
			continue
		me = o.evaluated_get(dg).data
		co = np.empty(len(me.vertices) * 3, np.float32)
		me.vertices.foreach_get("co", co)
		m = np.array(o.matrix_world)
		co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
		if bones:
			mine = {g.index for g in o.vertex_groups if g.name in bones}
			co = co[[sum(g.weight for g in v.groups if g.group in mine) > 0.6 for v in o.data.vertices]]
		out.append(co)
	return np.concatenate(out)


def fit(way, fill=0.92, co=None):
	"""A camera looking from `way` that has the whole animal (or the points `co`) in the picture."""
	bpy.context.view_layer.update()
	co = points() if co is None else co
	d = np.array(Vector(way).normalized())
	right = np.cross((0, 0, 1), d)
	right /= np.linalg.norm(right)
	up = np.cross(d, right)
	aim, away = (co.max(0) + co.min(0)) / 2, np.ptp(co, 0).max() * 3
	lens = 70
	res = bpy.context.scene.render
	half = np.array([18 / lens, 18 / lens * res.resolution_y / res.resolution_x])
	for _ in range(25):
		rel = co - (aim + d * away)
		deep = -(rel @ d)
		s = np.stack([rel @ right / deep, rel @ up / deep], 1)
		lo, hi = s.min(0), s.max(0)
		mid = (lo + hi) / 2
		aim = aim + (right * mid[0] + up * mid[1]) * away
		away *= max((hi - lo) / 2 / half) / fill
	Z.camera(aim + d * away, aim, lens=lens)


def calm_sky():
	"""One plain blue behind the animal; its light and its reflections stay as they are."""
	nt = bpy.context.scene.world.node_tree
	out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
	old = out.inputs["Surface"].links[0].from_socket
	path, mix, back = (nt.nodes.new("ShaderNode" + n) for n in ("LightPath", "MixShader", "Background"))
	back.inputs[0].default_value = SKY
	nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
	nt.links.new(old, mix.inputs[1])
	nt.links.new(back.outputs[0], mix.inputs[2])
	nt.links.new(mix.outputs[0], out.inputs["Surface"])


def stage(size, samples):
	Z.render_setup(size, samples)
	bpy.context.scene.render.threads = 3
	bpy.data.materials["Ground"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SAND
	calm_sky()


def clip_of(name, clip):
	"""Only this clip's action, from its own file."""
	had, acts = set(bpy.data.objects), set(bpy.data.actions)
	bpy.ops.import_scene.gltf(filepath=os.path.join(Z.OUT_CLIPS, f"{name}_{clip}.glb"))
	for o in [o for o in bpy.data.objects if o not in had]:
		bpy.data.objects.remove(o)
	return next(a for a in bpy.data.actions if a not in acts)


def widest(arm, name):
	"""How the jaw bone stands when the mouth is open furthest in the clips."""
	best = (-1, None)
	for clip in ("Startle", "Struggle"):
		act = clip_of(name, clip)
		for f in range(int(act.frame_range[1]) + 1):
			Z.pose_at(arm, act, f)
			M = arm.pose.bones["Jaw"].matrix_basis.copy()
			best = max(best, (M.to_quaternion().angle, M), key=lambda v: v[0])
	return best[1]


def stride(arm, act):
	"""The moment of a gait with the feet furthest apart."""
	def reach(f):
		Z.pose_at(arm, act, f)
		y = [(arm.matrix_world @ pb.head).y for pb in arm.pose.bones if pb.name.startswith("LegB") and pb.name.endswith("_Hoof")]
		return max(y) - min(y)
	Z.pose_at(arm, act, max(range(int(act.frame_range[1])), key=reach))


def rest(arm):
	if arm.animation_data:
		arm.animation_data.action = None
	for pb in arm.pose.bones:
		pb.matrix_basis = Matrix.Identity(4)
	bpy.context.view_layer.update()


def player(y):
	"""A player beside the animal's line, facing us."""
	had = set(bpy.data.objects)
	P.player((0, 0, 0))
	for o in set(bpy.data.objects) - had:
		o.matrix_world = Matrix.Translation((0, y, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ o.matrix_world


def part_of(arm, what):
	"""The points of a close-up."""
	if not isinstance(what, str):
		return points(what)
	if what == "foot":  # with a raised claw that hangs on the bone above
		co, ball = points(("LegBR_Hoof", "LegBR_Hock")), arm.matrix_world @ arm.data.bones["LegBR_Hoof"].head_local
		return co[(co[:, 1] > ball.y) | (co[:, 2] < ball.z)]
	co, y = points(), lambda n: (arm.matrix_world @ arm.data.bones[n].head_local).y
	hips = (arm.matrix_world @ arm.data.bones["Hips"].head_local).z
	if what == "plates":
		return co[(co[:, 2] > hips) & (co[:, 1] < y("Neck")) & (co[:, 1] > co[:, 1].min() + np.ptp(co[:, 1]) * 0.28)]
	return co[co[:, 1] < co[:, 1].min() + np.ptp(co[:, 1]) * 0.2]


def skin(arm, species):
	"""A piece of flank, 38 scales wide."""
	bones, co = arm.data.bones, points()
	y = (bones["Hips"].head_local.y + bones["Chest"].head_local.y) / 2
	way = np.array(Vector((1, 0.1, 0.22)).normalized())
	trunk = points(("Hips", "Spine", "Chest", "FlankR"))
	near = trunk[abs(trunk[:, 1] - y) < np.ptp(co[:, 1]) * 0.03]
	if species == "Stegosaurus":  # not the plates along its back
		near = near[near[:, 2] < 5]
	at = near[(near @ way).argmax()]
	wide = W2.kind(species).SCALE * 38
	Z.camera(at + way * wide * 4, at, lens=36 * 4)


def draw_tiles(name, samples, only):
	_, _, _, colours, *extra = ANIMALS[name]
	colours = colours.split()
	usual = colours[0]
	tile = lambda i: f"{TILES}/{name}_{i:02d}.png"

	def scene(colour=usual):
		stage((W, H), samples)
		arm = P.bring(name, colour, (0, 0, 0), 0)
		for a in list(bpy.data.actions):
			bpy.data.actions.remove(a)
		return arm

	for i, way in ((0, SIDE), (1, (0, 1, 0.1)), (2, (1, -0.95, 0.3))):
		if i in only:
			scene()
			fit(way)
			Z.render(tile(i))
	if 3 in only:
		scene()
		player(points()[:, 1].max() + 2.4)
		fit((1, 0.25, 0.12))
		Z.render(tile(3))
	if only & set(range(4, 12)):
		arm = scene()
		rest(arm)
		for i, way in ((4, (1, 0.02, 0.03)), (5, (0.8, 0.72, 0.16)), (6, (0, 1, 0.06))):
			if i in only:
				co = points(FACE)
				if name in CLOSER and i != 4:
					eyes = sum((np.array(arm.matrix_world @ arm.data.bones[n].head_local) for n in ("LidL", "LidR")), np.zeros(3)) / 2
					co = co[np.linalg.norm(co - eyes, axis=1) < CLOSER[name]]
				fit(way, 0.8, co)
				Z.render(tile(i))
		if 7 in only:
			skin(arm, name)
			Z.render(tile(7))
		if 8 in only:
			jaw = widest(arm, name)
			rest(arm)
			arm.pose.bones["Jaw"].matrix_basis = jaw
			bpy.context.view_layer.update()
			fit((0.95, 0.5, 0.05), 0.8, points(FACE))
			Z.render(tile(8))
		if 9 in only:
			rest(arm)
			Z.pose_at(arm, clip_of(name, "Squint"), 48)
			fit((0.85, 0.62, 0.12), 0.95, points(FACE))
			# Nearer, on the eye, with the front of the face still in the picture.
			cam = bpy.context.scene.camera
			at = lambda n: arm.matrix_world @ arm.pose.bones[n].head
			face = points(FACE)
			aim = at("LidR") * 0.7 + Vector((face.max(0) + face.min(0)) / 2) * 0.3
			away = cam.location - Vector((face.max(0) + face.min(0)) / 2)
			Z.camera(aim + away * 0.55, aim, lens=70)
			Z.render(tile(9))
			rest(arm)
		for i, (_, what, way) in zip((10, 11), extra):
			if i in only:
				fit(way, 0.86 if what in ("plates", "tail") else 0.76, part_of(arm, what))
				Z.render(tile(i))
	for i, clip in ((12, "Walk"), (13, "Run")):
		if i in only:
			arm = scene()
			stride(arm, clip_of(name, clip))
			fit((1, 0.2, 0.12))
			Z.render(tile(i))
	for i, finish in ((14, "Gold"), (15, "Gold")):  # no diamond while its look is being redesigned
		if i in only:
			F.clear()
			F.stage(W, H, samples)
			cycles = bpy.context.scene.cycles  # gold beside gold must not come out black
			cycles.max_bounces = cycles.glossy_bounces = 5
			bpy.data.materials["Grass"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = SAND_IN_SUN
			calm_sky()
			roots, obj, head, hips = F.bring(f"{name}_{usual}", finish)
			turn = Matrix.Rotation(math.pi / 2 - math.atan2(head[1] - hips[1], head[0] - hips[0]), 4, "Z")
			for r in roots:
				r.matrix_world = turn @ r.matrix_world
			if i == 15:
				bpy.context.view_layer.update()
				co = points()
				front, high = co[:, 1].max(), co[co[:, 1] > co[:, 1].max() - 0.12 * np.ptp(co[:, 1])]
				size = (0.62 if name == "Pteranodon" else 0.17) * np.ptp(co[:, 1])  # its beak and crest are most of it
				fit((1, 0.5, 0.15), 0.8, co[(co[:, 1] > front - size) & (co[:, 2] > high[:, 2].min() - 0.05)])
			else:
				fit(THREE)
			Z.render(tile(i))
	for k, colour in enumerate(colours):
		if 16 + k in only:
			scene(colour)
			fit(THREE)
			Z.render(tile(16 + k))


INK, PAPER, BAR = (38, 34, 30), (250, 247, 241), (74, 62, 50)
GAP, STRIP, TOP = 24, 76, 310


def font(weight, size):
	return ImageFont.truetype(FONT % weight, size)


def page(columns, rows, title, subtitle, more=0):
	sheet = Image.new("RGB", (W * columns + GAP * (columns + 1), TOP + rows * (H + STRIP + GAP) + more), PAPER)
	d = ImageDraw.Draw(sheet)
	d.text((GAP + 6, 24), title, font=font("ExtraBold", 150), fill=INK)
	d.text((GAP + 12, 212), subtitle, font=font("SemiBold", 58), fill=(150, 92, 40))
	return sheet, d


def put(sheet, d, path, label, column, row):
	x, y = GAP + column * (W + GAP), TOP + row * (H + STRIP + GAP)
	d.rectangle((x, y, x + W - 1, y + STRIP - 1), fill=BAR)
	d.text((x + 20, y + STRIP / 2), label, font=font("Bold", 46), fill="white", anchor="lm")
	sheet.paste(Image.open(path).convert("RGB"), (x, y + STRIP))


def compose(name):
	file, title, what, colours, one, two = ANIMALS[name]
	labels = ["Side", "Front", "Back, three-quarter", "Next to a player", "Face, side", "Face, three-quarter", "Face, front", "Skin close-up",
		"Mouth open", "Squint", one[0], two[0], "Walking", "Running", "Gold", "Gold, face"]
	labels += [f"Colour {i + 1}: {COLOUR_NAMES.get((name, c), c)}" for i, c in enumerate(colours.split())]
	sheet, d = page(4, 5, title, f"{what[0].upper()}{what[1:]}. World 2, Bone Canyon")
	for i, label in enumerate(labels):
		put(sheet, d, f"{TILES}/{name}_{i:02d}.png", label, i % 4, i // 4)
	path = os.path.join(FOLDER, file + ".jpg")
	sheet.save(path, quality=90, subsampling=0)
	print("wrote", path, sheet.size, os.path.getsize(path) // 1024, "KB", flush=True)


def line_up(path, size, samples, names):
	"""All to scale in one row with a player, seen from the side."""
	stage(size, samples)
	y, spots = 0.0, []
	for name in names:
		_, title, _, colours, *_ = ANIMALS[name]
		had = set(bpy.data.objects)
		P.bring(name, colours.split()[0], (0, 0, 0), 0)
		new = [o for o in bpy.data.objects if o not in had]
		bpy.context.view_layer.update()
		others = {o: o.hide_render for o in bpy.data.objects if o not in new}
		for o in others:
			o.hide_render = True
		co = points()
		for o, was in others.items():
			o.hide_render = was
		move = y - co[:, 1].min()
		for o in new:
			if o.parent is None:
				o.location.y += move
		spots.append((title, y + np.ptp(co[:, 1]) / 2))
		y += np.ptp(co[:, 1]) + 1.3
		if name == "Velociraptor":
			player(y + 2)
			spots.append(("Player", y + 2))
			y += 5.3
	fit((1, 0, 0.07), 0.95)
	bpy.context.view_layer.update()
	from bpy_extras.object_utils import world_to_camera_view
	at = [(t, world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector((0, v, 0)))) for t, v in spots]
	Z.render(path)
	return [(t, p.x * size[0]) for t, p in at]


def overview(samples):
	columns = (("Side", 0), ("Front", 1), ("Face", 5), ("Walking", 12), ("Next to a player", 3))
	names = [n for n in ANIMALS if os.path.exists(f"{TILES}/{n}_00.png")]
	print("not drawn yet:", ", ".join(n for n in ANIMALS if n not in names) or "none", flush=True)
	wide = 5 * W + 4 * GAP
	tall = 860
	sheet, d = page(5, len(names), "Bone Canyon", "The five animals of World 2, zone 7", tall + STRIP + 90)
	for r, name in enumerate(names):
		for c, (label, i) in enumerate(columns):
			put(sheet, d, f"{TILES}/{name}_{i:02d}.png", ANIMALS[name][1] + ("" if c == 0 else f": {label.lower()}"), c, r)
	y = TOP + len(names) * (H + STRIP + GAP)
	d.rectangle((GAP, y, GAP + wide - 1, y + STRIP - 1), fill=BAR)
	d.text((GAP + 20, y + STRIP / 2), "All to scale", font=font("Bold", 46), fill="white", anchor="lm")
	path = f"{TILES}/line-up.png"
	marks = line_up(path, (wide, tall), samples, names)
	sheet.paste(Image.open(path).convert("RGB"), (GAP, y + STRIP))
	for text, x in marks:
		d.text((GAP + x, y + STRIP + tall + 45), text, font=font("Bold", 46), fill=INK, anchor="mm")
	path = os.path.join(FOLDER, "all-five.jpg")
	sheet.save(path, quality=88)
	print("wrote", path, sheet.size, os.path.getsize(path) // 1024, "KB", flush=True)


if __name__ == "__main__":
	name = sys.argv[1]
	samples = int(sys.argv[2]) if len(sys.argv) > 2 else 32
	os.makedirs(TILES, exist_ok=True)
	os.makedirs(FOLDER, exist_ok=True)
	if name == "overview":
		overview(samples)
	else:
		draw_tiles(name, samples, {int(i) for i in sys.argv[3].split(",")} if len(sys.argv) > 3 else set(range(N)))
		compose(name)
