"""Builds World 2's bulls: three packs of six for Roblox, and a picture of each bull and of all of them.

    python assets/blender/bull_w2/build.py                  # everything
    python assets/blender/bull_w2/build.py --pack BullMine  # one pack
    python assets/blender/bull_w2/build.py --cards /tmp/cards [Look ...]   # one big picture of each look, out of the finished packs

--draft bakes small and fast into /tmp/w1draft. The packs can be built side by side, one process each.
"""
import math
import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import bpy  # noqa: E402
import bull_w2 as W2  # noqa: E402

BL = W2.BL
# Where the pictures are taken from: at the height of its back, a little from the side.
CARD = ((-13.4, -17.6, 9.2), (0, 0.2, 4.3), 34)


def neon(o, colour):
    """Glow parts in the game are plain neon of the look's own colour, and eyes are red."""
    m = bpy.data.materials.new(o.name)
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((v / 255) ** 2.2 for v in colour) + (1,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = 1.5
    o.data.materials[0] = m


def shine():
    out = {}
    for name in W2.FILES:
        out.update(sys.modules["bull_w2." + name].SHINE)
    return out


def load_packs(packs):
    """The finished packs, coloured as in the game: {look: {part: object}}."""
    keep = dict(BL.PACKS)
    BL.PACKS.clear()
    BL.PACKS.update({p: keep[p] for p in packs})
    models = {m[len("W1_Bull_"):]: parts for m, parts in BL.load().items()}
    BL.PACKS.clear()
    BL.PACKS.update(keep)
    for look, parts in models.items():
        one, two = shine()[look]
        for part, o in parts.items():
            if part.startswith(("Glow", "Eye")):
                neon(o, (255, 40, 30) if part.startswith("Eye") else two if part.startswith("Glow2") else one)
    return models


def cards(folder, looks):
    os.makedirs(folder, exist_ok=True)
    BL.T.clear_scene()
    BL.SA.setup_preview_scene((1280, 1000), 20)
    models = load_packs([p for p, names in W2.PACKS.items() if set(names) & set(looks)])
    for look in looks:
        for name, parts in models.items():
            for o in parts.values():
                o.hide_render = name != look
        BL.SA.render(os.path.join(folder, look + ".png"), *CARD)


def lineup():
    BL.T.clear_scene()
    BL.SA.setup_preview_scene((2400, 1300), 24)
    models = load_packs(W2.PACKS)
    for i, look in enumerate(W2.ORDER):                                # tier 19 front left, tier 36 back right
        for o in models[look].values():
            o.matrix_world = BL.Matrix.Translation(((i % 6 - 2.5) * 18, -14 + (i // 6) * 21, 0)) @ BL.Matrix.Rotation(math.radians(-32), 4, "Z")
    BL.SA.render(os.path.join("/tmp/w1draft" if BL.WP.DRAFT else BL.SA.PREV, "bull_lineup_w2.png"), (0, -122, 72), (0, 5, 0), 42)


def main():
    a = sys.argv
    W2.load()
    if "--cards" in a:
        at = a.index("--cards") + 1
        cards(a[at], [x for x in a[at + 1:] if x in W2.ORDER] or list(W2.ORDER))
        return
    if "--only-preview" not in a:
        for pack in [a[a.index("--pack") + 1]] if "--pack" in a else W2.PACKS:
            BL.WP.build_pack(pack)
            BL.WP.check(pack)
    if "--pack" not in a:
        lineup()


if __name__ == "__main__":
    main()
