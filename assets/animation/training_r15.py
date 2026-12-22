#!/usr/bin/env python3
"""Player (R15) clips for the training minigames (docs/TRAINING.md).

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
from chase_r15 import (ANKLE_H, EASE_ACCEL, EASE_LINEAR, EASE_SETTLE, EASE_SMOOTH,
                       Clip, K, P, add, arm_ik, floor_fix, full, ground_on, hand_to_ground, ik_leg, merge, sole, stand)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Training.luau")


# --------------------------------------------------------------------------
# Stump pull. The rope runs forward (-z) from both fists.
# --------------------------------------------------------------------------
def tug(lean, sink, hands, elbow, back=0.0, head=0.0, twist=0.0):
    """Tug-of-war stance: feet dug in ahead, `lean` degrees back, both fists on
    the rope. hands / elbow = (y, z) from the middle of the chest."""
    p = P(lt=(lean * 0.6, 0, 0, 0, -sink, back), ut=(lean * 0.4, twist, 0), hd=(head - lean * 0.5, -twist * 0.6, 0),
          lul=(40, 0, -9), rul=(40, 0, 9))
    p = ik_leg(p, "L", -0.9, sole(14), 14)
    p = ik_leg(p, "R", -0.35, ANKLE_H, 0)
    p = arm_ik(p, "L", (-1.2, elbow[0], elbow[1]), (-0.35, hands[0], hands[1] - 0.35))
    p = arm_ik(p, "R", (1.2, elbow[0], elbow[1]), (0.35, hands[0], hands[1]))
    return p


def brace_pose():
    return tug(10, 0.4, (0.1, -1.45), (-0.05, -0.65), back=0.15, head=2)


def haul_pose(k=0.0):
    return tug(27 + 5 * k, 0.72 + 0.08 * k, (0.0, -1.2 + 0.2 * k), (-0.15, -0.4 + 0.2 * k), back=0.55 + 0.1 * k, head=-6, twist=6 * k)


def clip_brace():
    a = brace_pose()
    b = tug(12, 0.45, (0.08, -1.42), (-0.08, -0.62), back=0.18, head=4)
    return Clip("Train_Brace", [K(0, a), K(0.8, b), K(1.6, a)], loop=True, priority="Action",
                note="Holding the rope, dug in, breathing. Between pulls.")


def clip_haul():
    a, b = haul_pose(0), haul_pose(1)
    c = tug(29, 0.75, (0.05, -1.1), (-0.12, -0.32), back=0.58, head=-2, twist=-6)
    return Clip("Train_Haul", [K(0, a), K(0.22, b), K(0.45, c), K(0.7, a)], loop=True, priority="Action",
                note="Leaning back with all your weight on the rope, straining.")


def clip_heave():
    start = haul_pose(0)
    wind = tug(-4, 0.6, (0.1, -1.5), (0.0, -0.75), back=0.05, head=8)
    snap = tug(42, 0.95, (0.15, -0.75), (-0.1, 0.25), back=0.72, head=-18)
    hold = tug(38, 0.9, (0.1, -0.85), (-0.12, 0.1), back=0.7, head=-12)
    return Clip("Train_Heave", [
        K(0, start, EASE_SMOOTH), K(0.09, wind, EASE_ACCEL), K(0.22, snap, EASE_SETTLE, markers=["Heave"]),
        K(0.42, hold, EASE_SMOOTH), K(0.62, haul_pose(0), EASE_SMOOTH),
    ], priority="Action2", note="One big heave: rocks forward, then throws everything backwards.")


def clip_topple():
    start = haul_pose(1)
    # Nothing holds you up any more: arms fly up, feet leave the ground.
    fly = P(lt=(48, 0, 0, 0, -0.95, 1.1), ut=(8, 0, 0), hd=(-20, 0, 0),
            lua=(120, 0, -40), lla=(24, 0, 0), rua=(130, 0, 40), rla=(20, 0, 0),
            lul=(52, 0, -10), lll=(-24, 0, 0), lf=(10, 0, 0), rul=(74, 0, 10), rll=(-40, 0, 0), rf=(10, 0, 0))
    # Sitting, hands propped behind.
    seat = P(lt=(18, 0, 0, 0, -2.0, 1.5), ut=(4, 0, 0), hd=(-14, 0, 0),
             lua=(-52, 0, -20), lla=(10, 0, 0), lh=(40, 0, 0), rua=(-52, 0, 20), rla=(10, 0, 0), rh=(40, 0, 0),
             lul=(84, 0, -12), lll=(-44, 0, 0), lf=(-6, 0, 0), rul=(70, 0, 12), rll=(-14, 0, 0), rf=(0, 0, 0))
    seat = ground_on(seat, ["lt"], 0.05)
    seat = ik_leg(seat, "L", 0.05, sole(20), 20)
    seat = ik_leg(seat, "R", -0.25, sole(24), 24)
    # Settle onto the thighs, then put the hands on the ground.
    seat = ground_on(seat, ["lul", "rul"], 0.02)
    seat = ik_leg(ik_leg(seat, "L", 0.05, sole(20), 20), "R", -0.25, sole(24), 24)
    seat = hand_to_ground(hand_to_ground(seat, "L", lo=-100, hi=-20), "R", lo=-100, hi=-20)
    look = add(seat, hd=(16, 0, 0))
    return Clip("Train_Topple", [
        K(0, start, EASE_ACCEL), K(0.20, fly, EASE_ACCEL), K(0.42, seat, EASE_SETTLE, markers=["Thud"]),
        K(0.62, add(seat, hd=(-8, 0, 0)), EASE_SMOOTH), K(1.0, look, EASE_SMOOTH), K(2.4, look, EASE_SMOOTH),
    ], priority="Action2", note="The rope lets go (the stump is out, or it snapped): lands sitting down and looks up.")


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


def main(argv):
    clips = [c() for c in (clip_brace, clip_haul, clip_heave, clip_topple, clip_tired, clip_set, clip_hurdle)]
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
