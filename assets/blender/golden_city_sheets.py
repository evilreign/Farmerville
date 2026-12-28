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
	"Quetzalcoatlus": (("Life drawing", "quetz_walking_big.jpg", (0.02, 0, 0.92, 0.82), True), ("Skull and skeletons", "quetz_1.jpg", WHOLE, True)),
	"Giganotosaurus": (("Skull drawing", "giga_skull_big.jpg", WHOLE, False), ("Museum skulls", "giga_skulls.jpg", WHOLE, False)),
	"Brachiosaurus": (("Museum skull (close relative)", "giraffatitan_skull_big.jpg", WHOLE, False), ("Skeleton drawing", "brachio_skeletal_big.jpg", WHOLE, False)),
}

if __name__ == "__main__":
	S.main()
