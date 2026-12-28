#!/usr/bin/env python3
"""Player (R15) clips for clearing a plot: a pickaxe for rocks, a shovel for soil.

Uses the rig and preview renderer of chase_r15.py (read the notes at the top of
that file for the axes and the format) and the bodies of feed_r15.py. Writes
src/shared/Clips/Dig.luau, which Shared.Chase.ClipBuilder turns into standard
KeyframeSequences, editable in Studio's Animation Editor, and
src/shared/Config/DigPoses.luau, which says how the tool sits in the right hand.

    python3 assets/animation/dig_r15.py            # write both, measure the hands on every body
    python3 assets/animation/dig_r15.py --preview  # also render contact sheets, tool included

HOW TO EDIT A CLIP
------------------
The two tables PICKAXE and SHOVEL hold the authored moments: the body, and where
the TOOL is. The arms follow from the tool: at a row of keys along the way the
right arm is solved so that the hand holds it exactly, and the left arm so that
its palm lies on the handle (on the normal body first, on the others as well as
one set of angles allows). Keys are close together with straight lines between,
because that is what keeps the left hand on the handle. Columns, in studs and degrees:
    lt, ut, hd   LowerTorso (with its move), UpperTorso and Head, as in chase_r15.
                 hd is the head on top of looking straight ahead
    at           where the tool is held, as (right, up, ahead) of the ground under
                 the player: under the right palm (pickaxe), the left palm (shovel)
    to           the way the handle runs from there, to the head or the blade
    side         roughly the way the tool's right side faces; turn it to roll the tool
A moment marked snap=True is a blow: it is reached at full speed and left with a jolt.

The tool, as the game holds it: origin at one end of the handle, handle along +Y,
front -Z, welded to the RightHand with hold() below.
"""

import math
import os
import sys

import chase_r15 as rig
import feed_r15 as feed
from chase_r15 import (EASE_LINEAR, Clip, K, angles, cf_mul, cf_pos, euler_near, mat_mul, mat_vec)

SHARED = os.path.join(rig.ROOT, "src", "shared")
OUT = os.path.join(SHARED, "Clips", "Dig.luau")
OUT_POSES = os.path.join(SHARED, "Config", "DigPoses.luau")

# grip and pitch go to the game (DigPoses). left is where on the handle the left hand is;
# bar: it holds the crosswise grip, not the handle. ends: the stretch of handle to stay on.
PICKAXE = dict(
    clip="Dig_Pickaxe", length=0.8, hit=0.45, grip=1.95, pitch=-20, left=0.85, bar=False, ends=(0.0, 4.4),
    tip=(0, 4.4, -1.5), step=0.04, elbow=0.1, seed=(70, 0, 40, 40), feet=dict(L=(-0.62, -0.35, 8), R=(0.68, 0.7, -24)),
    note="Swings a pickaxe over the right shoulder into a rock in front. Hit = the point strikes.",
    moments=[
        dict(t=0.00, lt=(-10.6, -8.8, 0, 0, -0.2, 0.35), ut=(-6.4, -15.4, 0), hd=(-6, 14, 0), at=(0.87, 3.51, 1.45), to=(0.79, 0.58, -0.2), side=(1, -0.3, -0.2)),
        dict(t=0.14, lt=(-1.2, -14.8, -2, 0, -0.14, 0.15), ut=(2.1, -22.6, -3), hd=(-6, 26, 0), at=(1.38, 4.2, 0.63), to=(0.77, 0.25, -0.59), side=(1, -0.5, 0.3)),
        dict(t=0.25, lt=(0.8, -16.8, -3, 0, -0.1, 0.06), ut=(3.4, -25.5, -4), hd=(-6, 30, 0), at=(1.36, 4.34, 0.43), to=(0.7, 0.2, -0.69), side=(1, -0.5, 0.3)),
        dict(t=0.36, lt=(-10.4, -1.6, 0, 0, -0.26, 0.48), ut=(-9.5, -5, 0), hd=(-6, 8, 0), at=(0.67, 3.76, 1.58), to=(0.65, 0.75, 0.11), side=(1, -0.15, 0)),
        dict(t=0.45, lt=(-17.3, 24.2, 0, 0, -0.55, 0.71), ut=(-16.5, 20.5, 0), hd=(-10, -10, 0), at=(-0.64, 1.92, 1.65), to=(0.35, 0.04, 0.94), side=(1, 0, 0.1), snap=True, marker="Hit"),
        dict(t=0.50, lt=(-17.6, 18.4, 0, 0, -0.51, 0.76), ut=(-12.1, 20.8, 0), hd=(-8, -8, 0), at=(-0.4, 2.08, 1.66), to=(0.26, 0.04, 0.97), side=(1, 0, 0.1)),
        dict(t=0.56, lt=(-18.6, 24, 0, 0, -0.56, 0.67), ut=(-16.5, 18.1, 0), hd=(-9, -8, 0), at=(-0.7, 1.81, 1.52), to=(0.36, 0.09, 0.93), side=(1, 0, 0.1)),
        dict(t=0.68, lt=(-18, 3.1, 0, 0, -0.42, 0.74), ut=(-13.7, -0.2, 0), hd=(-8, 2, 0), at=(0.55, 2.93, 1.82), to=(0.72, 0.51, 0.47), side=(1, -0.1, 0)),
    ])

SHOVEL = dict(
    clip="Dig_Shovel", length=1.2, hit=0.4, grip=2.6, pitch=165, left=4.6, bar=True, ends=(1.5, 4.7),
    tip=(0, 0, 0), step=0.04, elbow=0.4, seed=(40, 0, 30, 80), feet=dict(L=(-0.65, 0.6, 18), R=(0.65, -0.5, -8)),
    note="Pushes a shovel into a heap in front, levers it up and throws the soil over to the right. Hit = the blade digs in.",
    moments=[
        dict(t=0.00, lt=(-12, 15.4, 0, 0, -0.34, 0.55), ut=(-8.5, 25.1, 0), hd=(-8, -26, 0), at=(-0.74, 2.62, 0.78), to=(0.75, 0.02, 0.66), side=(1, 0, 0)),
        dict(t=0.20, lt=(-12.8, 19.8, 0, 0, -0.38, 0.67), ut=(-9.2, 34.2, 0), hd=(-8, -38, 0), at=(-0.90, 2.59, 0.50), to=(0.55, -0.06, 0.83), side=(1, 0, 0)),
        dict(t=0.40, lt=(-20.8, 20.9, 0, 0, -0.62, 0.5), ut=(-17.4, 28, 0), hd=(-6, -32, 0), at=(-1.17, 3.0, 0.76), to=(0.4, -0.59, 0.7), side=(1, 0, 0), snap=True, marker="Hit"),
        dict(t=0.50, lt=(-27.6, 14.2, 0, 0, -0.63, 0.18), ut=(-17.1, 28.9, 0), hd=(-6, -32, 0), at=(-1.40, 2.56, 0.61), to=(0.45, -0.49, 0.75), side=(1, 0, 0)),
        dict(t=0.64, lt=(-20, 13.4, 0, 0, -0.6, 0.57), ut=(-12.2, 21.7, 0), hd=(-8, -18, 0), at=(-1.36, 2.05, 0.17), to=(0.53, -0.01, 0.85), side=(1, 0, 0)),
        dict(t=0.82, lt=(-7.4, -7, 0, 0, -0.3, 0.39), ut=(-4.1, -12.9, 0), hd=(-4, 6, 0), at=(-0.69, 2.51, 1.24), to=(0.94, 0.34, -0.06), side=(0.6, 0.2, -0.8)),
        dict(t=0.92, lt=(-4.5, -12.7, 0, 0, -0.28, 0.35), ut=(-1, -22.7, 0), hd=(-4, 10, 0), at=(-0.41, 2.71, 1.37), to=(0.87, 0.35, -0.33), side=(0.2, -0.6, -0.9)),
        dict(t=1.06, lt=(-8.7, 3.5, 0, 0, -0.3, 0.52), ut=(-5.8, 6.1, 0), hd=(-6, -6, 0), at=(-0.8, 2.66, 1.11), to=(0.93, 0.23, 0.29), side=(0.8, -0.1, -0.6)),
    ])
TOOLS = [PICKAXE, SHOVEL]


# ---- small maths -------------------------------------------------------------

def transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def along(a, d, k):
    return (a[0] + d[0] * k, a[1] + d[1] * k, a[2] + d[2] * k)


def unit(v):
    n = math.sqrt(dot(v, v))
    return (v[0] / n, v[1] / n, v[2] / n)


def column(m, i):
    return (m[0][i], m[1][i], m[2][i])


def solve(cost, x, limits, rounds=40):
    """Least squares by Gauss-Newton: cost(x) is a list that should become zeros."""
    x = list(x)
    n = len(x)
    r = cost(x)
    best, damp = sum(v * v for v in r), 1e-3
    for _ in range(rounds):
        cols = []
        for i in range(n):
            y = list(x)
            y[i] += 0.05
            cols.append([(a - b) / 0.05 for a, b in zip(cost(y), r)])
        a = [[sum(p * q for p, q in zip(cols[i], cols[j])) for j in range(n)] + [-sum(p * q for p, q in zip(cols[i], r))] for i in range(n)]
        better = False
        for _ in range(8):
            m = [row[:] for row in a]
            for i in range(n):
                m[i][i] = m[i][i] * (1 + damp) + 1e-9
            for i in range(n):
                p = max(range(i, n), key=lambda k: abs(m[k][i]))
                m[i], m[p] = m[p], m[i]
                for k in range(n):
                    if k != i:
                        f = m[k][i] / m[i][i]
                        m[k] = [u - f * v for u, v in zip(m[k], m[i])]
            y = [max(lo, min(hi, x[i] + max(-15, min(15, m[i][n] / m[i][i])))) for i, (lo, hi) in enumerate(limits)]
            ry = cost(y)
            c = sum(v * v for v in ry)
            if c < best:
                gain, better = best - c, True
                x, r, best, damp = y, ry, c, damp / 4
                break
            damp *= 6
        if not better or gain < 1e-10:
            break
    return x, best


# ---- the tool ------------------------------------------------------------------

def palm(hand):
    """The palm in the hand part: the game's own sum."""
    return (0, -0.15 * hand[1] / 0.3 * 0.5, 0)


def hold(tool, hand):
    """The tool's CFrame in the RightHand part, exactly as the game welds it."""
    return cf_mul(cf_mul(cf_pos(palm(hand)), (angles(-90 + tool["pitch"], 0, 0), (0, 0, 0))), cf_pos((0, -tool["grip"], 0)))


def tool_at(world, tool):
    return cf_mul(world["RightHand"], hold(tool, rig.RIG["RightHand"][3]))


def tool_turn(m, tool):
    """The tool's rotation for an authored moment, and the middle of the right palm."""
    way = unit((m["to"][0], m["to"][1], -m["to"][2]))
    side = (m["side"][0], m["side"][1], -m["side"][2])
    at = (m["at"][0], m["at"][1], -m["at"][2])
    if tool["bar"]:                              # held at the top: the handle runs down to the blade
        up = (-way[0], -way[1], -way[2])
        at = along(at, way, tool["left"] - tool["grip"])
    else:
        up = way
    right = unit(sub(side, along((0, 0, 0), up, dot(side, up))))
    back = cross(right, up)
    return [[right[i], up[i], back[i]] for i in range(3)], at


# ---- from moments to keys --------------------------------------------------------

def flat(m):
    return [v for k in ("lt", "ut", "hd", "at", "to", "side") for v in m[k]]


def unflat(v):
    return dict(lt=v[0:6], ut=v[6:9], hd=v[9:12], at=v[12:15], to=v[15:18], side=v[18:21])


def moment(tool, t):
    """Everything at time t: a smooth line through the moments, round the loop."""
    ms, length = tool["moments"], tool["length"]
    t %= length
    n = len(ms)
    i = max(k for k in range(n) if ms[k]["t"] <= t + 1e-9)
    time = lambda k: ms[k % n]["t"] + length * (k // n)
    slope = lambda k, c: (flat(ms[(k + 1) % n])[c] - flat(ms[k % n])[c]) / (time(k + 1) - time(k))

    def tangent(k, c, arriving):
        a, b = slope(k - 1, c), slope(k, c)
        if ms[k % n].get("snap"):
            return a * 1.7 if arriving else b * 1.7
        return 0 if a * b <= 0 else 2 * a * b / (a + b)
    h = time(i + 1) - time(i)
    u = (t - time(i)) / h
    a, b = flat(ms[i]), flat(ms[(i + 1) % n])
    out = []
    for c in range(len(a)):
        p, q = tangent(i, c, False) * h, tangent(i + 1, c, True) * h
        out.append(a[c] * (1 + 2 * u) * (1 - u) ** 2 + p * u * (1 - u) ** 2 + b[c] * u * u * (3 - 2 * u) + q * u * u * (u - 1))
    return unflat(out)


def chain(base, parts, x):
    """World CFrames down a limb: x is the first joint's three angles and the second's bend."""
    out = []
    for part, turn in zip(parts, (angles(*x[:3]), angles(x[3], 0, 0))):
        _, c0, c1, _ = rig.RIG[part]
        base = cf_mul(cf_mul(base, (mat_mul([[1, 0, 0], [0, 1, 0], [0, 0, 1]], turn), c0)), cf_pos((-c1[0], -c1[1], -c1[2])))
        out.append(base)
    return out


def near(m, before):
    return tuple(round(v, 3) + 0 for v in euler_near(m, before))


# how far the shoulder and the elbow may turn; the left ones keep that elbow down
LEFT_ARM = [(-80, 200), (-60, 90), (-30, 90), (2, 145)]
ARM = [(-80, 200), (-95, 95), (-110, 110), (2, 140)]


def through(world, fore, high):
    """Zeros while the forearm stays out of the torso and the head and the elbow under `high`."""
    out = []
    for y in (0.26, -0.1, -0.5):
        p = feed.point(fore, (0, y, 0))
        out += [1.2 * max(0, inside(world[part], rig.RIG[part][3], p, 0.22)) for part in ("UpperTorso", "Head")]
    return out + [1.0 * max(0, feed.point(fore, (0, 0.26, 0))[1] - high)]


def right_arm(world, turn, at, seed):
    """The arm that has the tool at its place. The hand itself takes any turn; the elbow
    picks the one that bends the wrist least."""
    hand = mat_mul(turn, transpose(angles(-90 + CURRENT["pitch"], 0, 0)))
    size = rig.RIG["RightHand"][3]
    wrist = tuple(a + b for a, b in zip(at, mat_vec(hand, sub(rig.RIG["RightHand"][2], palm(size)))))
    c0 = rig.RIG["RightHand"][1]
    high = feed.point(world["UpperTorso"], (1, 0.56, 0))[1]

    def cost(x):
        fore = chain(world["UpperTorso"], ("RightUpperArm", "RightLowerArm"), x)[1]
        p = feed.point(fore, c0)
        bend = mat_mul(transpose(fore[0]), hand)
        return [20 * (p[i] - wrist[i]) for i in range(3)] + [
            0.5 * bend[0][1], 0.5 * bend[2][1], 0.3 * (1 - bend[1][1]), 0.12 * bend[0][2], 0.12 * bend[1][0],
            0.004 * x[1]] + through(world, fore, high) + [0.004 * (a - b) for a, b in zip(x, seed)]
    x, _ = solve(cost, seed, ARM)
    fore = chain(world["UpperTorso"], ("RightUpperArm", "RightLowerArm"), x)[1]
    return x, mat_mul(transpose(fore[0]), hand), math.dist(feed.point(fore, c0), wrist)


def left_hand(fore, line, most=62.0):
    """The hand's turn on the forearm so that its fingers close round `line`, as far as a wrist goes."""
    z = (fore[0][2], fore[1][2], fore[2][2])
    if dot(z, line) < 0:
        line = (-line[0], -line[1], -line[2])
    axis = cross(z, line)
    s = math.sqrt(dot(axis, axis))
    if s < 1e-6:
        return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    angle = math.atan2(s, dot(z, line))
    angle = math.radians(most) * math.tanh(angle / math.radians(most)) if angle > 0 else 0
    ax = mat_vec(transpose(fore), (axis[0] / s, axis[1] / s, axis[2] / s))
    c, s, k = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    x, y, z = ax
    return [[c + x * x * k, x * y * k - z * s, x * z * k + y * s], [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
            [z * x * k - y * s, z * y * k + x * s, c + z * z * k]]


def left_arm(pose, tool, seed):
    """The arm that has the left palm on the handle: on the normal body, and on the others
    as well as that allows (a clip only holds angles)."""
    bodies = []
    normal = rig.fk(pose)
    high = feed.point(normal["UpperTorso"], (-1, 0.56, 0))[1] - tool["elbow"]
    for name in feed.BODIES:
        feed.use_body(name)
        world = rig.fk(pose)
        t = tool_at(world, tool)
        bodies.append((name, rig.RIG, world["UpperTorso"], t, feed.point(t, (0, tool["left"], 0))))
    feed.use_body("normal")

    def cost(x):
        out = []
        turn = None
        for name, body, torso, t, spot in bodies:
            rig.RIG = body
            fore = chain(torso, ("LeftUpperArm", "LeftLowerArm"), x)[1]
            if turn is None:
                turn = left_hand(fore[0], column(t[0], 0 if tool["bar"] else 1))
                out += [0.35 * turn[0][1], 0.35 * turn[2][1], 0.1 * turn[0][2]]
                out += through(normal, fore, high) + [0.004 * x[1]]
            off = sub(feed.point(cf_mul(fore, (turn, body["LeftHand"][1])), sub(palm(body["LeftHand"][3]), body["LeftHand"][2])), spot)
            up = dot(off, column(t[0], 1))
            weight, slide = (14, 0.8 if tool["bar"] else 0.4) if name == "normal" else (4.0, 0.15)
            line = column(t[0], 1)
            out += [weight * (off[i] - line[i] * up * (1 - slide)) for i in range(3)]
        return out + [0.012 * (a - b) for a, b in zip(x, seed)]     # stays with the turn it had
    x, _ = solve(cost, seed, LEFT_ARM)
    rig.RIG = bodies[0][1]
    fore = chain(bodies[0][2], ("LeftUpperArm", "LeftLowerArm"), x)[1]
    return x, left_hand(fore[0], column(bodies[0][3][0], 0 if tool["bar"] else 1))


def leg(world, side, foot, seed):
    """The leg whose foot stands flat at (x, z), turned by yaw."""
    x0, z0, yaw = foot
    s = 1 if side == "Right" else -1
    ankle = (x0, rig.ANKLE_H, z0)
    ahead = mat_vec(angles(0, yaw, 0), (0, 0, -1))

    def cost(x):
        low = chain(world["LowerTorso"], (side + "UpperLeg", side + "LowerLeg"), x)[1]
        p = feed.point(low, rig.RIG[side + "Foot"][1])
        out = unit((ahead[0], 0, ahead[2]))
        knee = column(low[0], 0)                 # the knee bends the way the toes point
        return [20 * (p[i] - ankle[i]) for i in range(3)] + [0.6 * dot(knee, out)]
    x, _ = solve(cost, seed, [(-60, 130), (-60, 60), (-50, 50), (-140, -3)])
    low = chain(world["LowerTorso"], (side + "UpperLeg", side + "LowerLeg"), x)[1]
    off = math.dist(feed.point(low, rig.RIG[side + "Foot"][1]), ankle)
    return x, mat_mul(transpose(low[0]), angles(0, yaw, 0)), off


CURRENT = PICKAXE


def make(tool):
    """The clip: the moments' curve, solved at a row of times."""
    global CURRENT
    CURRENT = tool
    feed.use_body("normal")
    times = {round(m["t"], 4) for m in tool["moments"]}
    n = round(tool["length"] / tool["step"])
    for i in range(n):
        t = round(i * tool["length"] / n, 4)
        if min(abs(t - o) for o in times | {tool["length"]}) > tool["step"] * 0.45:
            times.add(t)
    seeds = {"RightUpperArm": (70, 0, -10, 50), "LeftUpperArm": tool["seed"], "LeftUpperLeg": (30, 0, 0, -40), "RightUpperLeg": (10, 0, 0, -40)}
    before = {}
    poses = {}
    worst = 0
    for lap in range(2):                          # the second lap starts where the first one ended
        for t in sorted(times):
            m = moment(tool, t)
            pose = {"LowerTorso": tuple(m["lt"]), "UpperTorso": tuple(m["ut"]) + (0, 0, 0)}
            lean = m["lt"][0] + m["ut"][0]
            pose["Head"] = (m["hd"][0] - lean * 0.75, m["hd"][1], m["hd"][2], 0, 0, 0)
            world = rig.fk(pose)

            def put(first, second, last, x, turn):
                seeds[first] = x
                pose[first] = tuple(round(v, 3) + 0 for v in x[:3]) + (0, 0, 0)
                pose[second] = (round(x[3], 3), 0, 0, 0, 0, 0)
                before[last] = near(turn, before.get(last, (0, 0, 0)))
                pose[last] = before[last] + (0, 0, 0)
            for side in ("Left", "Right"):
                x, foot, off = leg(world, side, tool["feet"][side[0]], seeds[side + "UpperLeg"])
                worst = max(worst, off)
                put(side + "UpperLeg", side + "LowerLeg", side + "Foot", x, foot)
            turn, at = tool_turn(m, tool)
            x, hand, off = right_arm(world, turn, at, seeds["RightUpperArm"])
            if lap and off > 0.03:
                print(f"  ! {tool['clip']} t={t:.2f}: the right hand is {off:.2f} short of its place")
            put("RightUpperArm", "RightLowerArm", "RightHand", x, hand)
            x, hand = left_arm(pose, tool, seeds["LeftUpperArm"])
            put("LeftUpperArm", "LeftLowerArm", "LeftHand", x, hand)
            poses[t] = pose
    if worst > 0.03:
        print(f"  ! {tool['clip']}: a foot is {worst:.2f} off its place")
    marks = {m["t"]: [m["marker"]] for m in tool["moments"] if m.get("marker")}
    keys = [K(t, poses[t], EASE_LINEAR, marks.get(t, ())) for t in sorted(poses)]
    keys.append(K(tool["length"], poses[0.0], EASE_LINEAR))
    return Clip(tool["clip"], keys, loop=True, priority="Action3", floor=False, note=tool["note"])


# ---- checks ----------------------------------------------------------------------

def frames(clip, fps=120):
    n = round(clip.length * fps)
    return [(clip.length * i / n, rig.fk_sample(clip.sample(clip.length * i / n))) for i in range(n + 1)]


def off_handle(world, tool):
    """From the middle of the left palm to the nearest point of the handle's middle line."""
    p = feed.point(feed.inverse(tool_at(world, tool)), feed.point(world["LeftHand"], palm(rig.RIG["LeftHand"][3])))
    y = max(tool["ends"][0], min(tool["ends"][1], p[1]))
    return math.hypot(p[0], p[1] - y, p[2]), p[1]


def inside(cf, size, p, extra=0.0):
    """How deep p is inside a box, in studs; below 0 outside."""
    q = feed.point(feed.inverse(cf), p)
    return min(size[i] / 2 + extra - abs(q[i]) for i in range(3))


def wrist_bend(world, side):
    a, b = world[side + "LowerArm"][0], world[side + "Hand"][0]
    return math.degrees(math.acos(max(-1, min(1, dot(column(a, 1), column(b, 1))))))


def check(clip, tool):
    print(f"{clip.name}: {len(clip.keys)} keys, {clip.length:g} s")
    for name in feed.BODIES:
        feed.use_body(name)
        off, slid, deep, where, low, feet, wrists = 0, [9, 0], {}, 0, 9, 0, [0, 0]
        start = rig.fk(clip.keys[0].pose)
        for t, world in frames(clip):
            d, y = off_handle(world, tool)
            if d > off:
                off, where = d, t
            slid = [min(slid[0], y), max(slid[1], y)]
            wrists = [max(w, wrist_bend(world, s)) for w, s in zip(wrists, ("Left", "Right"))]
            cf = tool_at(world, tool)
            low = min(low, feed.point(cf, tool["tip"])[1])
            feet = max(feet, *(math.dist(world[f][1], start[f][1]) for f in ("LeftFoot", "RightFoot")))
            things = {"handle": [feed.point(cf, (0, tool["ends"][0] + i * (tool["ends"][1] - tool["ends"][0]) / 24, 0)) for i in range(25)]}
            for s in ("Left", "Right"):
                things[s + " arm"] = [feed.point(world[s + "LowerArm"], (0, 0.26 - 0.15 * i, 0)) for i in range(6)] + [world[s + "Hand"][1]]
            for thing, points in things.items():
                for part in ("Head", "UpperTorso", "LowerTorso"):
                    size = rig.RIG[part][3]
                    d = max(inside(world[part], size, p) for p in points)
                    if d > deep.get((thing, part), (0, 0))[0]:
                        deep[(thing, part)] = (d, t)
        hit = feed.point(tool_at(rig.fk_sample(clip.sample(tool["hit"])), tool), tool["tip"])
        print(f"  {name:8} left palm off the handle {off:.3f} (t={where:.2f}), slides {slid[0]:.2f}..{slid[1]:.2f}; strikes {-hit[2]:.2f} ahead, "
              f"{hit[1]:.2f} up, {hit[0]:+.2f} aside; tip lowest {low:.2f}; feet move {feet:.3f}; wrists {wrists[0]:.0f} {wrists[1]:.0f}")
        for (thing, part), (d, t) in deep.items():
            print(f"    ! {thing} {d:.2f} inside {part} (t={t:.2f})")
    feed.use_body("normal")
    print("  lowest part %.3f, %s at t=%.2f" % min((rig.lowest(w, p), p, t) for t, w in frames(clip) for p in rig.JOINTS))


# ---- output ------------------------------------------------------------------------

def poses_luau():
    row = lambda name, t: (f'\t{name} = {{ clip = "{t["clip"]}", length = {t["length"]:g}, hit = {t["hit"]:g}, '
                           f'grip = {t["grip"]:g}, pitch = {t["pitch"]:g} }},\n')
    return ("--!strict\n-- GENERATED by assets/animation/dig_r15.py -- do not edit by hand.\n"
            "-- The digging clips, when their blow lands (seconds), and how the tool sits in the\n"
            "-- right hand: grip = how far up its handle, pitch = its turn in the hand (degrees).\n"
            "return {\n" + row("Pickaxe", PICKAXE) + row("Shovel", SHOVEL) + "}\n")


WOOD, STEEL, EDGE = (150, 100, 55), (125, 135, 150), (190, 200, 210)
# boxes for the previews: middle, size, turn about X, colour
SHAPES = {
    "Dig_Pickaxe": [((0, 2.2, 0), (0.2, 4.4, 0.24), 0, WOOD), ((0, 4.4, 0), (0.34, 0.4, 0.5), 0, STEEL),
                    ((0, 4.36, -0.62), (0.22, 0.28, 0.85), -8, STEEL), ((0, 4.2, -1.24), (0.14, 0.16, 0.6), -20, EDGE),
                    ((0, 4.36, 0.62), (0.22, 0.28, 0.85), 8, STEEL), ((0, 4.2, 1.24), (0.14, 0.16, 0.6), 20, EDGE)],
    "Dig_Shovel": [((0, 3.0, 0), (0.18, 3.1, 0.18), 0, WOOD), ((0, 4.6, 0), (0.95, 0.2, 0.2), 0, WOOD),
                   ((0, 0.8, 0.06), (1.05, 1.4, 0.1), 0, STEEL), ((0.5, 0.85, -0.05), (0.1, 1.2, 0.25), 0, EDGE),
                   ((-0.5, 0.85, -0.05), (0.1, 1.2, 0.25), 0, EDGE), ((0, 0.08, 0.04), (0.6, 0.16, 0.08), 0, EDGE)],
}


def render(clip, tool, path, frames_=12, scale=27):
    """A contact sheet from the side, the front and three quarters, with the tool in the hands."""
    from PIL import Image, ImageDraw
    font = rig.load_font()
    cw, ch = 235, 250
    views = ("side", "front", "q")
    img = Image.new("RGB", (cw * frames_, 30 + ch * 3), (245, 243, 238))
    d = ImageDraw.Draw(img)
    d.text((8, 8), f"{clip.name}   {clip.length:.2f}s  loop  {clip.priority}   Hit {tool['hit']:.2f}s", fill=(20, 20, 20), font=font)
    camera, vis, joints, parts, colors = rig.camera, rig.vis_size, rig.JOINTS, rig.RIG, rig.COLORS
    names = [f"Tool{i}" for i in range(len(SHAPES[clip.name]))]

    def view_of(view):
        return ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) if view == "front" else camera(view)
    times = sorted([clip.length * i / (frames_ - 1) for i in range(frames_)], key=lambda t: abs(t - tool["hit"]))
    times = sorted([tool["hit"]] + times[1:])
    for col, t in enumerate(times):
        world = rig.fk_sample(clip.sample(t))
        held = tool_at(world, tool)
        for name, (mid, _, rx, _) in zip(names, SHAPES[clip.name]):
            world[name] = cf_mul(held, (angles(rx, 0, 0), mid))
        for row, view in enumerate(views):
            x0, y0 = col * cw, 30 + row * ch
            cell = Image.new("RGB", (cw - 4, ch - 4), (252, 250, 246))
            c = ImageDraw.Draw(cell)
            r, u, _ = view_of(view)
            cx, gy = {"side": 85, "front": 130, "q": 105}[view], ch - 48 if view != "side" else ch - 28
            put = lambda p: (cx + dot(p, r) * scale, gy - dot(p, u) * scale)
            if view == "front":
                c.line([0, gy, cw, gy], fill=(110, 90, 60), width=2)
            else:
                c.polygon([put(p) for p in ((-3, 0, -4), (3, 0, -4), (3, 0, 2.5), (-3, 0, 2.5))], fill=(226, 219, 200), outline=(170, 150, 120))
                for z in (-1, -2, -3, -4):
                    c.line([put((-0.3, 0, z)), put((0.3, 0, z))], fill=(120, 100, 70))
            rig.camera, rig.JOINTS = view_of, joints + names
            rig.vis_size = lambda p: SHAPES[clip.name][names.index(p)][1] if p in names else vis(p)
            rig.COLORS = {**colors, **{n: s[3] for n, s in zip(names, SHAPES[clip.name])}}
            rig.draw_figure(c, world, view, cx, gy, scale)
            rig.camera, rig.vis_size, rig.JOINTS, rig.RIG, rig.COLORS = camera, vis, joints, parts, colors
            c.text((6, 4), f"{t:.2f}s" + ("  Hit" if abs(t - tool["hit"]) < 1e-6 else ""), fill=(180, 30, 30) if abs(t - tool["hit"]) < 1e-6 else (40, 40, 40), font=font)
            img.paste(cell, (x0 + 2, y0 + 2))
    img.save(path)


def main(argv):
    clips = [make(t) for t in TOOLS]
    for clip, tool in zip(clips, TOOLS):
        check(clip, tool)
    transitions, rig.TRANSITIONS = rig.TRANSITIONS, []
    flips = rig.flipcheck(clips)
    rig.TRANSITIONS = transitions
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(rig.data_luau(clips).replace("chase_r15.py", "dig_r15.py")
                 .replace("The player chase clips", "The digging clips")
                 .replace(" (see docs/CHASE.md, Animations)", ""))
    with open(OUT_POSES, "w", encoding="utf-8") as fh:
        fh.write(poses_luau())
    print("wrote", os.path.relpath(OUT, rig.ROOT), "and", os.path.relpath(OUT_POSES, rig.ROOT))
    if "--preview" in argv:
        for clip, tool in zip(clips, TOOLS):
            path = os.path.join(rig.PREVIEW_DIR, clip.name.lower() + ".png")
            render(clip, tool, path)
            print("preview", os.path.relpath(path, rig.ROOT))
    if flips:
        sys.exit("a limb takes the long way round")


if __name__ == "__main__":
    main(sys.argv[1:])
