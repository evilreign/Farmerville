"""Joints and clips of the storm cage, the crystal lamp, the aurora beacon and the Lights Crate. Run decor_rig.py, not this file."""
import math

from decor_rig import CRATE, LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, beats, clip

RIGS = {
    "deco_storm_cage": dict(idle="Storm_Cage_Idle", joints={j: TOP for j in ("StormCloud", "StormSkirt", "StormNeedle", "StormVane", "StormLock", "StormRainbow", "StormTreeA", "StormTreeB")},
                            welds={"StormVeins": "StormCloud"}, hides=["StormVeins", "StormBolt1", "StormBolt2", "StormBolt3", "StormBig", "StormOrbs"]),
    "deco_crystal_lamp": dict(idle="Crystal_Lamp_Idle", joints={"GlassLampCrystal": TOP, "LampShards": TOP, "LampHalo": TOP}, welds={"LampCore": "GlassLampCrystal", "LampEdges": "GlassLampCrystal"}),
    "deco_aurora_beacon": dict(idle="Aurora_Beacon_Idle", joints={j: TOP for j in ("AuroraHeart", "AuroraRingA", "AuroraRingB", "AuroraRingC", "AuroraStones", "VeilAuroraA", "VeilAuroraC")},
                               welds={"AuroraGlow": "AuroraHeart", "AuroraSigns": "AuroraStones", "VeilAuroraB": "VeilAuroraA", "VeilAuroraD": "VeilAuroraC"}),
    "crate_lighting": dict(CRATE, welds=dict(CRATE["welds"], CrateBulbs="CrateLid")),
}


def bell(t, at, before, after):
    """0 far from `at`, 1 at it, with soft sides."""
    x = (t - at) / (before if t < at else after)
    return 0.5 + 0.5 * math.cos(math.pi * x) if abs(x) < 1 else 0.0


def spin(end, step, turns, calm, fast=0.0, at=0.0, before=1.0, after=1.0, lift=None):
    """Keys of something that turns `turns` times in `end` seconds, `fast` times quicker round `at`. lift(t) is its (x, y, z) and tilt
    is left alone. No two keys are more than 90 degrees apart, so a clip can't take the short way round."""
    n = round(end / step)
    speed = [calm + fast * bell(i * step / 4, at, before, after) for i in range(4 * n + 1)]
    way = [0.0]
    for a, b in zip(speed, speed[1:]):
        way.append(way[-1] + (a + b) / 2)
    out = []
    for i in range(n + 1):
        deg = 360 * turns * way[4 * i] / way[-1]
        out.append((i * step, (0, deg, 0) + tuple(lift(i * step) if lift else (0, 0, 0)), LINEAR))
    if any(abs(q[1][1] - p[1][1]) > 90 for p, q in zip(out, out[1:])):
        return spin(end, step / 2, turns, calm, fast, at, before, after, lift)
    return out


def clips():
    storm()
    lamp()
    aurora()


def storm():
    """Weather that comes and goes in 28 seconds: a few small bolts, a storm that winds itself up with the gauge climbing into
    the red, one big bolt into the barn's lightning rod, and then a rainbow."""
    end, big = 28, 18.4
    fury = lambda t: bell(t, big, 6.5, 2.2)
    wave = lambda t, n, a: a * math.sin(math.tau * n * t / end)
    # the cloud rises as it gathers, and drops when it lets go
    lift = lambda t: (0, wave(t, 4, 0.1) + 0.28 * bell(t, big - 0.5, 5, 0.9) - 0.22 * bell(t, big + 0.5, 0.5, 1.8), 0)
    low = lambda t: (0, wave(t, 5, 0.08) + 0.2 * fury(t), 0)
    needle = [(0, (0, 0, 0)), (2.5, (0, 0, 14)), (4, (0, 0, 6)), (5.6, (0, 0, 22)), (7.4, (0, 0, 8)), (9, (0, 0, 18)), (11.5, (0, 0, 12)), (13, (0, 0, 48)), (13.6, (0, 0, 40)), (15, (0, 0, 84)), (15.5, (0, 0, 76)),
              (16.8, (0, 0, 118))] + [(17 + 0.2 * i, (0, 0, 126 if i % 2 else 116)) for i in range(7)] + [(big + 0.15, (0, 0, 134)), (big + 1.4, (0, 0, 60)), (big + 2.0, (0, 0, 68)), (big + 3.6, (0, 0, -6)), (big + 4.4, (0, 0, 2))]
    lock = [(12, (0, 0, 0))]                                       # rattles as the storm gets angry
    t = 12.4
    while t < big:
        k = 3 + 9 * (t - 12) / 6.4
        lock += [(round(t, 2), (0, 0, k)), (round(t + 0.24, 2), (0, 0, -k))]
        t += 0.48
    lock = [x for x in lock if x[0] < big - 0.05]
    lock += [(big + 0.12, (-26, 0, 8), SLOW_DOWN), (big + 0.4, (6, 0, -10)), (big + 0.8, (0, 0, 8)), (big + 1.3, (0, 0, -5)), (big + 1.9, (0, 0, 2)), (big + 2.5, (0, 0, 0))]

    def tree(lag, first):
        out, i = [], 0
        t = 0.0
        while t < end - 0.8:
            k = 2 + 9 * fury(t)
            out.append((round(t, 2), (0, 0, 0) if t == 0 else ((k if i % 2 else -k) * 0.5 * first, 0, (k if i % 2 else -k * 0.4) * first + 5 * fury(t))))
            t += (1.4 - 0.8 * fury(t)) if i else lag
            i += 1
        return beats(end, *out)

    up = big + 1.5
    rainbow = beats(end, (up, (0, 0, 0), SPEED_UP), (up + 0.75, (0, 0, 90), SLOW_DOWN), (up + 1.6, (0, 0, 180), SMOOTH), (up + 2.0, (0, 0, 176), SMOOTH), (up + 2.4, (0, 0, 180), SMOOTH),
                    (up + 5.6, (0, 0, 180), SPEED_UP), (up + 6.5, (0, 0, 270), SLOW_DOWN), (up + 7.3, (0, 0, 360), SMOOTH), (end, (0, 0, 360), SMOOTH))
    clip("Storm_Cage_Idle", {
        "StormCloud": spin(end, 0.5, 3, 1, 5, big, 6, 2.4, lift),
        "StormSkirt": spin(end, 0.5, -4, 1, 4, big, 6, 2.4, low),
        "StormVane": spin(end, 0.25, 5, 1, 9, big, 6, 3),
        "StormNeedle": beats(end, *needle), "StormLock": beats(end, *lock), "StormRainbow": rainbow, "StormTreeA": tree(0.7, 1), "StormTreeB": tree(1.1, -1),
    }, markers=[(2.4, "Glow StormBolt1"), (5.5, "Glow StormBolt3"), (8.2, "Glow StormVeins"), (10.6, "Glow StormBolt2"), (13.2, "Glow StormVeins"), (14.8, "Glow StormBolt3"), (16.0, "Glow StormVeins"),
                (17.2, "Glow StormOrbs"), (big, "Glow StormBig"), (big + 0.05, "Burst Strike"), (big + 1.25, "Glow StormVeins"), (up + 1.5, "Burst Rainbow")])


def lamp():
    """The crystal hangs and turns, its splinters going round the other way. Halfway it whirls round once and scatters sparks."""
    end, at = 16, 9.0
    wave = lambda n, a, b=0.0: lambda t: (0, a * math.sin(math.tau * (n * t / end + b)), 0)
    n = 16
    halo = [(end * i / n, (12 * math.cos(math.tau * i / n), 0, 12 * math.sin(math.tau * i / n)), SMOOTH if i in (0, n) else LINEAR) for i in range(n + 1)]
    clip("Crystal_Lamp_Idle", {
        "GlassLampCrystal": spin(end, 0.5, 2, 1, 6, at, 1.6, 2.2, lambda t: (0, 0.16 * math.sin(math.tau * 4 * t / end) + 0.12 * bell(t, at, 1.6, 2.2), 0)),
        "LampShards": spin(end, 0.5, -3, 1, 4, at, 1.6, 2.6, wave(4, 0.12, 0.3)), "LampHalo": halo,
    }, markers=[(at, "Burst Shine")])


def aurora():
    """The star turns in its rings and the northern lights drift round the spire. Then the rings race, the star climbs and
    lets go of a shower of green and violet light."""
    end, at = 24, 15.0
    wave = lambda n, a, b=0.0: lambda t: (0, a * math.sin(math.tau * (n * t / end + b)), 0)
    n = 24
    ring = [(end * i / n, (24 * math.cos(math.tau * 2 * i / n), 0, 24 * math.sin(math.tau * 2 * i / n)), LINEAR) for i in range(n + 1)]
    clip("Aurora_Beacon_Idle", {
        "AuroraHeart": spin(end, 0.5, 4, 1, 6, at, 3, 3, lambda t: (0, 0.15 * math.sin(math.tau * 5 * t / end) + 0.35 * bell(t, at, 2.5, 3), 0)),
        "AuroraRingA": ring, "AuroraRingB": spin(end, 0.5, 4, 1, 5, at, 3.5, 3.5), "AuroraRingC": spin(end, 0.5, -5, 1, 5, at, 3.5, 3.5),
        "AuroraStones": spin(end, 0.5, -1, 1, 3, at, 3, 4, wave(4, 0.2)), "VeilAuroraA": spin(end, 1, 1, 1, 1.5, at, 5, 5, wave(3, 0.3)), "VeilAuroraC": spin(end, 1, -1, 1, 1.0, at, 5, 5, wave(2, 0.3, 0.4)),
    }, markers=[(at, "Burst Flare")])
