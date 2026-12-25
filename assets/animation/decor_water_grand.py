"""Joints and clips of the Water Crate's grand pieces (models: assets/blender/water_grand.py). Run decor_rig.py, not this file."""
import math

from decor_rig import HOLD, LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, clip, sway, turn

PETALS = 8
PETAL = ["MoonwellPetal%d" % i for i in range(PETALS)]
MOTES = ("MoonwellMotesA", "MoonwellMotesB", "MoonwellMotesC")
STARS = ("MoonwellStarsA", "MoonwellStarsB", "MoonwellStarsC")
PADS = ("MoonwellPadA", "MoonwellPadB", "MoonwellPadC")

RIGS = {
    "deco_tiered_fountain": dict(idle="Fountain_Idle", joints={j: TOP for j in ("FountainLilyA", "FountainLilyB", "FountainLilyC")}),
    "deco_waterfall": dict(idle="Falls_Idle", joints={j: TOP for j in ("FallsStreamA", "FallsStreamB", "FallsFoam", "FallsLilyA", "FallsLilyB")}),
    "deco_moonwell": dict(idle="Moonwell_Idle", joints={j: TOP for j in ("MoonwellMoon", "MoonwellHeart") + MOTES + STARS + PADS + tuple(PETAL)},
                          welds={"MoonwellStarlet": "MoonwellMoon"}, hides=list(STARS)),
    "deco_water_wheel": dict(idle="Mill_Idle", joints={j: TOP for j in ("MillWheel", "MillCog", "MillPinion", "MillVane", "MillLantern", "MillFoam")},
                             welds={"MillLamp": "MillLantern"}),
}


def angles(axis, degrees):
    """A turn about any axis as the three angles of a pose (CFrame.Angles)."""
    n = math.sqrt(sum(v * v for v in axis))
    x, y, z = (v / n for v in axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    t = 1 - c
    m00, m01, m02, m12, m22 = t * x * x + c, t * x * y - s * z, t * x * z + s * y, t * y * z - s * x, t * z * z + c
    return tuple(math.degrees(v) for v in (math.atan2(-m12, m22), math.asin(max(-1.0, min(1.0, m02))), math.atan2(-m01, m00)))


def flow(seconds, times, move):
    """Slides by `move` and is back at once, `times` over: a pattern that repeats seems to run on for ever."""
    one = seconds / times
    out = []
    for i in range(times):
        out += [(round(i * one, 3), (0, 0, 0), LINEAR), (round((i + 1) * one - 0.002, 3), (0, 0, 0) + tuple(move), HOLD)]
    return out + [(seconds, (0, 0, 0), LINEAR)]


def down(top, foot, step):
    """`step` along a fall from top to foot, both (y, z) in Blender, in the game's axes."""
    dy, dz = foot[0] - top[0], foot[1] - top[1]
    n = math.hypot(dy, dz)
    return 0, step * dz / n, step * dy / n


def clips():
    s = 16
    clip("Fountain_Idle", {
        "FountainLilyA": sway(s, (0, 24, 0, 0.1, 0.012, 0.08), 1), "FountainLilyB": sway(s, (0, 18, 0, -0.08, 0.012, 0.1), 2, -1), "FountainLilyC": sway(s, (0, 28, 0, 0.1, 0.012, -0.04), 1, -1),
    })
    # the numbers of water_grand.py: FALL_A, FALL_B, FALLS_STEP
    s = 6
    clip("Falls_Idle", {
        "FallsStreamA": flow(s, 24, down((1.75, 11.3), (1.35, 7.62), 1.5)), "FallsStreamB": flow(s, 30, down((0.25, 7.2), (-0.35, 0.7), 1.3)),
        "FallsFoam": [(s * i / 12, (0, 4 * (-1) ** i, 0, 0.03 * (-1) ** (i // 2), 0.045 * (-1) ** i, 0), SMOOTH) for i in range(13)][:-1] + [(s, (0, 4, 0, 0.03, 0.045, 0), SMOOTH)],
        "FallsLilyA": sway(s, (1.5, 7, 1.5, 0.04, 0.015, 0), 1), "FallsLilyB": sway(s, (1.5, 6, -1.5, 0, 0.015, 0.05), 1, -1),
    })
    moonwell()
    s = 24                                                         # one turn of the wheel; the pinion has half the cog's teeth
    clip("Mill_Idle", {
        "MillWheel": turn(s, -360, 0), "MillCog": turn(s, -360, 0), "MillPinion": turn(s, 720, 0),
        "MillVane": [(0, (0, -14, 0), SMOOTH), (5, (0, 9, 0), SMOOTH), (7, (0, 4, 0), SMOOTH), (11, (0, 38, 0), SMOOTH), (13, (0, 30, 0), SMOOTH), (19, (0, -22, 0), SMOOTH), (s, (0, -14, 0), SMOOTH)],
        "MillLantern": sway(s, (5, 0, 3), 6),
        "MillFoam": sway(s, (0, 5, 0, 0.03, 0.05, 0.03), 12),
    })


def moonwell():
    """The moon turns over the pool all the time. Every 24 seconds the great lotus opens to it, three rings of stars light up one
    after another round the rising moon, and the flower closes again."""
    s, wake = 24, 13.0
    joints = {}
    lift = {0: -0.1, 3: 0.12, 6: -0.1, 9: 0.12, 12: -0.1, wake + 2: 0.1, wake + 4.4: 0.5, wake + 6.2: 0.5, 21.5: 0.05, s: -0.1}
    def height(t):                                                 # between the keys, eased
        ks = sorted(lift)
        a = max(k for k in ks if k <= t)
        b = min(k for k in ks if k >= t)
        if a == b:
            return lift[a]
        u = (t - a) / (b - a)
        return lift[a] + (lift[b] - lift[a]) * (3 * u * u - 2 * u ** 3)
    joints["MoonwellMoon"] = [(t, (0, 360 * t / s, 4 * math.sin(math.tau * 3 * t / s), 0, height(t), 0), LINEAR) for t in [0.75 * i for i in range(33)]]
    joints["MoonwellMotesA"] = turn(s, 360, steps=16, wobble=lambda u: (0, 0.16 * math.sin(math.tau * 2 * u), 0))
    joints["MoonwellMotesB"] = turn(s, -360, steps=16, wobble=lambda u: (0, 0.2 * math.sin(math.tau * 3 * u), 0))
    joints["MoonwellMotesC"] = turn(s, 720, steps=16, wobble=lambda u: (0, 0.14 * math.cos(math.tau * 2 * u), 0))
    for i, j in enumerate(STARS):                                  # hidden until they glow, turning slowly
        joints[j] = [(0, (0, -14, 0, 0, -0.2, 0), SMOOTH), (wake, (0, -14, 0, 0, -0.2, 0), LINEAR), (wake + 6, (0, 22, 0, 0, 0.25, 0), HOLD), (s, (0, -14, 0, 0, -0.2, 0), SMOOTH)]
    for i, j in enumerate(PETAL):
        a = math.tau * i / PETALS                                  # Blender's angle; it hinges on the line across it
        axis = (math.sin(a), 0, math.cos(a))
        shut, wide, late = angles(axis, -38), angles(axis, 18), 0.09 * i
        breath = angles(axis, -28)
        joints[j] = [(0, shut, SMOOTH), (4 + late, breath, SMOOTH), (8 + late, shut, SMOOTH), (wake - 1.4 + late, shut, SMOOTH), (wake + 1.4 + late, wide, SMOOTH), (wake + 6 + late, wide, SMOOTH), (wake + 9 + late, shut, SMOOTH), (s, shut, SMOOTH)]
    z = (0, 0, 0)
    joints["MoonwellHeart"] = [(0, z, SMOOTH), (wake, z, SMOOTH), (wake + 2.2, (0, 180, 0, 0, 0.45, 0), SMOOTH), (wake + 6, (0, 180, 0, 0, 0.4, 0), SMOOTH), (wake + 8.4, z, SMOOTH), (s, z, SMOOTH)]
    for i, j in enumerate(PADS):
        joints[j] = sway(s, (0, 16, 0, 0.07, 0.012, 0.06), 1 + i % 2, 1 if i % 2 else -1)
    clip("Moonwell_Idle", joints, markers=[(wake + 1.2, "Burst Pollen"), (wake + 2, "Glow MoonwellStarsA"), (wake + 3.3, "Glow MoonwellStarsB"), (wake + 4.6, "Glow MoonwellStarsC"), (wake + 4.7, "Burst Moonrise")])
