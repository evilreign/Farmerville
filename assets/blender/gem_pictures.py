"""Pictures of the five Gem Tunnels animals together, next to a player, for Alex to approve.

    python assets/blender/gem_pictures.py side|front|walk|run|startle|faces|colours|film OUT.png [samples]
"""

from __future__ import annotations

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fur_locks  # noqa: E402
import zone6_common as Z  # noqa: E402

ZOO = [("Dodo", "Grey", 1.6, 2.9), ("Procoptodon", "Tawny", 3.3, 5.4), ("IrishElk", "Chestnut", 10.2, 9.3), ("Andrewsarchus", "Brown", 2.9, 12.2),
	("Megatherium", "Brown", 5.1, 15.6)]  # colour, width and length


def box(c, s, colour, at):
	bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(at) + Vector(c))
	o = bpy.context.object
	o.scale = s
	bpy.ops.object.transform_apply(location=False, scale=True)
	b = o.modifiers.new("Soft", "BEVEL")
	b.width, b.segments = 0.12, 3
	m = bpy.data.materials.new("Player")
	m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
	o.data.materials.append(m)


def player(at):
	"""A blocky player, 5.2 studs tall, facing the camera's side."""
	skin, shirt, jeans = (0.85, 0.6, 0.25), (0.05, 0.25, 0.65), (0.05, 0.1, 0.2)
	for x in (-0.5, 0.5):
		box((x, 0, 1.0), (0.96, 0.96, 2.0), jeans, at)
		box((x * 3, 0, 3.0), (0.96, 0.96, 2.0), skin, at)
	box((0, 0, 3.0), (2, 1, 2), shirt, at)
	box((0, 0, 4.6), (1.2, 1.2, 1.2), skin, at)


def bring(name, colour, at, yaw, clip="Idle", f=0):
	bpy.ops.object.select_all(action="DESELECT")
	had = set(bpy.data.objects)
	acts = set(bpy.data.actions)
	bpy.ops.import_scene.gltf(filepath=os.path.join(Z.OUT_ANIMALS, f"{name}_{colour}.glb"))
	new = [o for o in bpy.data.objects if o not in had]
	arm = next(o for o in new if o.type == "ARMATURE")
	top = arm
	while top.parent:
		top = top.parent
	top.rotation_mode = "XYZ"
	top.location, top.rotation_euler = at, (0, 0, math.radians(yaw))
	for a in bpy.data.actions:
		if a not in acts and a.name.split("|")[0].split(".")[0].split("_")[0] == clip:
			for pb in arm.pose.bones:
				pb.matrix_basis = Matrix.Identity(4)
			Z.pose_at(arm, a, f)
			# Keep this frame: every animal has its own time.
			held = {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}
			arm.animation_data.action = None
			for pb in arm.pose.bones:
				pb.matrix_basis = held[pb.name]
	for o in new:
		if o.name.startswith("Icosphere"):
			o.hide_render = True
		elif o.type == "MESH":  # as in Roblox: the back of a lock of hair isn't drawn
			for m in o.data.materials:
				fur_locks.cull(m)
	return arm


def stage(size, samples):
	"""The usual meadow, without its green light on bellies and antlers."""
	Z.render_setup(size, samples)
	nt = bpy.data.materials["Ground"].node_tree
	path, mix = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMix")
	mix.data_type = "RGBA"
	mix.inputs[6].default_value, mix.inputs[7].default_value = (0.3, 0.3, 0.27, 1), (0.2, 0.45, 0.07, 1)
	nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
	nt.links.new(mix.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"])


def main():
	what, out = sys.argv[1:3]
	samples = int(sys.argv[3]) if len(sys.argv) > 3 else 24
	size = dict(side=(2400, 700), front=(2200, 900)).get(what)
	if what == "side":
		stage(size, samples)
		x = 0.0
		for name, colour, w, l in ZOO:
			bring(name, colour, (0, x + l / 2, 0), 0)
			x += l + 1.2
			if name == "Procoptodon":
				player((0, x + 1.4, 0))
				x += 4.2
		Z.camera((70, x / 2, 9), (0, x / 2, 4.6), lens=36 * 70 / (x * 1.02))
		Z.render(out)
	elif what == "front":
		stage(size, samples)
		x = 0.0
		for name, colour, w, l in ZOO:
			bring(name, colour, (-(x + w / 2), -l / 2, 0), 0)
			x += w + 1.4
			if name == "Procoptodon":
				player((-(x + 1.6), -1, 0))
				x += 4.6
		Z.camera((-x / 2, 55, 8), (-x / 2, 0, 4.9), lens=36 * 57 / (x * 1.04))
		Z.render(out)
	elif what in ("walk", "run", "startle"):  # one animal a row, five moments
		clip = what.title()
		tiles = []
		for name, colour, w, l in ZOO:
			stage((520, 400), samples)
			arm = bring(name, colour, (0, 0, 0), 0)
			acts = {a.name.split("|")[0].split(".")[0].split("_")[0]: a for a in bpy.data.actions}
			n = acts[clip].frame_range[1]
			H = dict(IrishElk=12, Procoptodon=8.5).get(name, 5)
			S = max(l * 1.12, H * 1.4)
			Z.camera((S * 2.6, S * 0.5, S * 0.42), (0, 0, S * 0.3), lens=36 * 2.7 / 1.1)
			for k in range(5):
				Z.pose_at(arm, acts[clip], round(n * k / 5))
				p = f"/tmp/gems/pics/{what}_{name}_{k}.png"
				Z.render(p)
				tiles.append(p)
		Z.grid_tiles(tiles, 520, 400, 5, out)
	elif what == "colours":  # one animal a row, its four colours
		tiles = []
		colours = dict(Dodo="Grey Brown Dark White", Procoptodon="Tawny Grey Rust Cream", IrishElk="Chestnut Dark Dun White",
			Andrewsarchus="Brown Grey Rust Pale", Megatherium="Brown Rust Dark Blond")
		for name, _, w, l in ZOO:
			H = dict(IrishElk=11.5, Procoptodon=7.2, Dodo=3.3, Andrewsarchus=6.1, Megatherium=7.3)[name]
			for c in colours[name].split():
				stage((560, 400), samples)
				bring(name, c, (0, 0, 0), 0)
				S = max(l * 1.0, H * 1.5)
				Z.camera((S * 2.4, S * 1.5, S * 0.7), (0, l * 0.04 if name == "Andrewsarchus" else 0, H * 0.48), lens=36 * 2.9 / (1.18 if name == "Andrewsarchus" else 1.08))
				p = f"/tmp/gems/pics/colour_{name}_{c}.png"
				Z.render(p)
				tiles.append(p)
		Z.grid_tiles(tiles, 560, 400, 4, out)
	elif what == "film":  # OUT is a folder; then samples, first frame, step: 3 s of Walk, then 2.5 s of Run
		stage((1600, 460), samples)
		first, step = int(sys.argv[4]), int(sys.argv[5])
		x, held = 0.0, []
		for name, colour, w, l in ZOO:
			had = set(bpy.data.actions)
			arm = bring(name, colour, (0, x + l / 2, 0), 0)
			x += l + 1.6
			acts = {a.name.split("|")[0].split(".")[0].split("_")[0]: a for a in bpy.data.actions if a not in had}
			moves = {}
			for clip in ("Walk", "Run"):
				n = round(acts[clip].frame_range[1])
				moves[clip] = []
				for f in range(n):
					Z.pose_at(arm, acts[clip], f)
					moves[clip].append({pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones})
			arm.animation_data.action = None
			held.append((arm, moves))
		Z.camera((70, x / 2, 9), (0, x / 2 - 0.8, 5.0), lens=36 * 70 / (x * 1.01))
		for f in range(first, 132, step):
			for arm, moves in held:
				m = moves["Walk" if f < 72 else "Run"]
				for n, M in m[f % len(m)].items():
					arm.pose.bones[n].matrix_basis = M
			Z.render(f"{out}/{f:04d}.png")
	elif what == "faces":  # one animal a row: at rest, from the front, the widest mouth, the squint, the blink
		tiles = []
		for name, colour, w, l in ZOO:
			stage((520, 440), samples)
			arm = bring(name, colour, (0, 0, 0), 0)
			for a in list(bpy.data.actions):
				bpy.data.actions.remove(a)
			acts = {}
			for clip in ("Startle", "Struggle", "Squint", "Blink"):
				had = set(bpy.data.objects)
				bpy.ops.import_scene.gltf(filepath=os.path.join(Z.OUT_CLIPS, f"{name}_{clip}.glb"))
				for o in [o for o in bpy.data.objects if o not in had]:
					bpy.data.objects.remove(o)
				acts[clip] = next(a for a in bpy.data.actions if a not in acts.values())

			def rest():
				for pb in arm.pose.bones:
					pb.matrix_basis = Matrix.Identity(4)
			jaw = (0, None)
			for clip in ("Startle", "Struggle"):
				for f in range(int(acts[clip].frame_range[1]) + 1):
					Z.pose_at(arm, acts[clip], f)
					M = arm.pose.bones["Jaw"].matrix_basis.copy()
					jaw = max(jaw, (M.to_quaternion().angle, M), key=lambda v: v[0])
			bones = arm.data.bones
			at = lambda n: arm.matrix_world @ bones[n].head_local
			eyes = (at("LidL") + at("LidR")) / 2
			size = dict(Dodo=0.75, Procoptodon=1.5, IrishElk=1.7, Andrewsarchus=3.4, Megatherium=2.1)[name]
			look = eyes + Vector((0, size * dict(Dodo=0.35, IrishElk=0.3, Andrewsarchus=0.2, Megatherium=0.25).get(name, 0.05), -size * 0.12))
			for k, (way, pose) in enumerate((((1, 0.35, 0.1), None), ((0.03, 1, 0.05), None), ((0.8, 0.7, 0.1), "Jaw"), ((0.75, 0.75, 0.15), "Squint"), ((0.75, 0.75, 0.15), "Blink"))):
				if arm.animation_data:
					arm.animation_data.action = None
				rest()
				if pose == "Jaw":
					arm.pose.bones["Jaw"].matrix_basis = jaw[1]
				elif pose:
					Z.pose_at(arm, acts[pose], 48 if pose == "Squint" else 2)
				near = 0.62 if k > 2 else 1
				aim = look if k < 3 else eyes + (look - eyes) * 0.4
				Z.camera(aim + Vector(way).normalized() * size * 5 * near, aim, lens=36 * 5 / 1.75)
				p = f"/tmp/gems/pics/face_{name}_{k}.png"
				Z.render(p)
				tiles.append(p)
		Z.grid_tiles(tiles, 520, 440, 5, out)


if __name__ == "__main__":
	main()
