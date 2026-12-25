"""Joints and clips of the Garden Crate. Run decor_rig.py, not this file."""
import math

from decor_rig import CRATE, LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, beats, clip, sway, turn


def fly_joints(*names):
    out = {n: TOP for n in names}
    out.update({n + q: n for n in names for q in "LR"})
    return out


LEAVES = ["MapleLeaf" + c for c in "ABCDEF"]
SPIRITS = {"SpiritA": (-4.6, 3.4, -3.4), "SpiritB": (4.8, 5.2, -2.6), "SpiritC": (-3.2, 6.4, 4.4), "SpiritD": (3.0, 2.8, 4.4)}      # where blender/garden.py puts them
RIGS = {
    "crate_garden": CRATE,
    "deco_gnome": dict(idle="Garden_Gnome_Idle", joints={"GnomeHead": TOP, "GnomeArm": TOP}),
    "deco_birdhouse": dict(idle="Garden_Birdhouse_Idle", joints={"BirdhouseBird": TOP}),
    "land_flower_bed": dict(idle="Garden_Flowerbed_Idle", joints=fly_joints("FlyC")),
    "deco_rose_arch": dict(idle="Garden_Rosearch_Idle", joints=fly_joints("FlyA", "FlyB")),
    "deco_sundial": dict(idle="Garden_Sundial_Idle", joints={"SundialRingA": TOP, "SundialRingB": "SundialRingA"}),
    "deco_greenhouse": dict(idle="Garden_Greenhouse_Idle", joints={"VentL": TOP, "VentR": TOP, "GreenBasket": TOP}, welds={"GlassL": "VentL", "GlassR": "VentR"}),
    "land_shed": dict(idle="Garden_Shed_Idle", joints={"ShedVane": TOP}),
    "deco_golden_maple": dict(idle="Garden_Maple_Idle", joints=dict({"MapleSwing": TOP}, **{n: TOP for n in LEAVES}), hides=LEAVES),
    "deco_spirit_tree": dict(idle="Garden_Spirit_Idle", joints=dict({"SpiritLidL": TOP, "SpiritLidR": TOP, "SpiritMouth": TOP, "SpiritCrown": TOP}, **{n: TOP for n in SPIRITS}),
                             welds={"SpiritBuds": "SpiritCrown"}),
}


def about(axis, degrees):
    """A turn about any line, as the (rx, ry, rz) of CFrame.Angles."""
    x, y, z = axis
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    v = 1 - c
    return tuple(math.degrees(a) for a in (math.atan2(-(y * z * v - x * s), z * z * v + c), math.asin(max(-1, min(1, x * z * v + y * s))), math.atan2(-(x * y * v - z * s), x * x * v + c)))


def butterfly(joints, name, yaw, seconds, away, back, stops):
    """It sits and folds its wings slowly, flies a round through `stops` (from where it sat) and settles again."""
    n = 14
    P = [(0, 0, 0)] + list(stops) + [(0, 0, 0)]
    def at(t):
        x = min(t, 0.99999) * (len(P) - 1)
        i, f = int(x), x - int(x)
        q = [P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]]
        return [0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - 3 * c + d - a) * f ** 3) for a, b, c, d in zip(*q)]
    keys = [(0, (0, 0, 0), SMOOTH)]
    if away > 0:
        keys.append((away, (0, 0, 0), SPEED_UP))
    for i in range(1, n):
        p, q = at(i / n - 0.02), at(i / n + 0.02)
        ry = math.degrees(math.atan2(-(q[0] - p[0]), -(q[2] - p[2]))) - yaw
        x, y, z = at(i / n)
        keys.append((away + (back - away) * i / n, (0, ry, 0, x, y + 0.12 * (-1) ** i, z), LINEAR))
    keys += [(back, (0, 0, 0), SMOOTH), (seconds, (0, 0, 0), SMOOTH)]
    joints[name] = keys
    axis = (math.sin(math.radians(yaw)), 0, math.cos(math.radians(yaw)))
    lift, t = [(0, 25)], 0.0
    while t < seconds - 0.05:
        flying = away - 0.1 <= t < back
        step = 0.13 if flying else 0.7
        t = min(t + step, seconds)
        lift.append((t, (72 if len(lift) % 2 else -28) if flying else (78 if len(lift) % 2 else 12)))
    lift[-1] = (seconds, 25)
    for side, q in (("L", -1), ("R", 1)):
        joints[name + side] = [(t, about(axis, -q * a), SMOOTH) for t, a in lift]


def clips():
    s = 12
    wave = [(6.0, (0, 0, 0)), (6.5, (0, 0, 128)), (6.8, (0, 0, 152)), (7.1, (0, 0, 112)), (7.4, (0, 0, 152)), (7.7, (0, 0, 112)), (8.0, (0, 0, 146)), (8.3, (0, 0, 128)), (8.9, (0, 0, 0))]
    clip("Garden_Gnome_Idle", {
        "GnomeArm": beats(s, *wave),
        "GnomeHead": beats(s, (1.2, (0, 0, 0)), (1.8, (0, 28, 0)), (2.9, (0, 28, 4)), (3.6, (0, -24, 0)), (4.7, (0, -24, -4)), (5.4, (0, 0, 0)), (6.5, (-6, 0, 9)), (7.4, (-6, 0, -6)), (8.3, (-4, 0, 7)), (9.1, (0, 0, 0)), (10.0, (9, 0, 0)), (10.6, (0, 0, 0))),
    })
    s, home = 11, (0, 0, 0, 0, 0, 0.95)
    clip("Garden_Birdhouse_Idle", {"BirdhouseBird": beats(
        s, (0.9, (0, 0, 0)), (1.1, (0, 32, 0)), (1.9, (0, 32, 0)), (2.1, (0, -30, 0)), (2.9, (0, -30, 0)), (3.1, (0, 0, 0)), (3.3, (-12, 0, 0, 0, 0.05, 0)), (3.5, (8, 0, 0)), (3.7, (-12, 0, 0, 0, 0.05, 0)), (3.9, (0, 0, 0)),
        (5.0, (0, 0, 0), SPEED_UP), (5.25, home), (8.2, home), (8.5, (0, 0, 0, 0, 0, 0.45)), (9.3, (0, 0, 0, 0, 0, 0.45), SPEED_UP), (9.5, (-6, 0, 0)))})
    joints = {}
    butterfly(joints, "FlyC", 25, 14, 4, 11.5, [(1.0, 1.0, -0.8), (3.2, 1.3, -0.6), (4.2, 0.6, 0.6), (2.4, 1.4, 1.2), (0.6, 0.9, 0.7)])
    clip("Garden_Flowerbed_Idle", joints)
    joints = {}
    butterfly(joints, "FlyA", 200, 16, 5, 13.5, [(-0.8, 1.0, -1.2), (1.4, 0.8, -1.8), (4.2, -0.6, -1.4), (3.4, -2.2, -1.6), (0.6, -1.0, -1.7)])
    butterfly(joints, "FlyB", 150, 16, 1.5, 9, [(0.8, 0.7, -1.3), (-1.2, -1.2, -1.9), (-3.6, -2.4, -1.5), (-4.6, 0.4, -1.3), (-2.0, 1.4, -1.4)])
    clip("Garden_Rosearch_Idle", joints)
    s = 24
    clip("Garden_Sundial_Idle", {"SundialRingA": turn(s, 360), "SundialRingB": turn(s, -720, axis=0, steps=12)})
    s = 16
    clip("Garden_Greenhouse_Idle", {
        "VentL": beats(s, (1, (0, 0, 0)), (4, (24, 0, 0)), (8, (24, 0, 0)), (11, (0, 0, 0))),
        "VentR": beats(s, (3, (0, 0, 0)), (6, (-24, 0, 0)), (11, (-24, 0, 0)), (14, (0, 0, 0))),
        "GreenBasket": sway(s, (3.5, 10, 2), 4),
    })
    s = 14
    clip("Garden_Shed_Idle", {"ShedVane": beats(s, (1.6, (0, 40, 0)), (2.4, (0, 28, 0)), (3.2, (0, 35, 0)), (5.6, (0, -52, 0)), (6.6, (0, -34, 0)), (7.4, (0, -44, 0)), (10.4, (0, 14, 0)), (11.4, (0, -6, 0)), (12.4, (0, 0, 0)))})
    maple()
    spirit_tree()


def maple():
    """The swing swings, and now and then a leaf comes down, rocking, and lies there a while."""
    s, drop = 21, 11.4
    joints, marks = {"MapleSwing": sway(s, (13, 0, 0.8), 6)}, []
    for i, name in enumerate(LEAVES):
        t, side = 0.6 + 2.4 * i, (-1) ** i
        fall = drop + (0.6, 0.1, -0.5, 0.9, 0.1, 0.3)[i]
        keys = [(0, (0, 0, 0), SMOOTH), (t, (0, 0, 0), SPEED_UP)]
        for q in range(1, 7):
            swing = side * (-1) ** q * (1 - q / 14)
            keys.append((t + 0.85 * q, (12 * swing, 55 * q * side, 34 * swing, 1.1 * swing, -(fall - 0.12) * q / 6 + (0.25 if 0 < q < 6 else 0), 0.35 * swing), SMOOTH))
        x, y, z = keys[-1][1][3:]
        down = t + 5.5
        keys += [(down, (0, 330 * side, 0, x, -(fall - 0.06), z), SMOOTH), (down + 1.6, (0, 330 * side, 0, x, -(fall - 0.06), z), SMOOTH)]
        keys += [(down + 1.75, (0, 0, 0), SMOOTH), (s, (0, 0, 0), SMOOTH)]
        joints[name] = keys
        marks += [(t, "Show " + name), (down + 1.55, "Hide " + name)]
    clip("Garden_Maple_Idle", joints, markers=sorted(marks))


def spirit_tree():
    """Asleep; one eye opens, then both; the little ones dance a round about the trunk; a yawn, and asleep again."""
    s = 26
    shut, peek, wide = (0, 0, 0), (58, 0, 0), (142, 0, 0)
    start, end = 11.0, 19.0
    def lid(first):
        keys = [(8.6 if first else 9.9, wide if not first else peek)]
        keys = ([(7.8, shut), (8.4, peek), (9.0, peek), (9.2, shut), (9.7, shut)] if first else [(9.6, shut)]) + [(10.0, wide)]
        for t in (11.6, 14.2, 14.55, 17.5):                        # blinks
            keys += [(t, wide), (t + 0.1, (8, 0, 0)), (t + 0.24, wide)]
        return beats(s, *(keys + [(19.6, wide), (20.3, (45, 0, 0)), (20.9, (62, 0, 0)), (21.8, shut)]))
    joints = {
        "SpiritLidL": lid(True), "SpiritLidR": lid(False),
        "SpiritMouth": beats(s, (10.0, shut), (10.35, (0, 0, 0, 0, 0, -0.86)), (18.6, (0, 0, 0, 0, 0, -0.8)), (19.4, shut), (19.8, shut), (20.4, (0, 0, 0, 0, 0, -1.0)), (21.2, (0, 0, 0, 0, 0, -1.0)), (21.9, shut)),
        "SpiritCrown": beats(s, (2.4, (0, 0, 0.9, 0, 0.12, 0)), (4.8, shut), (7.2, (0, 0, -0.9, 0, 0.12, 0)), (9.7, shut), (10.0, (0, 0, 0, 0, 0.35, 0)), (10.4, (0, 0, 0, 0, -0.06, 0)), (10.8, shut),
                             *[(start + 0.5 + k, (0.6, 0, 2.0 * (-1) ** k, 0, 0.1 * (k % 2), 0)) for k in range(8)], (20.4, (1.6, 0, 0, 0, 0.2, 0)), (22, shut)),
    }
    for i, (name, (x, y, z)) in enumerate(SPIRITS.items()):
        r, a = math.hypot(x, z), math.atan2(z, x)
        keys = [(1.6 + 0.3 * i, (0, 0, 4, 0, 0.35, 0)), (3.4 + 0.3 * i, (0, 0, -4, 0, -0.1, 0)), (5.2 + 0.3 * i, (0, 0, 4, 0, 0.35, 0)), (7.0 + 0.3 * i, shut), (9.9, shut), (10.15, (0, 0, 0, 0, 0.8, 0)), (10.5, shut), (start, shut, LINEAR)]
        steps = 24
        for k in range(1, steps + 1):
            b = a - math.tau * k / steps
            ease = min(1, k / 4, (steps - k) / 4)
            R = r + 0.5 * ease * math.sin(math.tau * k / 6 + i)
            hop = 0.75 * ease * abs(math.sin(math.pi * k / 3 + i))
            keys.append((start + (end - start) * k / steps, (0, 360.0 * k / steps + 40 * ease * math.sin(math.tau * k / 6), 14 * ease * (-1) ** (k // 2), R * math.cos(b) - x, hop + 0.5 * ease * math.sin(math.tau * k / steps + i), R * math.sin(b) - z), LINEAR))
        keys += [(21.5 + 0.3 * i, (0, 360, -4, 0, 0.3, 0)), (24 + 0.3 * i, (0, 360, 3, 0, -0.1, 0)), (s, (0, 360, 0))]
        joints[name] = beats(s, *keys)
    clip("Garden_Spirit_Idle", joints, markers=[(10.05, "Burst SpiritWake"), (12.5, "Burst SpiritDance"), (14.5, "Burst SpiritDance"), (16.5, "Burst SpiritDance"), (18.5, "Burst SpiritWake")])
