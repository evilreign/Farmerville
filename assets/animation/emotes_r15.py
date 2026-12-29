#!/usr/bin/env python3
"""Player (R15) emotes: a wave and four simple dances (client Emotes.luau plays them).

Uses the rig and helpers of chase_r15.py (read the notes at the top of that
file to edit a clip) and writes src/shared/Clips/Emotes.luau.
Shared.Chase.ClipBuilder turns every file in src/shared/Clips into standard
KeyframeSequences, editable in Studio's Animation Editor.

    python3 assets/animation/emotes_r15.py            # write Emotes.luau
    python3 assets/animation/emotes_r15.py --preview  # also render contact sheets
    python3 assets/animation/emotes_r15.py --report   # lowest part and how far planted feet slide

The pictures of the emotes are made from the same clips: assets/blender/emotes.py.
The dances loop, so their last key is their first one again.
"""

import os
import sys

import chase_r15 as rig
from chase_r15 import (ANKLE_H, EASE_ACCEL, EASE_LINEAR, EASE_SETTLE, EASE_SMOOTH,
                       Clip, K, P, add, arm_ik, fk, floor_fix, full, hands_on_hips, ik_leg, merge, mirror, stand)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Emotes.luau")
FEET = 0.56  # how far each ankle is from the middle when standing


def plant(pose, side, x, z=0.0, y=ANKLE_H, pitch=0.0):
    """The ankle at x (right +), y (up) and z (forward -), with the sole level from side to side."""
    s = "Left" if side == "L" else "Right"
    ul, ft = s + "UpperLeg", s + "Foot"
    pose = dict(pose)
    pose.setdefault(ul, full((15, 0, 0)))
    for _ in range(14):
        pose = ik_leg(pose, side, z, y, pitch)
        ax = fk(pose)[ft][1][0]
        if abs(ax - x) < 0.002:
            break
        a = full(pose[ul])
        pose[ul] = (a[0], a[1], a[2] + max(-12.0, min(12.0, (x - ax) * 28))) + a[3:]
    a, roll = full(pose[ft]), 0
    for step in (10, 1):  # flat from side to side
        roll = min(range(roll - 6 * step, roll + 6 * step + 1, step),
                   key=lambda z: abs(rig.mat_vec(fk(merge(pose, {ft: (a[0], a[1], z)}))[ft][0], (1, 0, 0))[1]))
    return merge(pose, {ft: (a[0], a[1], roll)})


def feet(pose, left=-FEET, right=FEET, lz=0.0, rz=0.0):
    return plant(plant(pose, "L", left, lz), "R", right, rz)


def arms(pose, elbow, hand):
    """Both arms alike: right elbow and hand in the upper torso's space (arm_ik)."""
    flip = lambda p: (-p[0], p[1], p[2])
    seed = merge(P(lua=(40, 0, -30), lla=(80, 0, 0), rua=(40, 0, 30), rla=(80, 0, 0)), pose)
    return arm_ik(arm_ik(seed, "L", flip(elbow), flip(hand)), "R", elbow, hand)


def raised(pose, elbow, hand):
    """The right arm up, by elbow and hand; the elbow bends toward the head."""
    return arm_ik(merge(pose, P(rua=(0, 90, 0), rla=(60, 0, 0))) if "RightUpperArm" not in pose else pose, "R", elbow, hand)


def clip_wave():
    rest = stand()
    # The arm goes up beside the head; the forearm and hand do the waving.
    up = dict(lua=(-6, 0, -10), lla=(14, 0, 0))
    lean = P(lt=(0, 0, 3, -0.06, -0.04, 0), ut=(2, 4, 3), hd=(5, 0, -9), **up)
    lean = feet(add(raised(lean, (1.85, 1.0, -0.1), (2.4, 1.6, -0.2)), rh=(-10, 0, 0)))
    over = P(lt=(0, 0, 2, -0.05, -0.02, 0), ut=(2, 4, 1), hd=(5, 0, -6), **up)
    over = feet(add(raised(over, (1.82, 1.0, -0.1), (1.62, 1.8, -0.25)), rh=(14, 0, 0)))
    keys = [K(0.00, rest, EASE_SMOOTH), K(0.34, lean, EASE_SMOOTH)]
    for i in range(4):
        keys.append(K(round(0.55 + i * 0.42, 3), over, EASE_SMOOTH))
        if i < 3:
            keys.append(K(round(0.76 + i * 0.42, 3), lean, EASE_SMOOTH))
    keys.append(K(2.25, rest, EASE_SMOOTH))
    return Clip("Emote_Wave", keys, note="One arm up, four friendly waves.")


def clip_side_step():
    # A step to the side, the other foot closes with a clap; the same back again. Four beats of half a second.
    def body(x, y, ry, rz):
        return P(lt=(-2, ry, rz, x, y, 0), ut=(-2, ry, -rz * 1.6), hd=(4, -ry * 1.4, rz))
    middle = feet(arms(body(0.0, -0.24, 0, 0), (1.35, 0.0, 0.1), (1.35, -0.1, -0.75)), left=-1.0, right=1.0)
    clap = feet(arms(body(0.62, -0.05, -6, -3), (1.15, 0.05, -0.55), (0.2, 0.42, -1.2)), left=0.1, right=1.0)
    bounce = feet(arms(body(0.62, -0.2, -6, -4), (1.3, 0.0, -0.3), (0.75, 0.3, -1.05)), left=0.1, right=1.0)
    back, bounce_l, clap_l = mirror(middle), mirror(bounce), mirror(clap)
    keys = [
        K(0.00, middle, EASE_SMOOTH), K(0.25, clap, EASE_SMOOTH), K(0.50, bounce, EASE_SMOOTH), K(0.75, clap, EASE_SMOOTH),
        K(1.00, back, EASE_SMOOTH), K(1.25, clap_l, EASE_SMOOTH), K(1.50, bounce_l, EASE_SMOOTH), K(1.75, clap_l, EASE_SMOOTH),
        K(2.00, middle, EASE_SMOOTH),
    ]
    return Clip("Emote_SideStep", keys, loop=True, note="Side to side with claps.")


def clip_chicken():
    # The party dance: beaks, wings, tail feathers and claps, four of each.
    def low(y, ry=0.0, lean=-8):
        return P(lt=(lean, ry, 0, 0, y, 0), ut=(-4, -ry * 0.5, 0), hd=(10, -ry * 0.5, 0))
    beak = arms(low(-0.12), (1.2, -0.05, -0.3), (0.85, 0.62, -0.95))
    beak_open, beak_shut = feet(add(beak, lh=(-26, 0, 0), rh=(-26, 0, 0))), feet(add(arms(low(-0.24), (1.2, -0.05, -0.3), (0.85, 0.62, -0.95)), lh=(34, 0, 0), rh=(34, 0, 0)))
    wing_up = feet(arms(low(-0.12, lean=-12), (1.72, 0.62, 0.05), (1.0, 0.12, -0.42)))
    wing_down = feet(arms(low(-0.34, lean=-12), (1.3, -0.12, 0.05), (1.0, 0.1, -0.5)))
    tail = feet(arms(low(-0.55, 26, lean=-20), (1.45, 0.1, 0.1), (1.0, 0.1, -0.45)))
    apart = feet(arms(low(-0.18, lean=-3), (1.35, 0.05, -0.35), (0.95, 0.4, -1.05)))
    clap = feet(arms(low(-0.08, lean=-3), (1.12, 0.05, -0.55), (0.2, 0.45, -1.2)))
    keys, t, step = [], 0.0, 0.15
    for one, two in ((beak_open, beak_shut), (wing_up, wing_down), (tail, mirror(tail)), (apart, clap)):
        for _ in range(4):
            keys += [K(round(t, 3), one, EASE_SMOOTH), K(round(t + step, 3), two, EASE_SMOOTH)]
            t += step * 2
    keys.append(K(round(t, 3), beak_open, EASE_SMOOTH))
    return Clip("Emote_Chicken", keys, loop=True, note="Beaks, wings, tail feathers and claps.")


def clip_hoedown():
    # Four heel taps with the hands on the hips, then high knees under a lasso.
    def hips(y, ry):
        return hands_on_hips(P(lt=(-2, ry, 0, 0, y, 0), ut=(2, -ry, 0), hd=(6, 0, 0)))
    def tap(ry):  # the left heel out in front
        return plant(plant(hips(-0.3, ry), "R", FEET), "L", -FEET - 0.05, -0.95, 0.42, 34)
    hop = feet(hips(0.0, 0))
    hop = add(hop, lt=(0, 0, 0, 0, 0.16, 0), lf=(-16, 0, 0), rf=(-16, 0, 0))
    tap_l, tap_r = tap(8), mirror(tap(8))
    keys, t, half = [], 0.0, 0.25
    for one in (tap_l, tap_r, tap_l, tap_r):
        keys += [K(round(t, 3), hop, EASE_SMOOTH), K(round(t + half * 0.8, 3), one, EASE_SMOOTH)]
        t += half * 2
    # The lasso hand circles over the head: one round for every two knees.
    ring = [(118, 0, 62), (150, 0, 38), (178, 0, 14), (152, 0, -8)]
    fore = [40, 16, 34, 58]
    left = hands_on_hips(P())
    for i in range(8):
        up = i % 2 == 1
        p = P(lt=(-3, 0, 0, 0, -0.06 if up else -0.26, 0), ut=(3, (-6, 0, 6, 0)[i % 4], 0), hd=(8, 0, 0),
              rua=ring[i % 4], rla=(fore[i % 4], 0, 0))
        p.update({j: left[j] for j in ("LeftUpperArm", "LeftLowerArm", "LeftHand")})
        if up:
            side, other, sign = ("L", "R", -1) if i % 4 == 1 else ("R", "L", 1)
            p = plant(p, other, -sign * FEET)
            s = "Left" if side == "L" else "Right"
            p.update(merge({s + "UpperLeg": (92, 0, sign * 6), s + "LowerLeg": (-96, 0, 0), s + "Foot": (-8, 0, 0)}))
        else:
            p = feet(p)
        keys.append(K(round(t, 3), p, EASE_SMOOTH))
        t += half
    keys.append(K(round(t, 3), hop, EASE_SMOOTH))
    return Clip("Emote_Hoedown", keys, loop=True, note="Heel taps, then high knees while a lasso goes round.")


def clip_disco():
    # Points to the sky and across to the other hip, hips swinging; then the same with the left hand.
    def pose(x, y, rz, ry, look, arm, elbow):
        p = P(lt=(0, ry * 0.4, rz, x, y, 0), ut=(2, ry, -rz * 1.7), hd=look)
        left = hands_on_hips(P())
        p.update({j: left[j] for j in ("LeftUpperArm", "LeftLowerArm", "LeftHand")})  # on the hip
        if arm is None:
            p = raised(p, (1.78, 1.12, -0.15), (2.2, 1.85, -0.25))
        else:
            p.update(P(rua=arm, rla=(elbow, 0, 0)))
        return feet(p, left=-0.85, right=0.85)
    high = pose(0.24, -0.16, -7, -10, (14, -14, -4), None, 0)
    dip = pose(0.0, -0.34, 0, 4, (2, 0, 0), (74, 0, 30), 60)
    down = pose(-0.24, -0.18, 7, 20, (-8, 10, 4), (48, 0, -34), 6)
    keys, t = [], 0.0
    for flip in (False, True):
        for _ in range(2):
            for key, ease in ((high, EASE_SMOOTH), (high, EASE_ACCEL), (dip, EASE_SETTLE), (down, EASE_SMOOTH), (down, EASE_ACCEL), (dip, EASE_SETTLE)):
                keys.append(K(round(t, 3), mirror(key) if flip else key, ease))
                t += (0.2, 0.15, 0.15)[(len(keys) - 1) % 3]
    keys.append(K(round(t, 3), high, EASE_SMOOTH))
    return Clip("Emote_Disco", keys, loop=True, note="Points to the sky and to the floor, with each hand in turn.")


def clips():
    return [floor_fix(rig.route_fix(c)) for c in (clip_wave(), clip_side_step(), clip_chicken(), clip_hoedown(), clip_disco())]


def main(argv):
    made = clips()
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(made).replace("chase_r15.py", "emotes_r15.py")
                 .replace("The player chase clips", "The wave and the dances")
                 .replace(" (see docs/CHASE.md, Animations)", ""))
    print("wrote", os.path.relpath(OUT, rig.ROOT))
    if "--report" in argv:
        for c in made:
            low = min((min(rig.lowest(rig.fk_sample(c.sample(c.length * i / 200)), p) for p in rig.JOINTS), i) for i in range(201))
            print(f"{c.name} {c.length}s, {len(c.keys)} keys, lowest {low[0]:.3f} at {c.length * low[1] / 200:.2f}s, "
                  f"starts as it ends: {all(max(abs(a - b) for a, b in zip(full(c.keys[0].pose.get(j, (0,) * 6)), full(c.keys[-1].pose.get(j, (0,) * 6)))) < 0.01 for j in rig.JOINTS)}")
    if "--preview" in argv:
        font = rig.load_font()
        for c in made:
            path = os.path.join(rig.PREVIEW_DIR, c.name.lower() + ".png")
            rig.render_sheet(c, path, font=font)
            print("preview", os.path.relpath(path, rig.ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
