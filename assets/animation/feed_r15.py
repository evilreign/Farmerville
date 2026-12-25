#!/usr/bin/env python3
"""Player (R15) clips for carrying a bag of feed, tearing it open and pouring it.

Uses the rig, helpers and preview renderer of chase_r15.py (read the notes at
the top of that file to edit a clip) and writes src/shared/Clips/Feed.luau.
Shared.Chase.ClipBuilder turns every file in src/shared/Clips into standard
KeyframeSequences, editable in Studio's Animation Editor.

    python3 assets/animation/feed_r15.py            # write Feed.luau
    python3 assets/animation/feed_r15.py --preview  # also render contact sheets, bag included

The bag is a Tool, so it follows the right hand. Every key says where the bag
is; the right hand is worked out from that, and the left hand holds the other
side or the strip. The arms and torso are all these clips move: the player's own
legs keep standing or walking. GRIP below must match Models/FeedBag.luau, which
the script checks against the hold pose and prints.
"""

import math
import os
import sys

import chase_r15 as rig
from chase_r15 import (EASE_ACCEL, EASE_SETTLE, EASE_SMOOTH, Clip, K, P,
                       angles, cf_mul, cf_pos, fk, grip, mat_mul, mat_to_euler)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Feed.luau")
BAG = (1.7, 2.5, 0.9)       # assets/Feed/FeedBag_*: origin at the bottom centre
SIDE = 0.98                 # a hand's middle beside the bag, from the bag's middle
HOLD_Y = 1.0                # hands this high on the bag
TAB = (-0.95, 2.35, 0.0)    # the strip's pull tab, on the player's left


def inverse(cf):
    r, p = cf
    t = [[r[j][i] for j in range(3)] for i in range(3)]
    return (t, tuple(-sum(t[i][k] * p[k] for k in range(3)) for i in range(3)))


def point(cf, v):
    return cf_mul(cf, cf_pos(v))[1]


def bag(y, z, pitch=0.0, roll=0.0, x=0.0, yaw=0.0):
    """Bag in character space with the middle between the hands at (x, y, z).
    pitch + tips the top away from the player."""
    return cf_mul((angles(-pitch, yaw, roll), (x, y, z)), cf_pos((0, -HOLD_Y, 0)))


# The bag turns about 140 degrees in the hand between holding and pouring. The grip
# puts half of that in each, so neither pose has a broken-looking wrist, and the
# forearm takes over most of the twist (Roblox rigs allow it).
GRIP = None                 # bag relative to the right hand
TWIST = 0.6

# Only the upper body, so the legs keep walking under a carried bag.
UPPER = [j for j in rig.JOINTS if "Leg" not in j and "Foot" not in j and j != "LowerTorso"]


def turn_hand(p, side, want):
    """Turns forearm and hand until the hand's rotation is `want` (character space)."""
    have = fk({**p, side + "Hand": (0,) * 6})[side + "Hand"]
    m = mat_mul(inverse(have)[0], want)
    x, y, z, w = rig.mat_to_quat(m)
    twist = math.degrees(2 * math.atan2(y, w))
    twist = (twist + 180) % 360 - 180
    fore = p[side + "LowerArm"]
    p[side + "LowerArm"] = (fore[0], round(twist * TWIST, 2), 0, 0, 0, 0)
    have = fk({**p, side + "Hand": (0,) * 6})[side + "Hand"]
    p[side + "Hand"] = tuple(round(a, 2) for a in mat_to_euler(mat_mul(inverse(have)[0], want))) + (0, 0, 0)
    return p


def right_arm(p, b, out=0.12, drop=0.3):
    p = grip(p, "R", point(b, (SIDE, HOLD_Y, 0)), out, drop)
    if GRIP is None:
        return p
    return turn_hand(p, "Right", cf_mul(b, inverse(GRIP))[0])


def find_grip(hold, pour):
    global GRIP
    def forearm(b, **body):
        p = grip(P(**body), "R", point(b, (SIDE, HOLD_Y, 0)), 0.12, 0.3)
        return fk({**p, "RightHand": (0,) * 6})["RightHand"]
    fh, fp = forearm(hold, ut=(3, 0, 0)), forearm(pour, ut=(-6, 0, 0))
    whole = mat_mul(mat_mul(inverse(fp)[0], pour[0]), mat_mul(inverse(hold)[0], fh[0]))
    half = rig.quat_to_mat(rig.slerp((0, 0, 0, 1), rig.mat_to_quat(whole), 0.5))
    hand = (mat_mul(fh[0], inverse((half, (0, 0, 0)))[0]), fh[1])
    # the hand turns about its joint, so aim its middle at the bag's side again
    hand = (hand[0], point(hold, (SIDE, HOLD_Y, 0)))
    GRIP = cf_mul(inverse(hand), hold)


def pose(b, left=None, lh=None, l_out=0.12, l_drop=0.3, **body):
    p = P(**body)
    p.setdefault("LowerTorso", (0,) * 6)
    p.setdefault("UpperTorso", (0,) * 6)
    p.setdefault("Head", (0,) * 6)
    p = right_arm(p, b)
    p = grip(p, "L", left or point(b, (-SIDE, HOLD_Y, 0)), l_out, l_drop)
    if lh:
        p["LeftHand"] = tuple(lh) + (0, 0, 0)
    elif left is None:                       # the right hand's mirror image
        for joint in ("LowerArm", "Hand"):
            r = p["Right" + joint]
            p["Left" + joint] = (r[0] if joint == "Hand" else p["LeftLowerArm"][0], -r[1], -r[2], 0, 0, 0)
    # the legs stay the player's own, so the hips do too
    p.pop("LowerTorso")
    return p


def clip_hold():
    a = pose(bag(2.62, -1.22, pitch=-6), ut=(3, 0, 0), hd=(2, 0, 0))
    b = pose(bag(2.58, -1.22, pitch=-6), ut=(1.5, 0, 0), hd=(3, 0, 0))
    return Clip("Feed_Hold", joints=UPPER, keys=[K(0, a, EASE_SMOOTH), K(1.2, b, EASE_SMOOTH), K(2.4, a, EASE_SMOOTH)], loop=True,
                priority="Action", floor=False, note="Hugs the bag of feed in front of the chest.")


def clip_tear():
    rest = bag(2.62, -1.22, pitch=-6)
    up = bag(2.72, -1.22, pitch=2, roll=-5)
    start = pose(rest, ut=(3, 0, 0), hd=(2, 0, 0))
    grab = pose(up, left=point(up, TAB), lh=(20, 0, -10), l_out=0.45, l_drop=0.1, ut=(-3, 6, 0), hd=(-14, 8, 0))
    strain = pose(bag(2.66, -1.2, pitch=6, roll=-9), left=point(up, (-0.85, 2.5, 0.12)), lh=(35, 0, -10), l_out=0.5, l_drop=0.0,
                  ut=(-6, 12, 0), hd=(-16, 10, 0))
    # across the bag and out: the strip comes off along its whole length
    rip = pose(bag(2.6, -1.18, pitch=-2, roll=7), left=(0.35, 4.35, -1.35), lh=(10, 0, 0), l_out=0.3, l_drop=0.0,
               ut=(4, -16, 0), hd=(2, -10, 0))
    toss = pose(bag(2.6, -1.2, pitch=-4, roll=3), left=(-1.55, 3.9, -1.0), lh=(-10, 0, 20), l_out=0.3, l_drop=0.1,
                ut=(4, 10, 0), hd=(0, 14, 0))
    keys = [K(0, start, EASE_SMOOTH), K(0.3, grab, EASE_SMOOTH), K(0.62, strain, EASE_ACCEL),
            K(0.78, rip, EASE_SETTLE, markers=["Rip"]), K(1.04, toss, EASE_SMOOTH), K(1.4, start, EASE_SMOOTH)]
    return Clip("Feed_Tear", keys, joints=UPPER, priority="Action3", floor=False, note="Grabs the tab, strains and rips the top strip off the bag.")


def clip_pour():
    def at(pitch, y, roll, nod=0.0):
        return pose(bag(y, -1.86, pitch=pitch, roll=roll), l_out=0.25, l_drop=0.2, ut=(-6 + nod, 0, 0), hd=(4, 0, 0))
    a, b, c = at(104, 3.8, 0), at(112, 3.92, 3, 1.5), at(108, 3.74, -3, -1)
    keys = [K(0, a, EASE_SMOOTH), K(0.28, b, EASE_ACCEL), K(0.42, a, EASE_SMOOTH), K(0.72, c, EASE_SMOOTH), K(1.0, a, EASE_SMOOTH)]
    return Clip("Feed_Pour", keys, joints=UPPER, loop=True, priority="Action3", floor=False, note="Tips the open bag over the trough and shakes it out.")


def clip_pour_high():
    """For troughs with a brim at chest height: the bag is held up at eye level,
    the head drawn back from it. Solved for a bag tipped 108 degrees that clears a
    3.8 brim, with the wrist bent as little as the grip allows; the shake is all in
    the shoulders."""
    def at(lift=0.0, lean=0.0):
        right = {"UpperArm": (125.9 + lift, 32.4, -16.5), "LowerArm": (0, -74.5, 0), "Hand": (-15.7, -48.4, 69.2)}
        p = {"UpperTorso": (-2, 0, lean, 0, 0, 0), "Head": (15, 0, -lean, 0, 0, 0.22)}
        for joint, (x, y, z) in right.items():
            p["Right" + joint] = (x, y, z, 0, 0, 0)
            p["Left" + joint] = (x, -y, -z, 0, 0, 0)
        return p
    a, b, c = at(), at(5, 1.5), at(1, -1.5)
    keys = [K(0, a, EASE_SMOOTH), K(0.28, b, EASE_ACCEL), K(0.42, a, EASE_SMOOTH), K(0.72, c, EASE_SMOOTH), K(1.0, a, EASE_SMOOTH)]
    return Clip("Feed_PourHigh", keys, joints=UPPER, loop=True, priority="Action3", floor=False, note="The same from higher up, over a tall trough's brim.")


def mouth(clip):
    """Lowest point of the open end over the clip, and how far ahead the lip is."""
    low, ahead = 9, []
    for i in range(41):
        b = cf_mul(rig.fk_sample(clip.sample(clip.length * i / 40))["RightHand"], GRIP)
        # the open end is 2.15 up; the torn edge is as wide and deep as the bag
        pts = [point(b, (sx * 0.85, 2.15, sz * 0.45)) for sx in (-1, 1) for sz in (-1, 1)]
        low = min(low, min(q[1] for q in pts))
        lip = point(b, (0, 2.1, -0.23))
        ahead.append(-lip[2])
    return round(low, 2), round(min(ahead), 2), round(max(ahead), 2)


def lua_cf(cf):
    r, p = cf
    n = [*p, *r[0], *r[1], *r[2]]
    return "CFrame.new(" + ", ".join(f"{round(v, 4) + 0:g}" for v in n) + ")"


def draw_bag(plain):
    """Adds the bag to chase_r15's stick figure."""
    def draw(d, world, view, cx, cy, scale, offset_z=0.0):
        plain(d, world, view, cx, cy, scale, offset_z)
        b = cf_mul(world["RightHand"], GRIP)
        r, u, _ = rig.camera(view)
        pts = [point(b, (sx * BAG[0] / 2, y, sz * BAG[2] / 2)) for y in (0, BAG[1]) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        s = [(cx + sum(q[i] * r[i] for i in range(3)) * scale, cy - sum(q[i] * u[i] for i in range(3)) * scale) for q in pts]
        for i in range(4):
            j = (i + 1) % 4
            d.line([s[i], s[j]], fill=(120, 80, 20), width=2)
            d.line([s[4 + i], s[4 + j]], fill=(220, 40, 40), width=3)
            d.line([s[i], s[4 + i]], fill=(120, 80, 20), width=2)
    return draw


def main(argv):
    find_grip(bag(2.62, -1.22, pitch=-6), bag(3.8, -1.86, pitch=104))
    clips = [clip_hold(), clip_tear(), clip_pour(), clip_pour_high()]
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(clips).replace("chase_r15.py", "feed_r15.py")
                 .replace("The player chase clips", "The feed bag clips")
                 .replace("docs/CHASE.md, Animations", "docs/FEED.md"))
    print("wrote", os.path.relpath(OUT, rig.ROOT))
    print("IN_HAND =", lua_cf(GRIP))
    for c in clips:                          # a wrist past about 90 degrees looks broken
        bend = [rig.angles(*k.pose["RightHand"][:3]) for k in c.keys]
        print(c.name, "right wrist", [round(math.degrees(math.acos(max(-1, min(1, (m[0][0] + m[1][1] + m[2][2] - 1) / 2))))) for m in bend])
    for c in clips[2:]:                      # Config/Feed.luau's POURS
        print(c.name, "mouth: lowest %s, ahead %s to %s" % mouth(c))
    if "--preview" in argv:
        rig.draw_figure = draw_bag(rig.draw_figure)
        font = rig.load_font()
        for c in clips:
            path = os.path.join(rig.PREVIEW_DIR, c.name.lower() + ".png")
            rig.render_sheet(c, path, font=font)
            print("preview", os.path.relpath(path, rig.ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
