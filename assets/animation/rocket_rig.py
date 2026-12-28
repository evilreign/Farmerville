#!/usr/bin/env python3
"""The rocket's launch and the roof doors over it (World 2).

    python3 assets/animation/rocket_rig.py

Writes src/shared/Clips/Rocket.luau as data; Shared.Chase.ClipBuilder makes KeyframeSequences of it. No packages needed.
Both clips are 30 s long and start together, so all times are on the one clock below.

Joints: RocketBody at the base of the rocket (+Y up, +Z front); on it RocketHatchL/R (turn on their outer edge, open at
-90 / +90) and RocketFlameA/B/C (kept inside the hull, y slides them down out of it). RocketDoor1..8: the leaves of the
roof, hinged at the wall, 0 = shut, -88 = hanging open.
A pose = (rx, ry, rz, x, y, z) in degrees and studs. Most of it is sampled every STEP seconds with straight lines between,
because easing styles can't follow a curve that long. A joint has keys only while it moves.
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "src", "shared", "Clips", "Rocket.luau")

HATCH_OPEN, HATCH_SHUT, IGNITE, FULL, LIFTOFF, GONE, BACK, LANDED = 0.2, 3.2, 4.5, 8.5, 11.5, 17.0, 19.0, 25.5
DOORS_OPEN, DOORS_WIDE, DOORS_SHUT, END = 5.0, 11.0, 26.0, 30.0
STEP = 0.1
TOP = 160.0                     # studs up, in the dark
FOOT = 10.0                     # studs from the axis to the tips of the fins it stands on
LINEAR = (0, 0)                 # Enum.PoseEasingStyle, PoseEasingDirection
ACTION = 2                      # Enum.AnimationPriority
REST = (0, 0, 0, 0, 0, 0)

BODY = "RocketBody"
FLAMES = {
    # length: how far down in flight; turns: whole turns from ignition until it is back in, so that it ends as it began
    "RocketFlameA": dict(length=14.5, start=3.0, full=7.0, turns=11, tilt=1.2, flicker=0.34, beat=(2.3, 3.7), phase=0.0),
    "RocketFlameB": dict(length=10.0, start=2.4, full=5.2, turns=-14, tilt=1.6, flicker=0.28, beat=(2.9, 4.1), phase=2.1),
    "RocketFlameC": dict(length=6.5, start=1.8, full=3.6, turns=19, tilt=2.0, flicker=0.2, beat=(3.3, 4.3), phase=4.0),
}
FLAMES_IN = 26.0
DOORS = ["RocketDoor%d" % i for i in range(1, 9)]


def ramp(t, a, b):
    """0 before a, 1 after b, smooth between."""
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * u * (u * (6 * u - 15) + 10)


def path(t, *points):
    """A smooth way through (time, value) points, level at each of them."""
    v = points[0][1]
    for (a, p), (b, q) in zip(points, points[1:]):
        if t >= a:
            v = p + (q - p) * ramp(t, a, b)
    return v


def wave(t, *parts):
    """Slow waves that never line up, between -1 and 1. parts: (times a second, phase, share)."""
    return sum(k * math.sin(math.tau * f * t + p) for f, p, k in parts) / sum(k for _, _, k in parts)


def grid(a, b, step=STEP):
    n = round((b - a) / step)
    return [round(a + (b - a) * i / n, 3) for i in range(n + 1)]


# ---------------------------------------------------------------------------
# Up and down
# ---------------------------------------------------------------------------
def table(speed, seconds, n=6000):
    """Adds up a speed curve: a function of the time since its start."""
    d, h, out = seconds / n, 0.0, [0.0]
    for i in range(n):
        h += speed((i + 0.5) * d) * d
        out.append(h)
    return lambda t: out[min(n, max(0, round(t / d)))]


def climb_speed(brake):
    """12.6 studs/s faster every second (6.3 t^2), which itself comes on over 0.6 s. Up in the dark it brakes, to stop at TOP."""
    last = GONE - LIFTOFF

    def speed(t):
        v = 12.6 * (t * t / 1.2 if t < 0.6 else t - 0.3)
        return v * (1 - ramp(t, last - brake, last))
    return speed


def make_climb():
    lo, hi = 0.05, 2.0
    for _ in range(40):                                        # the brake that makes it stop at TOP, no higher
        mid = (lo + hi) / 2
        if table(climb_speed(mid), GONE - LIFTOFF, 2000)(GONE) > TOP:
            lo = mid
        else:
            hi = mid
    up = table(climb_speed(hi), GONE - LIFTOFF)
    return lambda t: TOP * up(t) / up(GONE)


def make_fall():
    last = LANDED - BACK
    down = table(lambda t: ramp(t, 0, 1.3) * ((1 - t / last) ** 1.35 + 0.006), last)
    return lambda t: TOP * (1 - down(t) / down(last))


climb, fall = make_climb(), make_fall()


def height(t):
    if t <= LIFTOFF:
        return 0.0
    if t < BACK:
        return climb(t - LIFTOFF)
    if t < LANDED:
        return fall(t - BACK)
    return path(t, (LANDED, 0), (LANDED + 0.2, -0.05), (LANDED + 0.55, 0.012), (LANDED + 0.9, 0))    # sinks into its legs


def body(t):
    # Shudder: small when the fire starts, all of it at FULL, half of it in the air, none of it standing.
    shake = path(t, (IGNITE, 0), (IGNITE + 0.5, 0.25), (FULL, 1), (LIFTOFF, 1), (LIFTOFF + 1.5, 0.45), (GONE, 0.15), (GONE + 0.8, 0),
                 (BACK, 0), (BACK + 1.5, 0.35), (LANDED - 1.2, 0.35), (LANDED, 0))
    x = 0.1 * shake * wave(t, (0.9, 0.0, 1), (1.7, 1.3, 0.8), (2.6, 4.0, 0.45))
    z = 0.1 * shake * wave(t, (1.1, 2.2, 1), (1.9, 0.4, 0.8), (2.4, 5.1, 0.45))
    rx = 0.24 * shake * wave(t, (1.0, 1.1, 1), (1.8, 3.0, 0.7), (2.5, 0.2, 0.4))
    rz = 0.24 * shake * wave(t, (0.8, 4.4, 1), (1.6, 0.8, 0.7), (2.7, 2.0, 0.4))
    y = FOOT * math.radians(math.hypot(rx, rz))                # it rocks on the tips of its fins, never through the floor
    y += path(t, (LIFTOFF - 0.65, 0), (LIFTOFF - 0.12, -0.05), (LIFTOFF + 0.2, 0))      # the squat before the jump
    # In the air: a slow roll there and back, and a little wandering
    air = ramp(t, LIFTOFF + 0.4, LIFTOFF + 2.5) * (1 - ramp(t, GONE - 1, GONE + 1)) + ramp(t, BACK, BACK + 2) * (1 - ramp(t, LANDED - 2.5, LANDED - 0.3))
    x += 0.14 * air * math.sin(math.tau * 0.31 * (t - LIFTOFF))
    z += 0.11 * air * math.sin(math.tau * 0.23 * (t - LIFTOFF) + 1)
    ry = path(t, (LIFTOFF + 0.3, 0), (GONE, 5.5), (BACK, 5.5), (LANDED - 0.6, 0))
    # the hatch falls shut
    z += path(t, (3.9, 0), (4, -0.015), (4.2, 0))
    return (rx, ry, rz, x, height(t) + y, z)


def flame(t, f):
    if t <= IGNITE or t >= FLAMES_IN:
        return REST
    n = f["length"]
    down = path(t, (IGNITE, 0), (IGNITE + 0.1, f["start"]), (IGNITE + 0.6, f["start"]), (FULL, f["full"]), (LIFTOFF, f["full"] * 1.06), (LIFTOFF + 1.6, n), (GONE, n),
                (BACK, n * 0.5), (LANDED - 0.6, n * 0.46), (LANDED, n * 0.3), (FLAMES_IN, 0))
    alive = path(t, (IGNITE, 0.45), (FULL, 1), (GONE, 1), (BACK, 0.6), (LANDED - 0.5, 0.6), (FLAMES_IN, 0))
    a, b = f["beat"]
    down += f["flicker"] * alive * wave(t, (a, f["phase"], 1), (b, f["phase"] * 2 + 1, 0.9)) * 1.25
    spin = 360 * f["turns"] * (t - IGNITE) / (FLAMES_IN - IGNITE)
    spin = (spin + 180) % 360 - 180
    rx = f["tilt"] * alive * wave(t, (0.7, f["phase"], 1), (1.3, 1, 0.6))
    rz = f["tilt"] * alive * wave(t, (0.6, f["phase"] + 2, 1), (1.2, 3, 0.6))
    return (rx, spin, rz, 0, -down, 0)


def hatch(t):
    """How far a leaf stands open, in degrees."""
    if t < HATCH_SHUT:
        u = min(1, max(0, (t - HATCH_OPEN - 0.15) / 0.75))
        o = path(t, (HATCH_OPEN, 0), (HATCH_OPEN + 0.1, 3))                 # the catch lets go
        o += 89 * u * u * (6 - 8 * u + 3 * u * u)                           # a push, then its weight carries it
        return o + path(t, (HATCH_OPEN + 0.85, 0), (HATCH_OPEN + 1.05, -2))
    u = min(1, (t - HATCH_SHUT) / 0.75)
    o = 90 * (1 - 0.75 * u * u * (3 - 2 * u) - 0.25 * u * u * u)            # still moving a little when it meets the hull
    return o + path(t, (HATCH_SHUT + 0.75, 0), (HATCH_SHUT + 0.83, 1.3), (HATCH_SHUT + 0.95, 0))


def launch():
    def leaf(side, late):
        """side: which way it opens. The second leaf goes a moment after the first: two hands, not one machine."""
        times = grid(HATCH_OPEN, 1.35, 0.05) + grid(HATCH_SHUT, 4.2, 0.05)
        return [(t, (0, side * hatch(t - late), 0, 0, 0, 0), LINEAR) for t in times]

    joints = {BODY: [], "RocketHatchL": leaf(-1, 0), "RocketHatchR": leaf(1, 0.05)}
    fire = grid(IGNITE, FLAMES_IN)                             # it shoots out in the first of these steps
    for name, f in FLAMES.items():
        joints[name] = [(t, flame(t, f), LINEAR) for t in fire]
    times = set(fire) | set(grid(LIFTOFF, LIFTOFF + 0.6, 0.05)) | set(grid(GONE - 0.6, GONE, 0.05)) | set(grid(FLAMES_IN, LANDED + 1))
    times |= {round(t, 3) for keys in joints.values() for t, _, _ in keys}     # a key of a flame or leaf needs the body's too
    joints[BODY] = [(t, body(t), LINEAR) for t in sorted(times)]
    for keys in joints.values():
        if keys[0][0] > 0:
            keys.insert(0, (0, REST, LINEAR))
        if keys[-1][0] < END:
            keys.append((END, REST, LINEAR))
    return joints, [(HATCH_OPEN, "HatchOpen"), (HATCH_SHUT, "HatchShut"), (IGNITE, "Ignite"), (FULL, "Full"), (LIFTOFF, "Liftoff"), (GONE, "Gone"), (BACK, "Back"), (LANDED, "Landed")]


def door(t, i):
    """How far leaf i (0..7) hangs down, in degrees below shut."""
    late = min(i, 8 - i)                                       # 0..4: it opens round from the first leaf both ways
    a = late * 0.14
    if t < DOORS_SHUT:
        o = path(t, (DOORS_OPEN + a / 2, 0), (DOORS_OPEN + a / 2 + 0.16, 1.7), (DOORS_OPEN + a / 2 + 0.32, 1.5))     # the bolt lets go
        u = min(1, max(0, (t - 5.65 - a) / 4.55))
        o += 87.7 * u * u * (3 - 2 * u)                        # heavy: slow off, slow on
        o += path(t, (10.2 + a, 0), (10.6 + a, -1.5), (11.1 + a, -1.2))
        # the rocket goes by: its wind pushes the leaves towards the wall, and they shiver there
        push = ramp(t, 13.1, 13.9) * (1 - ramp(t, 15.3, 16.6))
        return o + push * (0.95 + 0.85 * math.sin(math.tau * 0.85 * (t - 13.1) - late * 0.5))
    u = min(1, max(0, (t - DOORS_SHUT - late * 0.08) / (END - DOORS_SHUT - 0.32)))
    return 88 * (1 - u * u * (6 - 8 * u + 3 * u * u))          # quickest after a third of the way; the last bit is slow


def doors():
    times = [0] + grid(DOORS_OPEN, 11.8) + grid(13.1, 16.6) + grid(DOORS_SHUT, END)
    return ({name: [(t, (-door(t, i), 0, 0, 0, 0, 0), LINEAR) for t in times] for i, name in enumerate(DOORS)},
            [(DOORS_OPEN, "DoorsOpen"), (DOORS_WIDE, "DoorsWide"), (DOORS_SHUT, "DoorsShut")])


# ---------------------------------------------------------------------------
def num(v):
    v = round(v, 3)
    return "0" if v == 0 else ("%d" % v if v == int(v) else repr(v))


def main():
    L = ["--!strict", "-- GENERATED by assets/animation/rocket_rig.py -- do not edit by hand.",
         "-- The rocket's launch and the roof doors over it as data. Shared.Chase.ClipBuilder builds the", "-- KeyframeSequences from it.",
         "-- pose = { rx, ry, rz (degrees), tx, ty, tz (studs), easingStyle, easingDirection, weight }",
         "-- (Enum.PoseEasingStyle / PoseEasingDirection values; rotation is CFrame.Angles order)", "return {", "\tparents = {"]
    w = L.append
    w('\t\t%s = "HumanoidRootPart",' % BODY)
    for j in ["RocketHatchL", "RocketHatchR", *FLAMES]:
        w('\t\t%s = "%s",' % (j, BODY))
    for j in DOORS:
        w('\t\t%s = "HumanoidRootPart",' % j)
    w("\t},")
    w("\tclips = {")
    for name, (joints, markers) in {"Rocket_Launch": launch(), "Rocket_Doors": doors()}.items():
        at = {}
        for j, keys in joints.items():
            assert all(a[0] < b[0] for a, b in zip(keys, keys[1:])), (name, j)
            for t, pose, ease in keys:
                at.setdefault(round(t, 3), []).append((j, pose, ease))
        assert all(t in at for t, _ in markers), name
        w("\t\t%s = {" % name)
        w("\t\t\tloop = false,")
        w("\t\t\tpriority = %d," % ACTION)
        w("\t\t\tkeys = {")
        for t in sorted(at):
            w("\t\t\t\t{ t = %s, markers = { %s }, poses = {" % (num(t), ", ".join('"%s"' % m for when, m in markers if when == t)))
            for j, pose, ease in at[t]:
                w("\t\t\t\t\t%s = { %s, %d, %d, 1 }," % ((j, ", ".join(num(v) for v in pose)) + ease))
            w("\t\t\t\t} },")
        w("\t\t\t},")
        w("\t\t},")
    w("\t},")
    w("}")
    open(OUT, "w", newline="\n").write("\n".join(L) + "\n")
    print("%d lines" % len(L))


if __name__ == "__main__":
    main()
