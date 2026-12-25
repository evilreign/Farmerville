"""The training grounds: the speed minigame's first course, as one pack to import.

    python assets/blender/training.py                  # assets/World1/W1Pack_Training.glb + texture + previews
    python assets/blender/training.py --draft          # quick low-quality run into /tmp/w1draft
Options: --no-preview

One file, 8 models, one texture. It follows the pack rules of world1_packs.py (meshes named <Model>__<Part>, models
in a row along +X in alphabetical order, fronts facing -Y), so Assets.splitPacks takes it apart like the scenery packs.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402
import world1_packs as WP  # noqa: E402
import world1_props as P  # noqa: E402

V, TAU, sol = B.V, math.tau, P.sol

B.PAINTS.update({
    "clod": sol((112, 78, 54), (158, 116, 80), 1.2),
    "hole": sol((58, 40, 32), (84, 60, 46), 1.0),
    "mudwet": sol((92, 64, 46), (134, 98, 70), 0.8),
    "mudshine": sol((140, 112, 92), (182, 156, 132), 0.8),
    "check_w": sol((236, 230, 216), (255, 252, 244)), "check_b": sol((58, 62, 74), (84, 88, 100)),
    "stripe_r": sol((206, 44, 38), (232, 66, 52), 0.8),
    "corn": ("tiles", dict(c0=(240, 180, 52), c1=(255, 224, 110), w=0.22, hz=0.2, scallop=True)),
    "husk": sol((112, 168, 70), (168, 208, 104), 1.0),
    "whiterail": ("planks", dict(c0=(228, 224, 212), c1=(252, 250, 242), w=6.0, mode="h", gap=(196, 190, 176), grain=0.5)),
    "coop": ("planks", dict(c0=(190, 84, 64), c1=(218, 112, 84), w=0.7, mode="v", gap=(126, 54, 44))),
    "iron": sol((84, 90, 104), (132, 140, 154), 0.6),
    "goldtrim": sol((222, 168, 66), (252, 216, 122), 0.8),
})


def ring(n, r, z, wob=0.0, seed=0):
    return [V(math.cos(TAU * i / n) * r * (1 + wob * math.sin(i * 2.4 + seed)), math.sin(TAU * i / n) * r * (1 + wob * math.sin(i * 2.4 + seed)), z) for i in range(n)]


def smooth(pts, rads, per=3):
    """The same tube with a curve through its points instead of corners (Catmull-Rom)."""
    pts, out, r = [Vector(p) for p in pts], [], []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(per):
            t = j / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
            r.append(rads[i] + (rads[i + 1] - rads[i]) * t)
    return out + [pts[-1]], r + [rads[-1]]


def board(k, w, h, z, y=-0.5):
    """A sign board; the game writes on its Sign part, so this is just the frame round it."""
    for zz in (z - h / 2 - 0.18, z + h / 2 + 0.18):
        k.box((w + 0.9, 0.5, 0.42), (0, y, zz), "timber", 0.08)
    for x in (-w / 2 - 0.2, w / 2 + 0.2):
        k.box((0.42, 0.52, h + 0.5), (x, y, z), "timber_v", 0.08)


def arch(s, w, h):
    k = s.k
    for x in (-w / 2, w / 2):
        k.tube([(x, 0, 0), (x * 1.005, 0, h * 0.5), (x, 0, h + 1.2)], [0.75, 0.62, 0.56], "bark", 10)
        k.lathe([(0.6, 0), (0.66, 0.18), (0, 0.55)], 10, "oak", at=(x, 0, h + 1.15))
        k.lathe([(0.8, 0), (0.8, 0.5)], 10, "rope", at=(x, 0, h - 0.4))
        for a in range(5):
            s.rock((1.5, 1.2, 0.9), (x + math.cos(a * 1.26) * 1.0, math.sin(a * 1.26) * 1.0, 0), "drystone")
        k.beam((x - math.copysign(0.4, x), 0, h - 3.6), (x - math.copysign(3.2, x), 0, h - 0.2), 0.42, 0.42, (0, 1, 0), "logwall", 0.08)
    k.tube([(-w / 2 - 1.4, 0, h), (0, 0, h + 0.18), (w / 2 + 1.4, 0, h)], [0.5, 0.54, 0.5], "logwall", 10)


def arch_speed(s):
    w, h = 21.0, 13.0
    arch(s, w, h)
    board(s.k, 11.0, 2.4, h - 1.7, -0.7)
    s.part("Sign").box((11.0, 0.3, 2.4), (0, -0.7, h - 1.7), "planks_red", 0.03)
    k = s.k
    for i in range(12):                                    # chequered cloth over the beam
        for j in range(2):
            k.box((0.86, 0.12, 0.86), ((i - 5.5) * 0.86, -0.62, h + 0.45 + j * 0.86), "check_w" if (i + j) % 2 else "check_b", 0.0)
    k.box((10.6, 0.3, 0.24), (0, -0.62, h + 1.85), "timber", 0.05)
    z = h + 2.0                                            # a rooster weathervane
    k.tube([(0, 0, h), (0, 0, z + 1.4)], [0.14, 0.1], "iron", 6)
    k.box((3.4, 0.14, 0.16), (0, 0, z + 1.2), "iron", 0.03)
    q = z - 0.05
    body = [(-1.0, 2.2), (-0.3, 1.95), (0.35, 2.2), (0.62, 3.0), (0.85, 3.35), (1.2, 3.3), (1.32, 3.05), (1.72, 2.88), (1.3, 2.74), (1.12, 2.4), (1.08, 1.9), (0.7, 1.45), (0.1, 1.25), (-0.6, 1.4)]
    k.prism([(x, q + y) for x, y in body], -0.13, 0.13, "goldtrim", axis="Y", bevel=0.03)
    for tail in ([(-0.5, 1.6), (-0.9, 2.3), (-1.3, 3.2), (-1.9, 3.5), (-1.7, 2.6), (-1.2, 1.8)], [(-0.6, 1.5), (-1.3, 2.1), (-2.1, 2.6), (-2.6, 2.3), (-2.0, 1.8), (-1.2, 1.4)]):
        k.prism([(x, q + y) for x, y in tail], -0.09, 0.09, "goldtrim", axis="Y", bevel=0.02)
    k.prism([(x, q + y) for x, y in ((0.7, 3.2), (0.62, 3.75), (0.85, 3.5), (0.98, 3.9), (1.1, 3.5), (1.34, 3.7), (1.22, 3.2))], -0.11, 0.11, "vane_red", axis="Y")
    k.prism([(x, q + y) for x, y in ((1.2, 2.75), (1.42, 2.74), (1.4, 2.35), (1.22, 2.3))], -0.1, 0.1, "vane_red", axis="Y")


def hurdle(s):
    k = s.k
    for x in (-2.25, 2.25):
        k.beam((x, -0.85, 0), (x, 0.85, 2.0), 0.3, 0.3, (1, 0, 0), "whiterail", 0.05)
        k.beam((x, 0.85, 0), (x, -0.85, 2.0), 0.3, 0.3, (1, 0, 0), "whiterail", 0.05)
    k.tube([(-2.5, 0, 1.45), (2.5, 0, 1.45)], 0.27, "logwall", 8)
    for x in (-1.5, 0, 1.5):
        k.lathe([(0.29, -0.3), (0.29, 0.3)], 8, "vane_red", M=Matrix.Translation((x, 0, 1.45)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))


def bale(s):
    """A stack to run round, not jump. A jump lifts your feet 4.6 studs, so it has to be clearly taller than that,
    and the crossed striped planks on the runner's side say the lane is shut."""
    k = s.k
    rows = ((4.4, 2.5, 0.0, 2.3, 0.0, 0.0), (4.1, 2.35, 2.3, 4.5, 0.08, 0.05), (3.6, 2.2, 4.5, 6.6, -0.1, -0.07))
    for w, d, z0, z1, x, rz in rows:
        z, h = (z0 + z1) / 2, z1 - z0
        for e in (-1, 1):                                  # two bales side by side
            k.box((w / 2 - 0.05, d, h), (x + e * w / 4, 0.1, z), "hay", 0.16, rz=rz)
            k.box((0.13, d + 0.07, h + 0.05), (x + e * w / 4, 0.1, z), "rope", 0.03, rz=rz)
    s.rock((3.0, 2.0, 0.9), (0, 0.1, 6.45), "hay")
    for x, lean in ((-1.15, -0.2), (1.2, 0.16)):           # pitchforks stuck in the top, tines up
        up = V(lean, 0, 1).normalized()
        side = V(up.z, 0, -up.x)
        at = V(x, 0.2, 5.9)
        k.tube([at, at + up * 2.0], [0.11, 0.1], "oak", 7)
        k.tube([at + up * 2.0 - side * 0.48, at + up * 2.0 + side * 0.48], 0.085, "iron", 6)
        for t in (-0.48, 0, 0.48):
            k.tube([at + up * 2.0 + side * t, at + up * 3.1 + side * t], [0.085, 0.03], "iron", 6)
    n = 7
    for e, y in ((1, -1.32), (-1, -1.5)):                  # the crossed planks
        a, b = V(-2.0 * e, y, 0.75), V(2.0 * e, y, 5.75)
        for i in range(n):
            k.beam(a.lerp(b, i / n), a.lerp(b, (i + 1) / n), 0.85, 0.17, (0, -1, 0), "stripe_r" if i % 2 == 0 else "check_w", 0.0)
    k.lathe([(0.26, 0), (0.22, 0.12), (0, 0.16)], 10, "iron", M=Matrix.Translation((0, -1.58, 3.25)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    for x, y in ((-2.0, -1.4), (1.9, -1.5), (0.4, 1.6)):
        s.rock((1.6, 1.1, 0.3), (x, y, 0), "hay")


def mud(s):
    k = s.k
    k.loft([[V(p.x * 1.02, p.y * 1.3, p.z) for p in ring(22, r, z, 0.1, 3)] for r, z in ((2.35, 0.0), (2.1, 0.14), (1.7, 0.08))], "mudwet")
    for x, y, r in ((-0.6, 0.7, 0.6), (0.7, -0.9, 0.75), (0.5, 1.4, 0.35)):
        k.lathe([(r, 0.06), (r * 0.8, 0.12), (0, 0.13)], 12, "mudshine", at=(x, y, 0))
    for i in range(7):
        a = i * 0.9
        s.rock((0.5, 0.45, 0.25), (math.cos(a) * 2.2, math.sin(a) * 2.8, 0.02), "mudwet")


def corn(s):
    """The boost: a golden cob, floating in the game."""
    k = s.k
    k.lathe([(0.0, 0), (0.45, 0.15), (0.62, 0.8), (0.58, 1.7), (0.36, 2.4), (0, 2.75)], 12, "corn")
    for i in range(3):
        a = TAU * i / 3 + 0.4
        d, q = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        k.loft([[d * r0 + V(0, 0, z) + q * w * e + d * (0.12 * (1 - abs(e))) for e in (-1, -0.4, 0.4, 1)] + [d * (r0 - 0.08) + V(0, 0, z) + q * w * e for e in (1, -1)]
                for r0, z, w in ((0.15, -0.35, 0.16), (0.66, 0.3, 0.5), (0.9, 1.2, 0.42), (1.35, 1.95, 0.05))], "husk")
    k.tube([(0, 0, -0.9), (0.04, 0, -0.1)], [0.14, 0.2], "husk", 6)


def rail(s):
    """One 8-stud length of white track fence, along X; the next one shares its post."""
    k = s.k
    k.box((0.42, 0.42, 2.9), (-4.0, 0, 1.45), "whiterail", 0.06)
    k.lathe([(0.3, 0), (0.33, 0.12), (0, 0.34)], 8, "vane_red", at=(-4.0, 0, 2.88))
    for z in (1.15, 2.3):
        k.box((8.05, 0.2, 0.4), (0, -0.05, z), "whiterail", 0.05)


def coop(s):
    """The rooster's house, with a ramp and a trophy shelf. Door at the front."""
    k = s.k
    for x in (-3, 3):
        for y in (-2.1, 2.1):
            k.box((0.5, 0.5, 2.2), (x, y, 1.1), "oak_v", 0.06)
    k.box((7.2, 5.4, 0.4), (0, 0, 2.2), "deck", 0.08)
    k.prism([(-3.2, 2.3), (3.2, 2.3), (3.2, 6.0), (0, 8.6), (-3.2, 6.0)], -2.3, 2.3, "coop", axis="Y", bevel=0.05)
    for e in (-1, 1):
        k.beam((e * 3.95, 0, 5.3), (e * -0.1, 0, 8.95), 6.0, 0.32, (e * 0.75, 0, 0.66), "shingle_teal", 0.06)
        k.box((0.3, 0.3, 3.7), (e * 3.1, -2.36, 4.1), "trim_cream", 0.04)
    k.tube([(0, -3.05, 8.95), (0, 3.05, 8.95)], 0.24, "timber", 8)
    k.prism([(-1.0, 2.4), (1.0, 2.4), (1.0, 4.6), (0.6, 5.2), (-0.6, 5.2), (-1.0, 4.6)], -2.42, -2.3, "dark", axis="Y")
    for x in (-1.15, 1.15):
        k.box((0.26, 0.3, 2.5), (x, -2.42, 3.6), "trim_cream", 0.04)
    k.box((2.6, 0.3, 0.28), (0, -2.42, 5.3), "trim_cream", 0.04)
    k.lathe([(0.5, 0), (0.5, 0.12), (0.36, 0.12), (0.36, 0)], 14, "goldtrim", M=Matrix.Translation((0, -2.35, 6.8)) @ Matrix.Rotation(math.pi / 2, 4, "X"), closed=True)
    k.beam((0, -2.5, 2.3), (0, -6.0, 0.1), 1.9, 0.24, (0, -0.5, 0.85), "oak", 0.05)
    for i in range(5):
        t = (i + 0.7) / 5.4
        k.box((1.9, 0.2, 0.16), (0, -2.5 - 3.5 * t, 2.5 - 2.2 * t), "timber", 0.03)
    k.box((2.4, 1.3, 1.3), (4.6, 0.4, 2.6), "coop", 0.06)
    k.beam((3.4, 0.4, 3.75), (6.0, 0.4, 3.2), 1.7, 0.2, (0.2, 0, 1), "shingle_teal", 0.04)
    k.box((0.3, 0.3, 2.0), (5.5, 0.4, 1.0), "oak_v", 0.05)
    for x, y in ((-2.0, -3.4), (2.2, -3.2), (4.2, -1.6)):
        s.rock((1.5, 1.2, 0.35), (x, y, 0), "hay")


MODELS = {
    "Train_ArchSpeed": arch_speed, "Train_Bale": bale,
    "Train_Coop": coop, "Train_Corn": corn, "Train_Hurdle": hurdle, "Train_Mud": mud,
    "Train_Rail": rail,
}


def build_model(_pack, name):
    """Like world1_packs.build_model, but the corn keeps its stalk."""
    fns = P.ZONES["Training"]
    site = P.Site(700 + list(fns).index(name[3:]) * 7)
    fns[name[3:]](site)
    weight = {"W1_Train_Corn": 1.5, "W1_Train_Hurdle": 1.2, "W1_Train_ArchSpeed": 0.8}.get(name, 1.0)
    parts = {n: kit.to_object(n) for n, kit in site.kits.items()}
    lo = min(v.co.z for o in parts.values() for v in o.data.vertices) if name == "W1_Train_Corn" else 0.0
    for part, o in parts.items():
        for v in o.data.vertices:
            v.co.z = max(v.co.z, lo)
        o.data.transform(Matrix.Translation((0, 0, -lo)))
        o.name = o.data.name = "%s__%s" % (name, part)
    return parts, weight


P.ZONES["Training"] = WP.PROPS["Training"] = MODELS
WP.build_model = build_model


def place(name, at, yaw=0.0, scale=1.0):
    for o in [o for o in bpy.data.objects if o.name.startswith(name + "__") and "_src" in o.keys()]:
        c = bpy.data.objects.new(o.name + "_c", o.data)
        bpy.context.scene.collection.objects.link(c)
        c.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4)


def preview():
    T.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(WP.OUT, "W1Pack_Training.glb"))
    src = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in src:
        o["_src"] = 1
        # Back to each model standing on its own origin (the row spaces them along X).
        o.hide_render = True
    groups = {}
    for o in src:
        groups.setdefault(o.name.split("__")[0], []).append(o)
    for os_ in groups.values():
        for o in os_:
            m = o.matrix_world.copy()
            m.translation.x = 0
            o.data.transform(m)
            o.matrix_world = Matrix.Identity(4)
    SA.setup_preview_scene((1500, 800), 12 if WP.DRAFT else 24)
    out = "/tmp/w1draft" if WP.DRAFT else SA.PREV
    t = "W1_Train_"
    # Lineup
    place(t + "Hurdle", (-22, -13, 0)); place(t + "Bale", (-14, -13, 0)); place(t + "Mud", (-6, -13, 0)); place(t + "Corn", (1, -13, 0.6)); place(t + "Rail", (9, -13, 0)); place(t + "Coop", (21, -13, 0), 0.3)
    SA.render(os.path.join(out, "training_props.png"), (0, -62, 24), (0, -5, 1.5), 40)
    def clear():
        for o in list(bpy.context.scene.objects):
            if o.name.split(".")[0].endswith("_c"):
                bpy.data.objects.remove(o)

    # What the runner sees: the camera of client/Training/RaceGame, 15 studs back and 9.5 up
    clear()
    for lane, y, name in ((-1, 14, "Bale"), (0, 14, "Hurdle"), (1, 14, "Bale"), (-1, 46, "Hurdle"), (0, 46, "Hurdle"), (1, 46, "Hurdle"), (-1, 78, "Mud"), (0, 78, "Bale"), (1, 78, "Bale")):
        place(t + name, (lane * 5, y, 0))
    for y in range(-12, 110, 8):
        for x in (-9.5, 9.5):
            place(t + "Rail", (x, y, 0), math.pi / 2)
    SA.render(os.path.join(out, "training_race_view.png"), (0, -15, 9.5), (0, 16, 1.5), 12.3)    # 76 degrees, as in the race
    clear()
    place(t + "ArchSpeed", (0, 4, 0))
    SA.render(os.path.join(out, "training_arches.png"), (-1, -46, 12), (-1, 4, 7.5), 38)


def main():
    if "--only-preview" not in sys.argv:
        WP.build_pack("Training")
        WP.check("Training")
    if "--no-preview" not in sys.argv:
        preview()


if __name__ == "__main__":
    main()
