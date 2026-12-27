#!/usr/bin/env python3
"""Player (R15) clips for the rooster race (docs/TRAINING.md).

Uses the rig, helpers and preview renderer of chase_r15.py (read the notes at
the top of that file to edit a clip) and writes src/shared/Clips/Training.luau.
Shared.Chase.ClipBuilder turns every file in src/shared/Clips into standard
KeyframeSequences, editable in Studio's Animation Editor.

    python3 assets/animation/training_r15.py            # write Training.luau
    python3 assets/animation/training_r15.py --preview  # also render contact sheets
    python3 assets/animation/training_r15.py --report   # per-key lowest parts
"""

import os
import sys

import chase_r15 as rig
from chase_r15 import (ANKLE_H, EASE_LINEAR, EASE_SETTLE, EASE_SMOOTH,
                       Clip, K, P, add, arm_ik, floor_fix, ik_leg, mirror, sole, stand)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Training.luau")


def clip_tired():
    # Bent over, hands on knees, puffing.
    def puff(k):
        p = P(lt=(-24 + 4 * k, 0, 0, 0, -0.55 + 0.06 * k, 0.45), ut=(-26 + 6 * k, 0, 0), hd=(6 + 10 * k, 0, 0),
              lul=(50, 0, -12), rul=(50, 0, 12))
        p = ik_leg(ik_leg(p, "L", -0.1, ANKLE_H, 0), "R", 0.1, ANKLE_H, 0)
        # Hands on the knees, elbows out.
        p = arm_ik(p, "L", (-1.6, -0.2, -0.2), (-0.8, -1.05, -0.75))
        p = arm_ik(p, "R", (1.6, -0.2, -0.2), (0.8, -1.05, -0.75))
        return p
    return Clip("Train_Tired", [
        K(0, stand(), EASE_SMOOTH), K(0.35, puff(0), EASE_SMOOTH), K(0.75, puff(1), EASE_SMOOTH),
        K(1.15, puff(0), EASE_SMOOTH), K(1.55, puff(1), EASE_SMOOTH), K(1.95, puff(0), EASE_SMOOTH), K(2.4, puff(0), EASE_SMOOTH),
    ], priority="Action2", note="Hands on knees, out of breath, after a round that didn't work out.")


# --------------------------------------------------------------------------
# Rooster race
# --------------------------------------------------------------------------
def clip_set():
    def pose(k):
        p = P(lt=(-24 - 3 * k, 0, 0, 0, -0.62 - 0.08 * k, -0.1), ut=(-14, 10, 0), hd=(26 + 2 * k, -6, 0),
              lua=(70, 0, 4), lla=(84, 0, 0), rua=(-52, 0, 4), rla=(62, 0, 0), lul=(20, 0, -4), rul=(70, 0, 4))
        p = ik_leg(p, "R", -0.65, ANKLE_H, 0)
        return ik_leg(p, "L", 0.95, sole(-38), -38)
    return Clip("Train_Set", [K(0, pose(0)), K(0.5, pose(1)), K(1.0, pose(0))], loop=True, priority="Action",
                note="On your marks: a standing start, rocking on the front foot.")


def clip_hurdle():
    # RoosterRace.JUMP_TICKS = 19 steps = 0.63 s. The minigame moves the body
    # up and down; the clip only shapes it.
    off = P(lt=(-14, 6, 0, 0, -0.1, 0), ut=(-10, -14, 0), hd=(14, 6, 0),
            lua=(80, 0, 4), lla=(80, 0, 0), rua=(-60, 0, 4), rla=(60, 0, 0),
            rul=(92, 0, 3), rll=(-96, 0, 0), rf=(6, 0, 0), lul=(-22, 0, -2), lll=(-12, 0, 0), lf=(-34, 0, 0))
    over = P(lt=(-26, 8, 0, 0, 0.1, 0), ut=(-20, -16, 0), hd=(34, 6, 0),
             lua=(104, 0, 10), lla=(16, 0, 0), rua=(-50, 0, 22), rla=(70, 0, 0),
             rul=(112, 0, 3), rll=(-18, 0, 0), rf=(10, 0, 0),
             lul=(20, 0, -66), lll=(-96, 0, 0), lf=(4, 0, 0))
    down = P(lt=(-14, -4, 0, 0, -0.05, 0), ut=(-10, 10, 0), hd=(16, -4, 0),
             lua=(-30, 0, -8), lla=(66, 0, 0), rua=(50, 0, 8), rla=(80, 0, 0),
             rul=(34, 0, 3), rll=(-34, 0, 0), rf=(0, 0, 0), lul=(84, 0, -8), lll=(-100, 0, 0), lf=(0, 0, 0))
    return Clip("Train_Hurdle", [
        K(0, off, EASE_SETTLE), K(0.26, over, EASE_SMOOTH), K(0.40, add(over, lul=(10, 0, 0)), EASE_SMOOTH), K(0.64, down, EASE_LINEAR),
    ], priority="Action2", floor=False, note="Hurdle clearance: lead leg straight, trail leg tucked out to the side. Same length as the jump.")


def clip_hurdle_r():
    # The same jump the other way round: the kick goes out to the right.
    left = clip_hurdle()
    return Clip("Train_Hurdle_R", [K(k.t, mirror(k.pose), k.ease) for k in left.keys], priority=left.priority, floor=False,
                note="Train_Hurdle mirrored: the trail leg goes out to the right.")


def main(argv):
    clips = [c() for c in (clip_tired, clip_set, clip_hurdle, clip_hurdle_r)]
    clips = [floor_fix(c) if c.floor else c for c in clips]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(clips).replace("chase_r15.py", "training_r15.py")
                 .replace("The player chase clips", "The training minigame clips")
                 .replace("docs/CHASE.md, Animations", "docs/TRAINING.md"))
    print("wrote", os.path.relpath(OUT, rig.ROOT))
    if "--report" in argv:
        for c in clips:
            print(c.name, c.length)
            for k in c.keys:
                w = rig.fk(k.pose)
                low = min((rig.lowest(w, p), p) for p in rig.JOINTS)
                print(f"  t={k.t:5.3f} lowest {low[0]:5.2f} {low[1]} {' '.join(k.markers)}")
    if "--preview" in argv:
        font = rig.load_font()
        out = next((a.split("=", 1)[1] for a in argv if a.startswith("--out=")), rig.PREVIEW_DIR)
        for c in clips:
            path = os.path.join(out, c.name.lower() + ".png")
            rig.render_sheet(c, path, font=font)
            print("preview", path)


if __name__ == "__main__":
    main(sys.argv[1:])
