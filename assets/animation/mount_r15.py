#!/usr/bin/env python3
"""Player (R15) clips for riding your own animals (docs/ANIMALS.md, "Riding").

Uses the rig, helpers and preview renderer of chase_r15.py (read the notes at
the top of that file to edit a clip) and writes src/shared/Clips/Mount.luau.
Shared.Chase.ClipBuilder turns every file in src/shared/Clips into standard
KeyframeSequences, editable in Studio's Animation Editor.

    python3 assets/animation/mount_r15.py            # write Mount.luau
    python3 assets/animation/mount_r15.py --preview  # also render contact sheets

The rider's root is fixed to the animal, 2 studs of legs above what they sit on:
in these poses the top of the animal's back is at y = 2.

Five seats, from a narrow back to a broad one: Mount_Close, Mount_Round, Mount_Broad and Mount_Wide have a leg down
either side, further and further apart, and Mount_Front has both legs ahead on a back too wide to straddle. The
game mixes the two that fit the animal best (Shared/Riding.luau); LEGS and FRONT_LIFT are also what
assets/blender/measure/seat.py measures each animal with, so run that again after changing them.

Over any of the seats the rider goes along with the animal's back. Each of these is one sine a loop, and its
weight is how far this animal's back goes, in time with its gait (client Riding.luau):
    Mount_Bob, Mount_Bob2   the hips BOB studs up and down (two beats, as a back often has more than one)
    Mount_Sway, Mount_Surge the hips BOB studs to the right and left, back and forth
    Mount_Rock, Mount_Roll  the hips tilt TILT degrees back and forth, to the left and right; the chest and
                            head tilt back again for most of it, as a rider keeps upright
and Mount_Lift holds the hips BOB studs up. Only these may move the hips: Roblox plays a move of the hips HipHeight / 2 times as large, and a rider's
HipHeight is the height of the animal. The seats would float over a big one.
"""

import math
import os
import sys

import bull_rig as bull
import chase_r15 as rig
from chase_r15 import EASE_LINEAR, EASE_SMOOTH, Clip, K, P

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Mount.luau")
BOB, BOB_SMALL = 20.0, 4.0  # Shared/Riding.luau has them too
TILT, TILT_SMALL = 90.0, 20.0  # and these
UPRIGHT = (0.55, 0.25)  # of the tilt that the chest and the head take back

THIGH, SHIN = 0.83, 1.02  # hip to knee, knee to ankle

# Degrees: how far the leg is out to the side, the thigh ahead of straight down, the shin behind it.
LEGS = {"Close": (5, 38, 14), "Round": (24, 40, 14), "Broad": (41, 44, 10), "Wide": (62, 50, 0)}
FRONT_LIFT = 0.3  # studs the game sits this one higher (Shared/Riding.luau has it too): the thighs lie on the back


UPHILL, DOWNHILL = 60, -30  # degrees (Shared/Riding.luau has them too)


def leg(name):
    """-> knee, ankle on the right, x mirrored on the left"""
    out, thigh, shin = (math.radians(v) for v in LEGS[name])
    down, z = THIGH * math.cos(thigh), -THIGH * math.sin(thigh)
    knee = (0.5 + down * math.sin(out), 2 - down * math.cos(out), z)
    down += SHIN * math.cos(shin)
    return knee, (0.5 + down * math.sin(out), 2 - down * math.cos(out), z + SHIN * math.sin(shin))


def seat(name, breath=0.0):
    p = P(lt=(-5, 0, 0), ut=(-5 + 1.6 * breath, 0, 0), hd=(6 - 1.2 * breath, 0, 0),
          lua=(55, 0, 6), lla=(35, 0, 0), rua=(55, 0, -6), rla=(35, 0, 0),
          lul=(40, 0, -LEGS[name][0]), lll=(-55, 0, 0), rul=(40, 0, LEGS[name][0]), rll=(-55, 0, 0), lf=(10, 0, 0), rf=(10, 0, 0))
    knee, ankle = leg(name)
    for s, side, x in (("L", "Left", -1), ("R", "Right", 1)):
        # Both hands forward on the mane, elbows a little out.
        hand = (x * 0.42, 2.72 + 0.03 * breath, -1.18)
        p = bull.solve(p, bull.ARM[s], (side + "Hand", (0, -0.05, 0)), hand, (x * 1.62, 2.75, -0.35))
        p = bull.solve(p, bull.LEG[s], (side + "Foot", (0, 0, 0)), (x * ankle[0],) + ankle[1:], (x * knee[0],) + knee[1:],
                       hint=1, limits=(-150, -3))
    return p


def front(breath=0.0, slope=0):
    """Both legs ahead, knees up a little, heels on the back, hands on the thighs; `slope`: how
    many degrees the back goes up ahead of them. The legs do it all: the clips that move the hips take their
    lean over from this one, the more the wilder the ride. The chest leans back out of the way of the knees."""
    p = P(lt=(4, 0, 0), ut=(2 + 0.3 * max(slope, 0) + 1.6 * breath, 0, 0), hd=(-3 - 0.2 * max(slope, 0) - 1.2 * breath, 0, 0),
          lua=(35, 0, -12), lla=(45, 0, 0), rua=(35, 0, 12), rla=(45, 0, 0),
          lul=(110 + slope, 0, -7), lll=(-55, 0, 0), rul=(110 + slope, 0, 7), rll=(-55, 0, 0), lf=(-12, 0, 0), rf=(-12, 0, 0))
    turn, up = math.radians(slope), 0.88  # of the thighs, over the hips

    def hand(x, breath):
        return x * 0.62, 2 + up * math.cos(turn) + 0.62 * math.sin(turn) + 0.03 * breath, up * math.sin(turn) - 0.62 * math.cos(turn)
    for s, side, x in (("L", "Left", -1), ("R", "Right", 1)):
        p = bull.solve(p, bull.ARM[s], (side + "Hand", (0, -0.05, 0)), hand(x, breath), (x * 1.6, 3.1, 0.1))
    return p


def clip_seat(name, pose, note):
    return Clip("Mount_" + name, [K(0, pose()), K(1.2, pose(breath=1.0), EASE_SMOOTH), K(2.4, pose())], loop=True, floor=False, note=note)


def clip_lift(name="Lift", bob=BOB):
    return Clip("Mount_" + name, [K(t, P(lt=(-5, 0, 0, 0, bob, 0)), EASE_LINEAR) for t in (0, 1)], loop=True, priority="Action2",
                joints=["LowerTorso"], floor=False, note="The hips held up, for a gait with a higher back.")


def clip_move(name, axis, note, bob=BOB, n=24):
    """The hips along x, y or z (axis 0, 1, 2)."""
    keys = []
    for i in range(n + 1):
        to = [0, 0, 0]
        to[axis] = bob * math.sin(2 * math.pi * i / n)
        keys.append(K(i / n, P(lt=(-5, 0, 0, *to)), EASE_LINEAR))
    return Clip("Mount_" + name, keys, loop=True, priority="Action2", joints=["LowerTorso"], floor=False, note=note)


def clip_tilt(name, axis, note, tilt=TILT, n=24):
    """The hips about x or z (axis 0, 2)."""
    keys = []
    for i in range(n + 1):
        lt, ut, hd = [-5, 0, 0], [-5, 0, 0], [6, 0, 0]  # as in the seats
        much = tilt * math.sin(2 * math.pi * i / n)
        lt[axis] += much
        ut[axis] -= much * UPRIGHT[0]
        hd[axis] -= much * UPRIGHT[1]
        keys.append(K(i / n, P(lt=tuple(lt), ut=tuple(ut), hd=tuple(hd)), EASE_LINEAR))
    return Clip("Mount_" + name, keys, loop=True, priority="Action2", joints=["LowerTorso", "UpperTorso", "Head"], floor=False, note=note)


def moves(size, bob, tilt):
    return [clip_move("Bob" + size, 1, "The hips, up and down with the animal's back.", bob),
            clip_move("Bob2" + size, 1, "The same, for its second beat.", bob),
            clip_move("Sway" + size, 0, "The hips, from side to side with the animal's back.", bob),
            clip_move("Surge" + size, 2, "The hips, back and forth with the animal's back.", bob),
            clip_tilt("Rock" + size, 0, "Tilting back and forth with the animal's back.", tilt),
            clip_tilt("Roll" + size, 2, "Tilting from side to side with the animal's back.", tilt),
            clip_lift("Lift" + size, bob)]


def build():
    def legs(name):
        return lambda breath=0.0: seat(name, breath)
    return [clip_seat("Close", legs("Close"), "Riding a narrow back, legs down against its sides."),
            clip_seat("Round", legs("Round"), "Riding a rounder back, legs round its sides."),
            clip_seat("Broad", legs("Broad"), "Riding a broad back, legs as far out as they go."),
            clip_seat("Wide", legs("Wide"), "Riding a very broad back, legs over its sides, knees up."),
            clip_seat("Front", front, "Sitting on a back too wide to straddle, legs ahead."),
            clip_seat("Uphill", lambda breath=0.0: front(breath, UPHILL), "The same where the back goes up steeply ahead."),
            clip_seat("Downhill", lambda breath=0.0: front(breath, DOWNHILL), "The same where it goes down.")] + moves("", BOB, TILT) + moves("_Small", BOB_SMALL, TILT_SMALL)


def main(argv):
    clips = build()
    text = rig.data_luau(clips).replace("chase_r15.py", "mount_r15.py").replace("The player chase clips", "The clips for riding an animal") \
        .replace("docs/CHASE.md, Animations", "docs/ANIMALS.md, Riding")
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote", os.path.relpath(OUT, rig.ROOT))
    if "--preview" in argv:
        font = rig.load_font()
        out = next((a.split("=", 1)[1] for a in argv if a.startswith("--out=")), rig.PREVIEW_DIR)
        for c in clips:
            rig.render_sheet(c, os.path.join(out, c.name.lower() + ".png"), font=font)


if __name__ == "__main__":
    main(sys.argv[1:])
