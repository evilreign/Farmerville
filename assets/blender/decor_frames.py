"""Pictures of a decoration at chosen seconds of its clip, to look at the movement without Studio.

    python assets/blender/decor_frames.py garden deco_spirit_tree Garden_Spirit_Idle 4 10.2 13 16 20.4

The crate's model script, the item, the clip (assets/animation/decor_*.py), then the seconds. It reads the exported pack, so
bake that first, and writes /tmp/decor_frames/<item>.png with the frames side by side, the earliest on the left. The eases are
only roughly Roblox's. Parts in the rig's hides are left where they are.
"""
import importlib
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "assets", "animation"), os.path.join(ROOT, "assets", "blender")]

import bpy  # noqa: F401, brings mathutils
from mathutils import Matrix

import decor_pack as D
import decor_rig as RIG

# from the game's axes (x right, y up, front at -z) to Blender's
AXES = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def matrix(pose):
    rx, ry, rz, x, y, z = RIG.full(pose)
    R = lambda d, axis: Matrix.Rotation(math.radians(d), 4, axis)
    return Matrix.Translation((x, y, z)) @ R(rx, "X") @ R(ry, "Y") @ R(rz, "Z")


def at(keys, t):
    for (t0, a, ease), (t1, b, _) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            f = (t - t0) / max(t1 - t0, 1e-6)
            f = f if ease == RIG.LINEAR else 0 if ease == RIG.HOLD else f ** 3 if ease == RIG.SPEED_UP else 1 - (1 - f) ** 3 if ease == RIG.SLOW_DOWN else f * f * (3 - 2 * f)
            return AXES @ matrix(a).lerp(matrix(b), f) @ AXES.inverted()
    return AXES @ matrix(keys[-1][1]) @ AXES.inverted()


def main():
    script, item, name = sys.argv[1:4]
    times = [float(a) for a in sys.argv[4:]]
    crate = [importlib.import_module(f[:-3]) for f in sorted(os.listdir(os.path.join(ROOT, "assets", "animation"))) if f.startswith("decor_") and f != "decor_rig.py"]
    RIG.crate_clips()
    for c in crate:
        c.clips()
    joints = RIG.CLIPS[name]["joints"]
    pack = importlib.import_module(script).PACK
    # what hangs from what, as the game will have it
    rig = next(c.RIGS[item] for c in crate if item in c.RIGS)
    for part, up in {**rig["joints"], **rig.get("welds", {})}.items():
        pack.hang[part] = up if up != RIG.TOP else None
    w, d, h = pack.sizes[item]
    r = max(w, d, h * 0.9)
    D.PREV = "/tmp/decor_frames"
    os.makedirs(D.PREV, exist_ok=True)
    D.DRAFT = True
    n = len(times)
    D.scene((min(380 * n, 1900), 480))
    for i, t in enumerate(times):
        pack.load({item: ((i - (n - 1) / 2) * r * 1.35, 0, math.radians(-14))}, {j: at(keys, t) for j, keys in joints.items()})
    D.shot(item, (0, -r * 1.35 * n * 1.5, r * 0.4 * n * 0.5 + h * 0.6), (0, 0, h * 0.45), 50)
    print("wrote /tmp/decor_frames/%s.png" % item)


if __name__ == "__main__":
    main()
