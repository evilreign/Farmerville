"""The eighteen bulls of World 2, tiers 19 to 36: two for each zone, each more exotic than the one before.

They are made of the parts and joints of ../bull.py (read its top first), by the same rules. Three looks in each file here:
LOOKS = {name: function(site)} and PAINTS = {name: paint}. A paint starts with the look's own name, so that no two clash.

    python assets/blender/bull_w2/look.py Drill /tmp/drill.png    # quick pictures and checks of one look
    python assets/blender/bull_w2/build.py                        # the three packs to import, and the previews
"""
import os
import sys

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."),) if p not in sys.path]
sys.path[:0] = [os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))]
import importlib  # noqa: E402

import bull as BL  # noqa: E402

# The look of each tier from 19, by the pack it is in. The game has the same list in src/shared/Training/BullModels.luau.
PACKS = {
    "BullMine": ("Maverick", "Drill", "Geode", "Ruby", "Amber", "Tricera"),
    "BullDeep": ("Glowcap", "Moonmoth", "Prism", "Scorpion", "Mammoth", "Aurora"),
    "BullCore": ("Colossus", "Rex", "Phoenix", "Core", "Griffin", "Sun"),
}
FILES = ("mine1", "mine2", "deep1", "deep2", "core1", "core2")
ORDER = tuple(look for looks in PACKS.values() for look in looks)
GLOWS = ("eye",)


def load(only=None):
    """Reads the looks and adds them to bull.py's lists. only: just the file this look is in."""
    looks = {}
    for i, name in enumerate(FILES):
        if only and only not in ORDER[i * 3:i * 3 + 3]:
            continue
        m = importlib.import_module("bull_w2." + name)
        BL.B.PAINTS.update(m.PAINTS)
        for k in getattr(m, "GLOWS", ()):                            # paint of parts that shine: flat, with no shading
            BL.B.FINISH[k] = dict(ao_amt=0.0, edge_amt=0.0)
        looks.update(m.LOOKS)
    packs = {p: {"Bull_" + n: looks[n] for n in names if n in looks} for p, names in PACKS.items()}
    packs = {p: fns for p, fns in packs.items() if fns}
    BL.PACKS.update(packs)
    BL.P.ZONES.update(packs)
    BL.WP.PROPS.update(packs)
    for n in ORDER:                                                  # in this order, because a look's seed is its place in the list
        BL.ALL["Bull_" + n] = looks.get(n)
    return looks
