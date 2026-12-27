#!/usr/bin/env python3
"""Player (R15) clips for carrying a bag of feed, tearing it open and pouring it.

Uses the rig, helpers and preview renderer of chase_r15.py (read the notes at
the top of that file to edit a clip). Writes src/shared/Clips/Feed.luau, which
Shared.Chase.ClipBuilder turns into standard KeyframeSequences, editable in
Studio's Animation Editor, and src/shared/Config/FeedPoses.luau, which
Models/FeedGrip.luau uses to size and place the bag for each avatar.

    python3 assets/animation/feed_r15.py            # write both, check the hands on every body
    python3 assets/animation/feed_r15.py --preview  # also render contact sheets, bag included

Why both palms stay on the bag on any avatar: a clip only holds joint angles, so
longer arms put the hands somewhere else. Here both arms mirror each other, and
seen from the front they never move: every part turns about the shoulder-to-shoulder
axis only, on top of a splay that stays the same ("splay" in HOLD and the pours). So the palms face each other, fingers turned in to grip,
and stay the same distance apart all through a clip, on any proportions
(pouring about 0.1 studs a side looser than holding). The bag is made as wide as that distance (fit()). The torso and head can turn
freely, because the arms and the bag go with them. Keep to this when editing: change
arm angles through arms(), and both arms alike. Only the tear moves the left hand away.
"""

import math
import os
import sys

import chase_r15 as rig
from chase_r15 import (EASE_ACCEL, EASE_SETTLE, EASE_SMOOTH, Clip, K, angles,
                       cf_mul, cf_pos, fk, grip, mat_mul)

SHARED = os.path.join(rig.ROOT, "src", "shared")
OUT = os.path.join(SHARED, "Clips", "Feed.luau")
OUT_POSES = os.path.join(SHARED, "Config", "FeedPoses.luau")

# assets/blender/feed_bags.py: origin at the bottom centre, the label away from the player.
BAG = (1.7, 2.5, 0.92)
GRIP_WIDTH = 1.7            # between the flat sides that the palms press on
TAB = (-0.89, 2.32, 0.0)    # the strip's pull tab, on the player's left
MOUTH_Y = 2.12

PRESS, PRESS_BLOCK = 0.71, 0.25 # how far a modelled hand sinks into the cloth, in hand widths, and a plain block:
                            # a modelled one is hollow with its thumb out. Alex: rather slightly too close than not enough
NARROWEST = 0.5             # long, thin arms meet closer than this: they hug the bag a little tighter
TALLEST, SLIM = 0.88, 1.25  # the bag never grows taller than this, or it hides the face; a narrow one may be this much slimmer

# Angles about the shoulder axis as seen in the world: 0 hangs down, 90 points ahead.
# pitch is the bag's turn in the hand, so its tilt is hand + pitch: 0 upright, -90 lying with
# its top ahead. height and depth say where on the bag the palms are (depth - is the label side).
# splay is upper arm out, forearm back in, fingers in. Carrying presses about 0.1 studs further
# into each side than pouring, and the bag's width comes from HOLD. check() stops if the pours
# leave the cloth.
# Each clip has its own grip: carried with the fingers round the front corners, poured with them
# along the sides. FeedBag.regrip turns the bag from one to the other while the arms go up.
HOLD = dict(lean=2, upper=55, fore=58, hand=96, pitch=-109, height=1.3, depth=-0.01, splay=(3, -48, -34))
POUR = dict(lean=-7, upper=87, fore=90, hand=38, pitch=-140, height=0.9, depth=-0.05, splay=(3, -42.5, -20))
POUR_HIGH = dict(lean=-7, upper=126, fore=129, hand=52, pitch=-148, height=0.75, depth=0.0, splay=(3, -42.5, -20))

# Only the upper body, so the legs keep walking under a carried bag.
UPPER = [j for j in rig.JOINTS if "Leg" not in j and "Foot" not in j and j != "LowerTorso"]

# Bodies measured in Studio: the two block shapes' extremes, a Rthro and a slender one,
# and a real avatar.
# Ground to root middle; then each joint in its parent part and in the part; hand size.
BODIES = {
    "normal": dict(root=3.0, waist=((0, -1.0, 0), (0, -0.2, 0), (0, 0.2, 0), (0, -0.8, 0)), shoulder=((1.0, 0.563, 0), (-0.5, 0.394, 0)),
                   elbow=(-0.334, 0.259), wrist=(-0.501, 0.125), hand=(1.0, 0.3, 1.0), torso=(2.0, 1.6, 1.0), neck=(0.8, -0.586)),
    "min": dict(root=3.557, waist=((0, -0.9, 0), (0, -0.236, 0), (0, 0.236, 0), (0, -0.942, 0)), shoulder=((0.723, 0.663, 0), (-0.395, 0.476, 0)),
                elbow=(-0.404, 0.312), wrist=(-0.605, 0.132), hand=(0.746, 0.317, 0.862), torso=(1.446, 1.885, 0.798), neck=(0.943, -0.552)),
    "max": dict(root=3.15, waist=((0, -1.05, 0), (0, -0.21, 0), (0, 0.21, 0), (0, -0.84, 0)), shoulder=((1.0, 0.591, 0), (-0.5, 0.414, 0)),
                elbow=(-0.351, 0.272), wrist=(-0.526, 0.131), hand=(1.0, 0.315, 1.0), torso=(2.0, 1.68, 1.0), neck=(0.84, -0.586)),
    "rthro": dict(root=3.952, waist=((0, -1.0, 0), (0, -0.262, 0), (0, 0.262, 0), (0, -1.047, 0)), shoulder=((1.033, 0.737, 0), (-0.565, 0.529, 0)),
                  elbow=(-0.448, 0.347), wrist=(-0.672, 0.147), hand=(1.066, 0.352, 1.231), torso=(2.066, 2.094, 1.14), neck=(1.047, -0.552)),
    "slender": dict(root=3.823, waist=((0, -1.05, 0), (0, -0.211, 0), (0, 0.211, 0), (0, -1.012, 0)), shoulder=((0.634, 0.712, 0), (-0.351, 0.5, 0)),
                    elbow=(-0.424, 0.328), wrist=(-0.635, 0.154), hand=(0.663, 0.37, 0.766), torso=(1.267, 2.023, 0.709), neck=(1.012, -0.552)),
    # Alex's avatar: modelled limbs whose joints are off centre, and hands 1.1 tall
    "modelled": dict(root=2.9712, waist=((0, -1.0, 0), (0, -0.1304, 0.1), (0, 0.2696, 0.1), (0, -0.7441, 0.0443)),
                     shoulder=((1.0, 0.6189, 0.0443), (-0.1926, 0.4621, -0.019)), elbow=((0.3074, -0.2659, -0.019), (0.1899, 0.2811, -0.1021)),
                     wrist=((0.1899, -0.4789, -0.1021), (0.1171, 0.2164, -0.002)), hand=(0.6933, 1.1019, 0.7443), torso=(1.8154, 1.7732, 1.1102),
                     neck=(0.8, -0.586)),
}


def use_body(name):
    """Makes chase_r15's fk() work out poses for another body."""
    b = BODIES[name]
    rig.HRP_POS = (0.0, b["root"], 0.0)
    r = dict(rig.RIG)
    size = lambda j, s=None: s or r[j][3]
    r["LowerTorso"] = ("HumanoidRootPart", b["waist"][0], b["waist"][1], size("LowerTorso"))
    r["UpperTorso"] = ("LowerTorso", b["waist"][2], b["waist"][3], b["torso"])
    r["Head"] = ("UpperTorso", (0, b["neck"][0], 0), (0, b["neck"][1], 0), size("Head"))
    for side, s in (("Right", 1), ("Left", -1)):
        def ends(joint):            # a number is a height on the part's middle line
            return [(s * v[0], v[1], v[2]) if isinstance(v, tuple) else (0, v, 0) for v in b[joint]]
        r[side + "UpperArm"] = ("UpperTorso", *ends("shoulder"), size(side + "UpperArm"))
        r[side + "LowerArm"] = (side + "UpperArm", *ends("elbow"), size(side + "LowerArm"))
        r[side + "Hand"] = (side + "LowerArm", *ends("wrist"), b["hand"])
    rig.RIG = r


def inverse(cf):
    r, p = cf
    t = [[r[j][i] for j in range(3)] for i in range(3)]
    return (t, tuple(-sum(t[i][k] * p[k] for k in range(3)) for i in range(3)))


def point(cf, v):
    return cf_mul(cf, cf_pos(v))[1]


def arms(pose, at, sides=("Right", "Left")):
    """Puts the arms at `at`'s world angles. Mirrored, and always with the same splay."""
    pose = dict(pose)
    out, back, toe = at["splay"]
    for side in sides:
        s = 1 if side == "Right" else -1
        fore = mat_mul(mat_mul(angles(0, 0, -s * out), angles(at["fore"] - at["upper"], 0, 0)), angles(0, 0, s * back))
        hand = mat_mul(mat_mul(angles(0, 0, -s * back), angles(at["hand"] - at["fore"], 0, 0)), angles(0, 0, s * toe))
        pose[side + "UpperArm"] = (at["upper"] - at["lean"], 0, s * out, 0, 0, 0)
        for joint, m in (("LowerArm", fore), ("Hand", hand)):
            pose[side + joint] = tuple(round(a, 3) + 0 for a in rig.mat_to_euler(m)) + (0, 0, 0)
    return pose


def pose(at, turn=(0, 0, 0), head=(0, 0, 0), back=0.0, **change):
    """A pose with both palms on the bag. `turn` moves the whole upper body, bag
    included; `head` is on top of looking straight ahead."""
    at = {**at, **{k: at[k] + v for k, v in change.items()}}
    p = {"UpperTorso": (at["lean"] + turn[0], turn[1], turn[2], 0, 0, 0),
         "Head": (head[0] - at["lean"], head[1], head[2], 0, 0, back)}
    return arms(p, at)


def fit():
    """(how wide, how tall, middle of the right hand from the bag's middle) on the current
    body. Models/FeedGrip.luau does the same sum."""
    x = fk(pose(HOLD))["RightHand"][1][0]
    width, height, _ = rig.RIG["RightHand"][3]
    press = width * (PRESS if height > width else PRESS_BLOCK)
    wide = max(2 * (x - width / 2 + press) / GRIP_WIDTH, NARROWEST)
    return wide, min(wide * SLIM, TALLEST), x


def bag_in_hand(at):
    tall = fit()[1]
    x = fk(pose(at))["RightHand"][1][0]
    turn = cf_mul((angles(0, 0, -at["splay"][2]), (0, 0, 0)), (angles(at["pitch"], 0, 0), (-x, 0, 0)))
    return cf_mul(turn, cf_pos((0, -at["height"] * tall, -at["depth"] * tall)))


def on_bag(v):
    """A point on the bag as modelled, on the bag as sized for the current body."""
    wide, tall, _ = fit()
    return (v[0] * wide, v[1] * tall, v[2] * tall)


def bag(world, at):
    return cf_mul(world["RightHand"], bag_in_hand(at))


# ---- the clips -------------------------------------------------------------

def clip_hold():
    a = pose(HOLD)
    b = pose(HOLD, turn=(-0.8, 0, 0), head=(0.8, 0, 0))
    return Clip("Feed_Hold", [K(0, a, EASE_SMOOTH), K(1.1, b, EASE_SMOOTH), K(2.2, a, EASE_SMOOTH)], joints=UPPER, loop=True,
                priority="Action", floor=False, note="Carries the bag in both arms. Legs are left to the walk.")


def clip_tear():
    """The right hand keeps the bag; the left takes the tab, strains and rips."""
    def at(left=None, tab=None, lh=(0, 0, 0), out=0.35, drop=0.25, **body):
        p = pose(HOLD, **body)
        if tab:
            t = on_bag(TAB)
            left = point(bag(fk(p), HOLD), (t[0] + tab[0], t[1] + tab[1], t[2] + tab[2]))
        p = grip(p, "L", left, out, drop, seed=(80, 0, 10, 60))
        p["LeftHand"] = (*lh, 0, 0, 0)
        return p
    start = pose(HOLD)
    grab = at(tab=(-0.39, -0.08, -0.02), lh=(10, 0, 20), turn=(0, -4, 0), head=(-10, 14, 0))
    strain = at(tab=(-0.42, -0.08, 0.0), lh=(18, 0, 20), turn=(-3, -9, 2), head=(-12, 18, 0))
    rip = at(tab=(-0.47, -0.02, 0.0), lh=(4, 0, 14), turn=(1, 2, 0), head=(-8, 14, 0))
    toss = at(left=(-2.2, 4.0, -0.8), lh=(-10, 0, -20), out=0.2, drop=0.1, turn=(3, 12, 0), head=(-4, 16, 0))
    keys = [K(0, start, EASE_SMOOTH), K(0.3, grab, EASE_SMOOTH), K(0.62, strain, EASE_ACCEL),
            K(0.78, rip, EASE_SETTLE, markers=["Rip"]), K(1.04, toss, EASE_SMOOTH), K(1.4, start, EASE_SMOOTH)]
    return Clip("Feed_Tear", keys, joints=UPPER, priority="Action3", floor=False, note="Grabs the tab, strains and rips the top strip off the bag.")


def shake(at, head, back):
    a = pose(at, head=head, back=back)
    b = pose(at, head=head, back=back, upper=3, fore=4, hand=1, turn=(0, 0, 2.5))
    c = pose(at, head=head, back=back, upper=1, fore=1, hand=-4, turn=(0, 0, -2.5))
    return [K(0, a, EASE_SMOOTH), K(0.28, b, EASE_ACCEL), K(0.42, a, EASE_SMOOTH), K(0.72, c, EASE_SMOOTH), K(1.0, a, EASE_SMOOTH)]


def clip_pour():
    return Clip("Feed_Pour", shake(POUR, (-10, 0, 0), 0.15), joints=UPPER, loop=True, priority="Action3", floor=False,
                note="Tips the open bag over the trough and shakes it out.")


def clip_pour_high():
    return Clip("Feed_PourHigh", shake(POUR_HIGH, (6, 0, 0), 0.3), joints=UPPER, loop=True, priority="Action3", floor=False,
                note="The same with the arms up, over a tall trough's brim. The head is drawn back.")


# ---- checks and output -------------------------------------------------------

def samples(clip, n=40):
    return [rig.fk_sample(clip.sample(clip.length * i / n)) for i in range(n + 1)]


GRIPS = {"Feed_Hold": HOLD, "Feed_Tear": HOLD, "Feed_Pour": POUR, "Feed_PourHigh": POUR_HIGH}


def mouth(clip):
    """Lowest point of the open end over the clip, and how far ahead the lip is."""
    low, ahead = 9, 9
    for world in samples(clip):
        b = bag(world, GRIPS[clip.name])
        low = min(low, *(point(b, on_bag((sx * 0.8, MOUTH_Y, sz * 0.33)))[1] for sx in (-1, 1) for sz in (-1, 1)))
        ahead = min(ahead, -point(b, on_bag((0, MOUTH_Y, 0)))[2])
    return low, ahead


def check(clips):
    """How far each palm is from the bag's side, in studs, on every body."""
    print(f"{'body':8} {'bag':>11}  {'palm off its place (R, L), slip, pour to hold':46}  brim/reach low and high")
    worst = 0
    for name in BODIES:
        use_body(name)
        wide, tall, _ = fit()
        off, slip, apart = [0, 0], 0, 0
        for clip in (clips[0], clips[2], clips[3]):
            at = GRIPS[clip.name]
            x = fk(pose(at))["RightHand"][1][0]
            apart = max(apart, x - fit()[2])     # the pours hold it a little looser
            for world in samples(clip):
                b = inverse(bag(world, at))
                for i, (side, s) in enumerate((("Right", 1), ("Left", -1))):
                    hand = point(b, world[side + "Hand"][1])
                    off[i] = max(off[i], abs(hand[0] - s * x))
                    slip = max(slip, math.hypot(hand[1] - at["height"] * tall, hand[2] - at["depth"] * tall))
        hand = rig.RIG["RightHand"][3]
        press = hand[0] * (PRESS if hand[1] > hand[0] else PRESS_BLOCK)
        worst = max(worst, *off, slip, apart + 0.05 - press)
        tab = clips[1].keys[2].pose
        world = fk(tab)
        reach = math.dist(world["LeftHand"][1], point(bag(world, HOLD), on_bag(TAB)))
        pours = "  ".join("%.2f / %.2f" % mouth(c) for c in clips[2:])
        print(f"{name:8} {wide:5.3f} {tall:5.3f}  {off[0]:.4f} {off[1]:.4f} {slip:.4f} {apart:.4f} {'':18}{pours}   hand to tab {reach:.2f}")
    use_body("normal")
    if worst > 0.01:
        sys.exit("a palm leaves the bag")


def poses_luau(tear):
    # Half way between where a block hand and a modelled one have it, so neither sees the strip jump.
    rip, spots = next(k for k in tear.keys if "Rip" in k.markers).pose, []
    for name in ("modelled", "normal"):
        use_body(name)
        world = fk(rip)
        b = cf_mul(inverse(world["LeftHand"]), bag(world, HOLD))
        spots.append(point(b, on_bag(TAB)))
    r, p = b[0], [sum(v) / 2 for v in zip(*spots)]
    n = ", ".join(f"{round(v, 4) + 0:g}" for v in [*p, *r[0], *r[1], *r[2]])
    row = lambda name, d: f"\t{name} = {{ " + ", ".join(f"{k} = {v:g}" for k, v in d.items() if k != "splay") + ", splay = { upper = %g, fore = %g, hand = %g } },\n" % d["splay"]
    return ("--!strict\n-- GENERATED by assets/animation/feed_r15.py -- do not edit by hand.\n"
            "-- The arm angles in the Feed_ clips and how the bag sits in the hands, for\n"
            "-- Models/FeedGrip.luau. Angles are in degrees about the\n"
            "-- shoulder axis: 0 hangs down, 90 points ahead. docs/FEED.md, Animations.\n"
            "return {\n"
            f"\tgripWidth = {GRIP_WIDTH}, -- the bag's width between the palms\n\tpress = {PRESS}, -- how far a modelled hand sinks into the cloth, in hand widths\n\tpressBlock = {PRESS_BLOCK}, -- the same for a plain block hand\n"
            f"\tnarrowest = {NARROWEST}, -- long, thin arms hug it a little tighter\n\ttallest = {TALLEST}, -- the bag gets wider than this, not taller, or it hides the face\n\tslim = {SLIM}, -- how much taller for its width a narrow bag may be\n\tmouth = {MOUTH_Y}, -- height of the open end\n"
            + row("hold", HOLD) + row("Pour", POUR) + row("PourHigh", POUR_HIGH)
            + f"\t-- the pull tab on the bag, and the tab in the left hand when the strip comes off, turned like the bag\n"
            + f"\ttab = Vector3.new({TAB[0]}, {TAB[1]}, {TAB[2]}),\n\ttabInLeftHand = CFrame.new({n}),\n}}\n")


def draw_bag(plain, at):
    """Adds the bag to chase_r15's stick figure."""
    def draw(d, world, view, cx, cy, scale, offset_z=0.0):
        plain(d, world, view, cx, cy, scale, offset_z)
        b = bag(world, at)
        r, u, _ = rig.camera(view)
        pts = [point(b, on_bag((sx * BAG[0] / 2, y, sz * BAG[2] / 2))) for y in (0, BAG[1]) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        s = [(cx + sum(q[i] * r[i] for i in range(3)) * scale, cy - sum(q[i] * u[i] for i in range(3)) * scale) for q in pts]
        for i in range(4):
            j = (i + 1) % 4
            d.line([s[i], s[j]], fill=(120, 80, 20), width=2)
            d.line([s[4 + i], s[4 + j]], fill=(220, 40, 40), width=3)
            d.line([s[i], s[4 + i]], fill=(120, 80, 20), width=2)
    return draw


def main(argv):
    use_body("normal")
    clips = [clip_hold(), clip_tear(), clip_pour(), clip_pour_high()]
    check(clips)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(clips).replace("chase_r15.py", "feed_r15.py")
                 .replace("The player chase clips", "The feed bag clips")
                 .replace("docs/CHASE.md, Animations", "docs/FEED.md"))
    with open(OUT_POSES, "w", encoding="utf-8") as fh:
        fh.write(poses_luau(clips[1]))
    print("wrote", os.path.relpath(OUT, rig.ROOT), "and", os.path.relpath(OUT_POSES, rig.ROOT))
    if "--preview" in argv:
        plain = rig.draw_figure
        font = rig.load_font()
        for c in clips:
            rig.draw_figure = draw_bag(plain, GRIPS[c.name])
            path = os.path.join(rig.PREVIEW_DIR, c.name.lower() + ".png")
            rig.render_sheet(c, path, font=font)
            print("preview", os.path.relpath(path, rig.ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
