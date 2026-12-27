#!/usr/bin/env python3
"""Player (R15) level-up animation clips.

Uses the rig, helpers and preview renderer of chase_r15.py (read the notes at
the top of that file to edit a clip) and writes src/shared/Clips/LevelUp.luau.
Shared.Chase.ClipBuilder turns every file in src/shared/Clips into standard
KeyframeSequences, editable in Studio's Animation Editor.

    python3 assets/animation/level_r15.py            # write LevelUp.luau
    python3 assets/animation/level_r15.py --preview  # also render contact sheets
    python3 assets/animation/level_r15.py --report   # per-key foot heights
"""

import os
import sys

import chase_r15 as rig
from chase_r15 import (ANKLE_H, EASE_ACCEL, EASE_LINEAR, EASE_SETTLE, EASE_SMOOTH,
                       Clip, K, P, add, floor_fix, full, ik_leg, mirror, stand, wide)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "LevelUp.luau")


def crouch(**kw):
    p = P(**kw)
    p["LeftUpperLeg"] = full((64, 0, -10))
    p["RightUpperLeg"] = full((64, 0, 10))
    return ik_leg(ik_leg(p, "L", -0.2, ANKLE_H, 0), "R", 0.05, ANKLE_H, 0)


def clip_strength():
    rest = stand()
    # Winds up low with both fists drawn in, then stamps wide into a flex.
    wind = crouch(lt=(-18, 0, 0, 0, -0.75, 0), ut=(-18, 0, 0), hd=(-6, 0, 0),
                  lua=(20, 0, -8), lla=(120, 0, 0), rua=(20, 0, 8), rla=(120, 0, 0))
    flex = wide(knee=34, lt=(4, 0, 0), ut=(10, 0, 0), hd=(6, 0, 0),
                lua=(90, 0, -98), lla=(100, 0, 0), rua=(90, 0, 98), rla=(100, 0, 0))
    squeeze = wide(knee=44, lt=(2, 0, 0), ut=(4, 0, 0), hd=(-6, 0, 0),
                   lua=(90, 0, -84), lla=(128, 0, 0), rua=(90, 0, 84), rla=(128, 0, 0))
    # Turns to show off one arm, chin up at it.
    show = wide(knee=30, lt=(2, 14, 0), ut=(6, 22, 4), hd=(12, -46, 0),
                lua=(-10, 0, -40), lla=(96, 0, 0), lh=(0, 0, 30),
                rua=(90, 0, 104), rla=(112, 0, 0))
    show_b = add(show, rla=(16, 0, 0), ut=(2, 0, 0))
    keys = [
        K(0.00, rest, EASE_SMOOTH),
        K(0.28, wind, EASE_ACCEL),
        K(0.46, flex, EASE_SETTLE, markers=["Burst"]),
        K(0.70, squeeze, EASE_SMOOTH),
        K(0.88, flex, EASE_SMOOTH),
        K(1.16, show, EASE_SMOOTH),
        K(1.36, show_b, EASE_SMOOTH),
        K(1.56, show, EASE_SMOOTH),
        K(1.95, rest, EASE_SMOOTH),
    ]
    return Clip("LevelUp_Strength", keys, priority="Action3",
                note="Winds up, stamps into a double biceps flex, then shows off one arm.")


def clip_speed():
    rest = stand()
    ready = crouch(lt=(-22, 0, 0, 0, -0.7, 0), ut=(-16, 0, 0), hd=(22, 0, 0),
                   lua=(-50, 0, -8), lla=(70, 0, 0), rua=(60, 0, 8), rla=(90, 0, 0))
    # High knees on the spot, faster than the eye likes.
    step = P(lt=(-8, 6, 0, 0, 0.02, 0), ut=(-6, -12, 0), hd=(8, 6, 0),
             lua=(-58, 0, -6), lla=(80, 0, 0), rua=(72, 0, 6), rla=(96, 0, 0),
             lul=(96, 0, -4), lll=(-104, 0, 0), lf=(-14, 0, 0),
             rul=(4, 0, 3), rll=(-6, 0, 0), rf=(2, 0, -3))
    step = rig.ground(step, "R", 0.03)
    dip = crouch(lt=(-16, 0, 0, 0, -0.6, 0), ut=(-12, 0, 0), hd=(-4, 0, 0),
                 lua=(-60, 0, -20), lla=(20, 0, 0), rua=(-60, 0, 20), rla=(20, 0, 0))
    # A split leap with one fist up.
    leap = P(lt=(-4, 0, 0, 0, 1.5, 0), ut=(8, -10, 0), hd=(18, 6, 0),
             lua=(-46, 0, -30), lla=(60, 0, 0), rua=(172, 0, 6), rla=(6, 0, 0),
             lul=(84, 0, -6), lll=(-70, 0, 0), lf=(-20, 0, 0),
             rul=(-34, 0, 6), rll=(-50, 0, 0), rf=(-36, 0, 0))
    land = wide(knee=70, lt=(-14, 0, 0), ut=(-10, 0, 0), hd=(6, 0, 0),
                lua=(24, 0, -50), lla=(60, 0, 0), rua=(24, 0, 50), rla=(60, 0, 0))
    keys = [K(0.00, rest, EASE_SMOOTH), K(0.20, ready, EASE_ACCEL)]
    for i in range(6):
        keys.append(K(round(0.32 + i * 0.09, 3), step if i % 2 == 0 else mirror(step), EASE_LINEAR))
    keys += [
        K(0.92, dip, EASE_ACCEL),
        K(1.08, add(leap, lt=(0, 0, 0, 0, -0.7, 0)), EASE_SETTLE, markers=["Burst"]),
        K(1.28, leap, EASE_ACCEL),
        K(1.50, land, EASE_SMOOTH),
        K(1.95, rest, EASE_SMOOTH),
    ]
    return Clip("LevelUp_Speed", keys, priority="Action3",
                note="High knees on the spot, then a split leap with a fist in the air.")


def clip_run():
    # For a level earned in the middle of a race or a ride. Only the arms and the head, so the
    # legs, the lean and the seat stay with the clip under it: both fists punch the air three times.
    def arms(lift, elbow, open_, head):
        return P(hd=(head, 0, 0), lua=(lift, 0, -open_), lla=(elbow, 0, 0), lh=(0, 0, 0),
                 rua=(lift, 0, open_), rla=(elbow, 0, 0), rh=(0, 0, 0))
    chest = arms(50, 110, 14, 6)
    up = arms(176, 6, 26, 24)
    dip = arms(140, 74, 34, 14)
    keys = [K(0.00, chest, EASE_ACCEL), K(0.16, up, EASE_SETTLE, markers=["Burst"])]
    for i in range(2):
        keys += [K(round(0.42 + i * 0.32, 3), dip, EASE_ACCEL), K(round(0.56 + i * 0.32, 3), up, EASE_SETTLE)]
    keys += [K(1.16, up, EASE_SMOOTH), K(1.40, chest, EASE_SMOOTH)]
    return Clip("LevelUp_Run", keys, priority="Action3", floor=False,
                joints=["Head", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm", "RightHand"],
                note="Arms and head only: both fists punch the air, over whatever the legs are doing.")


def main(argv):
    clips = [floor_fix(clip_strength()), floor_fix(clip_speed()), clip_run()]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(clips).replace("chase_r15.py", "level_r15.py")
                 .replace("The player chase clips", "The level-up clips")
                 .replace("docs/CHASE.md, Animations", "docs/LEVELS.md"))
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
        for c in clips:
            path = os.path.join(rig.PREVIEW_DIR, c.name.lower() + ".png")
            rig.render_sheet(c, path, font=font)
            print("preview", os.path.relpath(path, rig.ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
