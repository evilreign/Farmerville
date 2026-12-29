"""Joints and clip of the Dino Footprint Stepping Stones (docs/CRATES.md). Run decor_rig.py, not this file."""
from decor_rig import LINEAR, SINK as SUNKEN, TOP, clip

ITEM, CLIP = "land_dino_stones", "Dino_Stones_Idle"
DINOS = ["rex", "longneck", "duckbill", "anky", "raptor"]
SPOTS = [(-1.75, -1.98), (1.75, 1.98)]      # Blender's x, y of the left and the right foot; the tile is 8 x 8 and they walk to +y
LAVA_LOW, LAVA_FULL = 0.08, 0.522           # heights of the lava over the ground: hidden in the stone, and over all but its rim
LATER = 0.7                                 # seconds the right foot is behind the left

# Seconds of one footprint: it warms, lava rises, all is molten, lava sinks out of the next print, that cools. It is cold only in
# the time of the next one.
EACH, WARM, RISE, FULL, SINK, COOL, SUNK, COLD = 18.0, 6.0, 7.6, 12.0, 13.0, 14.6, 17.2, 20.6

# How a hot stone looks: how strongly its picture shines, in which colour, and what its own colour is multiplied by.
STRENGTH = 11.0
TINT = (1.0, 0.27, 0.03)
HOT = (1.0, 0.50, 0.26)
FEET = "LR"

stone = lambda n, foot: "Stone%s%s" % (DINOS[n % len(DINOS)].capitalize(), foot)
screen = lambda c: tuple(round(1.055 * v ** (1 / 2.4) - 0.055, 2) for v in c)      # Blender counts light, a Color3 what the eye sees
SUNKEN[ITEM] = 0.2

RIGS = {
    ITEM: dict(
        idle=CLIP,
        clock=True,
        joints={"Lava" + f: TOP for f in FEET},
        hides=[stone(n, f) for n in range(1, len(DINOS)) for f in FEET],
        heats=dict({stone(n, f): dict(cold=0, hot=STRENGTH, up=FULL - 0.6 - WARM, down=COLD - COOL, tint=screen(TINT), color=screen(HOT)) for n in range(len(DINOS)) for f in FEET},
                   **{"Lava" + f: dict(cold=0.17, hot=0.7, up=1.5, down=SUNK - SINK, tint=(1, 1, 1), color=(1, 1, 1)) for f in FEET}),
    ),
}


def clips():
    ease = lambda t: t * t * (3 - 2 * t)
    end = EACH * len(DINOS)
    joints, marks = {}, []
    for i, foot in enumerate(FEET):
        # The lava turns slowly all the time, twice round in a loop, so its height has keys on the way too.
        way = -1 if i == 0 else 1
        keys = [(0, 0)]
        for n in range(len(DINOS)):
            t0 = n * EACH + i * LATER
            steps = 6
            keys += [(t0 + RISE + (FULL - RISE) * k / steps, ease(k / steps)) for k in range(steps + 1)]
            keys += [(t0 + SINK + (SUNK - SINK) * k / steps, 1 - ease(k / steps)) for k in range(steps + 1)]
            now, then = stone(n, foot), stone(n + 1, foot)
            marks += [(t0 + WARM, "Heat " + now), (t0 + WARM, "Heat " + then), (t0 + RISE - 1.5, "Heat Lava" + foot),
                      # all is under the lava: the stone is changed for the next one
                      (t0 + (FULL + SINK) / 2, "Show " + then), (t0 + (FULL + SINK) / 2, "Hide " + now),
                      (t0 + SINK, "Cool Lava" + foot), (t0 + COOL, "Cool " + now), (t0 + COOL, "Cool " + then)]
        keys.append((end, 0))
        joints["Lava" + foot] = [(round(t, 3), (0, way * 720 * t / end, 0, 0, (LAVA_FULL - LAVA_LOW) * up, 0), LINEAR) for t, up in keys]
    clip(CLIP, joints, markers=sorted((round(t, 3), m) for t, m in marks))
