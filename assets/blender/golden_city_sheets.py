"""One large labelled picture per Golden City animal, for Alex to approve: gem_sheets.py with these five animals.

    REFS=folder python assets/blender/golden_city_sheets.py OUT_FOLDER Griffin [samples] [only these tiles, by number: 0,3,14]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402

eyes_of = F.eyes_of
import gem_sheets as S  # noqa: E402

# gem_finishes.py (through gem_sheets.py) has its own eyes, and a gold body for every animal: here only the Griffin has one.
F.eyes_of = eyes_of
plain, furry = S.gem_finishes.old_bring, S.gem_finishes.bring
F.bring = lambda name, finish: (furry if name.startswith("Griffin") else plain)(name, finish)

S.PLACE = "Golden City"
S.ANIMALS = {
	"Griffin": ("griffin", "Griffin", "half golden eagle, half lion", "Tawny White Bronze Russet", 1.9, 0.3, 0.25, 0.4),
	"Tsintaosaurus": ("tsintaosaurus", "Tsintaosaurus", "crested duck-billed dinosaur", "Cream Rose Jade Brown", 2.9, 0.1, 0.25, 0.4),
	"Quetzalcoatlus": ("quetzalcoatlus", "Quetzalcoatlus", "giant pterosaur", "Sand DarkGrey Rust TealCrest", 5.6, 0.42, 0.25, 0.4),
	"Giganotosaurus": ("giganotosaurus", "Giganotosaurus", "giant meat-eating dinosaur", "Amber Black Jade Rust", 3.8, 0.2, 0.25, 0.4),
	"Brachiosaurus": ("brachiosaurus", "Brachiosaurus", "long-necked giant", "Moss Sandy SlateBlue ClayRed", 2.7, 0.2, 0.25, 0.4),
}
WHOLE = (0, 0, 1, 1)
S.COMPARE = {
	"Griffin": (("Real golden eagle", "eagle_head_big.jpg", (0, 0.03, 0.8, 0.78), False), ("Real golden eagles", "eagle_heads.jpg", (0, 0, 1, 0.78), False)),
	"Tsintaosaurus": (("Skull drawing", "tsintao_skull_big.jpg", WHOLE, False), ("Skulls and life drawings", "tsintao_skulls.jpg", WHOLE, False)),
	"Quetzalcoatlus": (("Your picture: horn", "alex_quetz_horn.jpg", WHOLE, False), ("Your picture: wings", "alex_quetz_wings.jpg", WHOLE, True)),
	"Giganotosaurus": (("Your picture: painting", "alex_giga_painting.jpg", WHOLE, False), ("Your picture: film", "alex_giga_film.jpg", WHOLE, False)),
	"Brachiosaurus": (("Museum skull (close relative)", "giraffatitan_skull_big.jpg", WHOLE, False), ("Skeleton drawing", "brachio_skeletal_big.jpg", WHOLE, False)),
}



def solid_wings(objects):
	"""Hiding back faces blackens the many layers of a folded wing in Cycles. Its feathers have an underside, so they can do without."""
	for o in objects:
		names = {g.index for g in o.vertex_groups if g.name.startswith("Wing")} if o.type == "MESH" else ()
		if not names:
			continue
		wing = [sum(g.weight for g in v.groups if g.group in names) > 0.5 for v in o.data.vertices]
		mat = o.data.materials[0].copy()
		nt = mat.node_tree
		for mix in [n for n in nt.nodes if n.type == "MIX_SHADER"]:
			nt.links.new(mix.inputs[1].links[0].from_socket, mix.outputs[0].links[0].to_socket)
			nt.nodes.remove(mix)
		o.data.materials.append(mat)
		for f in o.data.polygons:
			if wing[f.vertices[0]]:
				f.material_index = len(o.data.materials) - 1


wild, shiny = S.P.bring, F.bring


def bring_wild(*args):
	arm = wild(*args)
	solid_wings(S.bpy.data.objects)
	return arm


def bring_shiny(name, finish):
	out = shiny(name, finish)
	if finish == "Gold":
		solid_wings([out[1]])
	return out


S.P.bring, F.bring = bring_wild, bring_shiny

if __name__ == "__main__":
	S.main()
