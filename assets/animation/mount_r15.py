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

Mount_Sit has the legs down a narrow back, Mount_Wide out over a broad one, and the game blends the
two by the animal's width. Mount_Bob only lifts the hips, BOB studs up and down once a loop, over
either of them: its weight is how far this animal's back goes, and it runs in time with its gait
(client Riding.luau). All three play at once.
"""

import math
import os
import sys

import bull_rig as bull
import chase_r15 as rig
from chase_r15 import EASE_LINEAR, EASE_SMOOTH, Clip, K, P

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Mount.luau")
BOB = 4.0  # Shared/Riding.luau has it too

LEGS = {  # (ankle, knee) on the right, x mirrored on the left
    "Sit": ((1.12, 0.6, -0.3), (1.12, 1.5, -0.78)),
    "Wide": ((2.05, 1.05, -0.45), (1.32, 1.85, -0.5)),
}


def seat(legs, breath=0.0):
    p = P(lt=(-5, 0, 0, 0, 0.02, 0), ut=(-5 + 1.6 * breath, 0, 0), hd=(6 - 1.2 * breath, 0, 0),
          lua=(55, 0, 6), lla=(35, 0, 0), rua=(55, 0, -6), rla=(35, 0, 0),
          lul=(55, 0, -40), lll=(-60, 0, 0), rul=(55, 0, 40), rll=(-60, 0, 0), lf=(10, 0, 0), rf=(10, 0, 0))
    ankle, knee = LEGS[legs]
    for s, side, x in (("L", "Left", -1), ("R", "Right", 1)):
        # Both hands forward on the mane, elbows a little out.
        hand = (x * 0.42, 2.72 + 0.03 * breath, -1.18)
        p = bull.solve(p, bull.ARM[s], (side + "Hand", (0, -0.05, 0)), hand, (x * 1.62, 2.75, -0.35))
        p = bull.solve(p, bull.LEG[s], (side + "Foot", (0, 0, 0)), (x * ankle[0],) + ankle[1:], (x * knee[0],) + knee[1:],
                       limits=(-150, -3))
    return p


def clip_seat(name, legs, note):
    return Clip(name, [K(0, seat(legs)), K(1.2, seat(legs, 1.0), EASE_SMOOTH), K(2.4, seat(legs))], loop=True, floor=False, note=note)


def clip_bob(n=16):
    keys = [K(i / n, P(lt=(-5, 0, 0, 0, BOB * math.sin(2 * math.pi * i / n), 0)), EASE_LINEAR) for i in range(n + 1)]
    return Clip("Mount_Bob", keys, loop=True, priority="Action2", joints=["LowerTorso"], floor=False,
                note="The hips, up and down with the animal's back.")


def build():
    return [clip_seat("Mount_Sit", "Sit", "Riding a narrow back, both hands on the mane."),
            clip_seat("Mount_Wide", "Wide", "Riding a broad back, legs out over its sides."),
            clip_bob()]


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
