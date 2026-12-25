"""Diana's Water Feature Crate: ponds, wells, fountains and falls, as two packs to import.

    python assets/blender/water_crate.py                        # bake, export, check, previews
    python assets/blender/water_crate.py --draft [--only a,b]   # small quick bakes into /tmp/decor_draft
    ... --draft --only a --frames 0,1.5,3                       # item a at those seconds of its idle clip, in one picture
    ... --rare                                                  # the rainbow koi pond (the 1% find), which has a pack of its own
Options: --no-export (only the previews, from the last export)  --no-preview  --eye x,y,z  --target x,y,z  --lens mm (for --frames)

Writes assets/Decor/FarmPack_WaterCrate.glb (with --rare: FarmPack_WaterRare.glb) and a texture for each of the files the models are in (assets/textures/water_crate_*.png):
    water_ponds.py   the ponds; its RARE is what --rare builds
    water_small.py   bird bath, hand pump, wishing well, rain chain and the crate itself
    water_grand.py   tiered fountain, waterfall, moonlit spring and mill wheel
Each has MODELS, SIZES, JOINTS, PLAIN, WEIGHT, LOOSE and HANG as decor_pack.Pack wants them. How packs work is in decor_pack.py.
Clips: assets/animation/decor_water*.py. Particles and lights: src/shared/Models/DecorFx/Water*.luau.
"""
import importlib
import math
import os
import sys

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Euler, Matrix, Vector

import decor_pack as D

FILES = {"water_ponds": "decor_water", "water_small": "decor_water_small", "water_grand": "decor_water_grand"}   # models: clips


def option(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def make_pack(rare=False):
    """The crate's pack, or the one with the 1% find alone."""
    sheets, merged = {}, {k: {} for k in ("SIZES", "JOINTS", "PLAIN", "WEIGHT", "HANG")}
    loose = []
    for name in FILES:
        m = importlib.import_module(name)
        models = getattr(m, "RARE", {}) if rare else m.MODELS
        if not models or D.ONLY and not set(models) & set(D.ONLY):
            continue
        sheets["water_crate_rare" if rare else name.replace("water_", "water_crate_")] = models
        for k, all_ in merged.items():
            more = getattr(m, k)
            if k == "SIZES":
                more = {n: v for n, v in more.items() if n in models}
            assert all(all_.get(q, v) == v for q, v in more.items()), (name, k)
            all_.update(more)
        loose += m.LOOSE
    return D.Pack("WaterRare" if rare else "WaterCrate", sheets, merged["SIZES"], merged["JOINTS"], merged["PLAIN"], merged["WEIGHT"], loose, merged["HANG"])


# ---------------------------------------------------------------------------
# Clips, seen in Blender: what the game's Animator would show
# ---------------------------------------------------------------------------

def load_clips():
    sys.path.insert(0, os.path.join(os.path.dirname(D.HERE), "animation"))
    import decor_rig as rig
    rig.crate_clips()
    for name in FILES.values():
        if os.path.exists(os.path.join(rig.HERE, name + ".py")):
            m = importlib.import_module(name)
            m.clips()
            rig.RIGS.update(m.RIGS)
    return rig


def ease(u, how):
    style, way = how
    if style == 1:
        return 0.0
    if style == 0:
        return u
    return u ** 3 if way == 0 else 1 - (1 - u) ** 3 if way == 1 else 4 * u ** 3 if u < 0.5 else 1 - (2 - 2 * u) ** 3 / 2


G2B = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # the game's axes to Blender's


def pose_at(clip, t):
    """{joint: Matrix in Blender's axes} at second t."""
    out = {}
    def m(p):
        p = tuple(p) + (0,) * (6 - len(p))
        rx, ry, rz = (math.radians(a) for a in p[:3])
        return Matrix.Translation(p[3:]) @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rz, 4, "Z")
    for j, keys in clip["joints"].items():
        i = max(q for q, k in enumerate(keys) if k[0] <= t + 1e-9)
        a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
        u = ease((t - a[0]) / (b[0] - a[0]), a[2]) if b[0] > a[0] else 0.0
        A, B = m(a[1]), m(b[1])
        M = A.to_quaternion().slerp(B.to_quaternion(), u).to_matrix().to_4x4()
        M.translation = A.translation.lerp(B.translation, u)
        out[j] = G2B @ M @ G2B.inverted()
    return out


def hidden_at(clip, hides, t):
    gone = set(hides)
    for at, name in sorted(clip["markers"]):
        what, whom = name.split(" ", 1)
        if at <= t:
            if what in ("Show", "Hide"):
                (gone.discard if what == "Show" else gone.add)(whom)
            elif what in ("Glow", "Shine"):
                (gone.discard if t - at < (1.2 if what == "Glow" else 3.4) else gone.add)(whom)
    return gone


def frames(pack, item, times, clip=None):
    """The item at several seconds of its clip, side by side, in /tmp/decor_draft/frames_<item>.png."""
    from PIL import Image
    rig = load_clips()
    r = rig.RIGS[item]
    c = rig.CLIPS[clip or r["idle"]]
    w, d, h = pack.sizes[item]
    far = max(w, d, h)
    vec = lambda s: tuple(float(v) for v in s.split(","))
    eye, target = vec(option("--eye", "%f,%f,%f" % (far * 0.5, -far * 1.7, far * 0.75))), vec(option("--target", "0,0,%f" % (h * 0.45)))
    shots = []
    for i, t in enumerate(times):
        D.scene((760, 620))
        pack.load({item: (0, 0, 0)}, pose_at(c, t))
        gone = hidden_at(c, r.get("hides", ()), t)
        for o in bpy.data.objects:
            if "__" in o.name and o.name.split("__")[1].split(".")[0] in gone:
                o.hide_render = True
        D.shot("frames_%s_%d" % (item, i), eye, target, float(option("--lens", "42")))
        shots.append(Image.open(os.path.join(D.PREV, "frames_%s_%d.png" % (item, i))).convert("RGB"))
    cols = min(3, len(shots))
    a, b = shots[0].size
    sheet = Image.new("RGB", (a * cols, b * math.ceil(len(shots) / cols)))
    for i, im in enumerate(shots):
        sheet.paste(im, (a * (i % cols), b * (i // cols)))
        os.remove(os.path.join(D.PREV, "frames_%s_%d.png" % (item, i)))
    sheet.save(os.path.join(D.PREV, "frames_%s.png" % item))


def previews(pack):
    if pack.name == "WaterRare":
        return importlib.import_module("water_ponds").previews_rare(pack)
    for name in FILES:
        importlib.import_module(name).previews(pack)


if __name__ == "__main__":
    pack = make_pack("--rare" in sys.argv)
    if "--frames" in sys.argv:
        if "--no-export" not in sys.argv:
            pack.export()
        frames(pack, D.ONLY[0], [float(t) for t in option("--frames").split(",")], option("--clip"))
    else:
        pack.main(previews)
