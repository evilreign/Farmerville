"""Joints and clips of the Path Crate. Run decor_rig.py, not this file."""
import math

from decor_rig import SINK, CRATE, LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, clip, sway, turn

DEPTH = 0.55                                # studs the paths reach into the ground
SINK.update({n: DEPTH for n in ("path_dirt", "land_path_gravel", "land_gravel_yard", "land_path_cobble", "land_path_flagstone", "land_path_boardwalk", "path_brick",
                                "path_log", "path_mosaic", "path_brook", "path_cogs", "path_dragon")})
SCALES = ["PathScale%d%s" % (r, q) for r in range(8) for q in "AB"]
RIGS = {
    "crate_path": CRATE,
    "path_brook": dict(idle="Path_Brook_Idle", joints={"PathFish": TOP, "PathFishB": TOP, "PathPadA": TOP, "PathPadB": TOP}),
    "path_cogs": dict(idle="Path_Cogs_Idle", step=5, joints={"PathCogA": TOP, "PathCogB": TOP, "PathCogC": TOP}),
    "path_dragon": dict(idle="Path_Dragon_Idle", awake="Path_Dragon_Awake", joints={j: TOP for j in SCALES}),
}


def clips():
    s = 12
    clip("Path_Brook_Idle", {
        "PathFish": turn(s, 360, steps=8, wobble=lambda k: (0.12 * math.sin(math.tau * 2 * k), 0, 0)),
        "PathFishB": turn(s, -360, steps=8, wobble=lambda k: (0, 0, 0.12 * math.sin(math.tau * 2 * k))),
        "PathPadA": sway(s, (0, 7, 0, 0.03, 0.01, 0), 2), "PathPadB": sway(s, (0, 6, 0, 0, 0.01, 0.03), 3, -1),
    })
    s = 16
    clip("Path_Cogs_Idle", {"PathCogA": turn(s, 360, steps=16), "PathCogB": turn(s, -576, steps=16), "PathCogC": turn(s, -720, steps=16)})
    dragon()


def dragon():
    """The scales breathe. Every 18 seconds a wave of embers runs down the path; under somebody's feet they all bristle.
    When the wave comes is also in PathMoves.WAVE (src/shared)."""
    end, wave = 18, 12.0
    rise = lambda t: [(t, (0, 0, 0), SPEED_UP), (t + 0.28, (38, 0, 0), SLOW_DOWN), (t + 0.75, (9, 0, 0), SMOOTH), (t + 1.05, (18, 0, 0), SMOOTH), (t + 1.7, (0, 0, 0), SMOOTH)]
    joints = {}
    for i, j in enumerate(SCALES):
        row, half = i // 2, i % 2
        keys = [(0, (0, 0, 0), SMOOTH)]
        for b in range(3):                                         # three slow breaths
            t = 0.4 + b * 3.6 + row * 0.13 + half * 0.2
            keys += [(t, (0, 0, 0), SMOOTH), (t + 1.2, (6 + 2 * half, 0, 0), SMOOTH), (t + 2.6, (0, 0, 0), SMOOTH)]
        joints[j] = keys + rise(wave + row * 0.16 + half * 0.05) + [(end, (0, 0, 0), SMOOTH)]
    clip("Path_Dragon_Idle", joints, markers=[(wave + 0.3, "Burst Wave1"), (wave + 0.75, "Burst Wave2"), (wave + 1.2, "Burst Wave3")])
    # The same wave where a joined path runs against its scales, or across them (PathMoves.CLIPS): from the front to the back, and all
    # rows at once. Between two waves the picture of the path is there, so these don't breathe.
    for name, start in (("Path_Dragon_Back", lambda row: wave + (7 - row) * 0.16), ("Path_Dragon_Across", lambda row: wave + 3.5 * 0.16)):
        clip(name, {j: [(0, (0, 0, 0), SMOOTH)] + rise(start(i // 2) + i % 2 * 0.05) + [(end, (0, 0, 0), SMOOTH)] for i, j in enumerate(SCALES)})
    s = 1.8
    clip("Path_Dragon_Awake", {j: [(s * k / 4, (17 + 13 * math.sin(math.tau * (k / 4 - (i // 2) / 8) + (i % 2) * 0.7), 0, 0), SMOOTH) for k in range(5)]
                               for i, j in enumerate(SCALES)}, priority=1)
