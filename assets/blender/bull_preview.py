"""Pictures of the mechanical bull and a stand-in rider playing the clips of assets/animation/bull_rig.py.

    python assets/blender/bull_preview.py OUT.png LOOK "BullClip@t RiderClip@t" ... [--cam front|side|back|game] [--size 640x520] [--samples 8]

One picture per pose, side by side. LOOK is the tier, 1 to 36. The rider is plain R15 blocks with the real hat. --draft uses the
draft pack in /tmp/w1draft.
"""
import math
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "animation")]
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
import bull as BL  # noqa: E402
import bull_w2 as W2  # noqa: E402
import bull_w2.build as W2B  # noqa: E402
import bull_rig as BR  # noqa: E402
import chase_r15 as rig  # noqa: E402
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402

GAME = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # game (x, y, z) to Blender (-x, z, y); its own inverse
SKIN, SHIRT, JEANS, BOOT = (0.86, 0.6, 0.42, 1), (0.16, 0.38, 0.62, 1), (0.12, 0.17, 0.3, 1), (0.3, 0.16, 0.09, 1)
CAMS = {"front": ((-7.5, -11.5, 6.6), (0, -0.6, 4.6), 40), "side": ((-15, -1, 6), (0, -0.4, 4.6), 40), "back": ((-8, 11, 8), (0, 0, 4.4), 38),
        "game": ((-6.0, -13.5, 7.4), (0, -0.3, 4.7), 32), "head": ((-3.6, -10.5, 5.6), (0, -3.6, 4.5), 50), "wide": ((-13, -20, 11), (0, 0, 3.2), 36)}


def mat(cf):
    R, p = cf
    return Matrix([[*R[0], p[0]], [*R[1], p[1]], [*R[2], p[2]], [0, 0, 0, 1]])


def joint_matrix(v):
    if v[0] == "M":
        return mat((v[1], v[2]))
    v = rig.full(v)
    return mat((rig.angles(*v[:3]), v[3:]))


def bull_world(pose):
    """Where each part has moved to, as game-space matrices."""
    out = {"HumanoidRootPart": Matrix.Identity(4)}
    for j, (parent, at) in BR.BULL.items():
        J = Matrix.Translation(at)
        out[j] = out[parent] @ J @ (joint_matrix(pose[j]) if j in pose else Matrix.Identity(4)) @ J.inverted()
    return out


def colour(name, c):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c
    return m


def rider_blocks(world, base):
    out = []
    for part, (_, _, _, size) in rig.RIG.items():
        if part.startswith("Bull"):
            continue
        s = list(size)
        if "Arm" in part or "Hand" in part or "Leg" in part:
            s = [s[0] * 0.92, s[1], s[2] * 0.92]
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.data.transform(Matrix.Diagonal((s[0], s[1], s[2], 1)))
        o.data.materials.append(colour("r_" + part, SKIN if part in ("Head", "LeftHand", "RightHand") else BOOT if "Foot" in part else JEANS if "Leg" in part or part == "LowerTorso" else SHIRT))
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = 0.12, 2
        o.matrix_world = GAME @ base @ mat(world[part])
        out.append(o)
    for x in (-0.24, 0.24):                                            # eyes, to see which way the face points
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09)
        o = bpy.context.object
        o.data.materials.append(colour("r_eye", (0.02, 0.02, 0.02, 1)))
        o.matrix_world = GAME @ base @ mat(world["Head"]) @ Matrix.Translation((x, 0.1, -0.6))
        out.append(o)
    return out


def arg(flag, default):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def saved_clips():
    """Working out the arms and legs takes a while, so keep the answer until the clips change."""
    stamp = os.path.getmtime(BR.__file__)
    path = "/tmp/bull_clips_%d.pickle" % stamp
    if os.path.exists(path):
        with open(path, "rb") as fh:
            return pickle.load(fh)
    clips = BR.build()
    with open(path, "wb") as fh:
        pickle.dump(clips, fh)
    return clips


def main():
    from PIL import Image
    a = sys.argv[1:]
    tier = int(a[1])
    out, look = a[0], "W1_Bull_" + (BL.ORDER + W2.ORDER)[tier - 1]
    shots = [x for x in a[2:] if "@" in x]
    riders, bulls = saved_clips()
    clips = {c.name: c for c in riders + bulls}
    for c in riders:
        c.joints = BR.PLAYER_JOINTS
    T.clear_scene()
    w, h = map(int, arg("--size", "640x520").split("x"))
    SA.setup_preview_scene((w, h), int(arg("--samples", "8")))
    bpy.context.scene.render.threads = 4
    if tier > len(BL.ORDER):                                           # just the pack it is in, and the hat
        W2.load()
        name = W2.ORDER[tier - len(BL.ORDER) - 1]
        models = {"W1_Bull_" + n: parts for n, parts in W2B.load_packs([p for p, names in W2.PACKS.items() if name in names]).items()}
        old = {p: fns for p, fns in BL.PACKS.items() if p not in W2.PACKS}
        BL.PACKS.clear()
        BL.PACKS.update({p: fns for p, fns in old.items() if "Bull_Hat" in fns})
        models["W1_Bull_Hat"] = BL.load()["W1_Bull_Hat"]
    else:
        models = BL.load()
    for name, parts in models.items():
        for o in parts.values():
            o.hide_render = not (name == look or name == "W1_Bull_Hat")
    cam = CAMS[arg("--cam", "front")]
    files = []
    for n, shot in enumerate(shots):
        pose, ride, others = {}, None, []
        for item in shot.split():
            name, t = item.split("@")
            sampled = clips[name].sample(float(t))
            if name.startswith("Bull"):
                pose.update(sampled)
            else:
                ride = sampled
        W = bull_world(pose)
        for part, o in models[look].items():
            o.matrix_world = GAME @ W.get("Bull" + re.sub("^Glow2?", "", part), Matrix.Identity(4)) @ GAME
        hat = models["W1_Bull_Hat"]["Body"]
        hat.hide_render = ride is None
        if ride:
            world = rig.fk_sample(ride)
            base = W["BullBody"] @ Matrix.Translation(BR.RIDER)
            others = rider_blocks(world, base)
            hat.matrix_world = GAME @ base @ mat(world["Head"]) @ Matrix.Translation((0, 0.3, 0)) @ GAME
        f = "/tmp/bull_shot_%d_%d.png" % (os.getpid(), n)
        SA.render(f, *cam)
        files.append(f)
        for o in others:
            bpy.data.objects.remove(o)
    cols = min(len(files), int(arg("--cols", "4")))
    rows = -(-len(files) // cols)
    sheet = Image.new("RGB", (w * cols, h * rows))
    for i, f in enumerate(files):
        sheet.paste(Image.open(f).convert("RGB"), ((i % cols) * w, (i // cols) * h))
        os.remove(f)
    sheet.save(out)


if __name__ == "__main__":
    main()
