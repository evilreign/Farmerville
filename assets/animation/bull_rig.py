#!/usr/bin/env python3
"""Clips for the mechanical bull and its rider (docs/TRAINING.md), as standard KeyframeSequences.

Uses the player rig and helpers of chase_r15.py (read the notes at its top to edit a clip), adds the bull's own joints,
and writes src/shared/Clips/Bull.luau. Shared.Chase.ClipBuilder turns that into KeyframeSequences.

    python3 assets/animation/bull_rig.py             # write Bull.luau
    python assets/blender/bull_preview.py            # pictures of the bull and rider playing them (needs bpy)

Bull_* clips move the bull's Motor6Ds; Ride_* clips move the rider. The rider's root stays fixed to the saddle, so a
Ride_ pose is where the body is *relative to the bull*. Everything about slipping off is in the clips: Ride_Slip1..3
are further and further down the bull's right side, and the game blends between them.

Bull_Move_* and Ride_Move_* are the bull's moves (src/shared/Training/BullStyles.luau says which bucks land when, and is
read here). One beat is BEAT seconds and the first buck lands at LEAD; the game plays a clip faster or slower to fit. The
_M ones are the mirror images.

A buck and its Ride_Whip are the same length, and both land on the Hit marker at BUCK_HIT seconds.
"""

import functools
import math
import os
import re
import sys

import chase_r15 as rig
from chase_r15 import (EASE_ACCEL, EASE_LINEAR, EASE_SETTLE, EASE_SMOOTH, Clip, K, P, add, fk, full, ground_on,
                       hand_to_ground, ik_leg, mat_vec, sole)

OUT = os.path.join(rig.ROOT, "src", "shared", "Clips", "Bull.luau")
BUCK_HIT, BUCK_END = 0.5, 1.05   # Shared/Training/BullRig.luau has the first one too

# ---------------------------------------------------------------------------
# The bull's joints, in studs from the middle of the mat. x right, y up, -z ahead (JOINTS in assets/blender/bull.py).
# ---------------------------------------------------------------------------
BULL = {
    "BullTurn": ("HumanoidRootPart", (0, 0.5, 0)), "BullPiston": ("BullTurn", (0, 0.5, 0)), "BullBody": ("BullPiston", (0, 2.35, 0)),
    "BullTail": ("BullBody", (0, 3.95, 2.72)), "BullHead": ("BullBody", (0, 3.95, -2.05)), "BullJaw": ("BullHead", (0, 3.78, -3.35)),
    "BullEyeL": ("BullHead", (-0.47, 4.62, -3.8)), "BullEyeR": ("BullHead", (0.47, 4.62, -3.8)),
    "BullWingL": ("BullBody", (-0.95, 4.3, 1.45)), "BullWingR": ("BullBody", (0.95, 4.3, 1.45)),
    "BullOrbit": ("HumanoidRootPart", (0, 3.6, 0)), "BullHalo": ("BullBody", (0, 6.6, 2.6)),
}
BULL_JOINTS = list(BULL)
SEAT, GRIP = (0, 4.62, 0.35), (0, 5.0, -0.72)
RIDER = (0, SEAT[1] - 2.0, SEAT[2])      # bull space = rider's own space + this (the seat is 2 studs above a standing player's feet)
rig.ALIAS.update(turn="BullTurn", piston="BullPiston", body="BullBody", tail="BullTail", head="BullHead", jaw="BullJaw", eyel="BullEyeL", eyer="BullEyeR",
                 wingl="BullWingL", wingr="BullWingR", orbit="BullOrbit", halo="BullHalo")

PLAYER_JOINTS = list(rig.JOINTS)


# ---------------------------------------------------------------------------
# Rider
# ---------------------------------------------------------------------------
def tip(world, part, off):
    R, p = world[part]
    q = mat_vec(R, off)
    return tuple(a + b for a, b in zip(p, q))


def solve(pose, joints, end, target, mid=None, hint=0.12, limits=(0, 150)):
    """Turns a limb (3 angles at the root, 1 at the middle) so `end` = (part, offset) lands on target, and the
    middle joint comes near `mid`. Coordinate descent; the clips are small."""
    a, b = joints
    x = list(full(pose.get(a, (0,) * 6))[:3]) + [full(pose.get(b, (0,) * 6))[0]]

    def cost(v):
        p = dict(pose)
        p[a], p[b] = (v[0], v[1], v[2], 0, 0, 0), (v[3], 0, 0, 0, 0, 0)
        w = fk(p)
        c = math.dist(tip(w, *end), target) ** 2
        if mid:
            c += hint * math.dist(tip(w, b, (0, rig.RIG[b][2][1], 0)), mid) ** 2
        return c + 1e-6 * (v[1] ** 2)

    best = cost(x)
    for _ in range(2):
        for step in (30, 15, 7, 3, 1.2, 0.4):
            better = True
            while better:
                better = False
                for i in range(4):
                    for d in (step, -step):
                        y = list(x)
                        y[i] += d
                        if i == 3:
                            y[3] = max(limits[0], min(limits[1], y[3]))
                        c = cost(y)
                        if c < best - 1e-9:
                            best, x, better = c, y, True
    pose = dict(pose)
    pose[a] = tuple(round(v, 2) for v in x[:3]) + (0, 0, 0)
    pose[b] = (round(x[3], 2), 0, 0, 0, 0, 0)
    miss = math.dist(tip(fk(pose), *end), target)
    if miss > 0.16:
        print(f"  ! {a} misses by {miss:.2f}")
    return pose


ARM = {"L": ("LeftUpperArm", "LeftLowerArm"), "R": ("RightUpperArm", "RightLowerArm")}
LEG = {"L": ("LeftUpperLeg", "LeftLowerLeg"), "R": ("RightUpperLeg", "RightLowerLeg")}
GRIP_AT = tuple(g - r for g, r in zip(GRIP, RIDER))
HOLD = (GRIP_AT[0] - 0.05, GRIP_AT[1] + 0.2, GRIP_AT[2] + 0.05)


def on_head(pose, off):
    return tip(fk(pose), "Head", off)


def rider(lt=(0,) * 6, ut=(0, 0, 0), hd=(0, 0, 0), legs=None, hat=(0.86, 0.5, -0.42), hold=HOLD, elbow=None, feet=(12, 12)):
    """Left hand on the handle, right hand on the hat, knees round the bull."""
    p = P(lt=lt, ut=ut, hd=hd, lua=(60, 0, 10), lla=(20, 0, 0), rua=(150, 0, 30), rla=(70, 0, 0),
          lul=(55, 0, -40), lll=(-60, 0, 0), rul=(55, 0, 40), rll=(-60, 0, 0), lf=(feet[0], 0, 0), rf=(feet[1], 0, 0))
    if hold:
        p = solve(p, ARM["L"], ("LeftHand", (0, -0.05, 0)), hold, elbow or tip(fk(p), "UpperTorso", (-1.45, -0.55, -0.75)))
    if hat:
        p = solve(p, ARM["R"], ("RightHand", (0, -0.05, 0)), on_head(p, hat), on_head(p, (1.75, -0.3, -0.45)))
    legs = legs or {}
    for s, x in (("L", -1), ("R", 1)):
        ankle, knee = legs.get(s, ((x * 1.36, 0.62, -0.35), (x * 1.42, 1.62, -0.72)))
        if ankle:
            p = solve(p, LEG[s], (("Left" if s == "L" else "Right") + "Foot", (0, 0, 0)), ankle, knee, limits=(-150, -3))
    return p


@functools.lru_cache(maxsize=None)
def sit(lean=0.0, up=0.0, twist=0.0, side=0.0, nod=0.0, back=0.0):
    """In the saddle. lean + = back; side + = to the rider's right."""
    return rider(lt=(lean * 0.5 - 4, twist * 0.4, -side * 0.5, side * 0.006, up, back), ut=(lean * 0.5 - 6, twist * 0.6, -side * 0.5),
                 hd=(8 - lean * 0.35 + nod, -twist * 0.6, side * 0.55))


def clip_sit():
    return Clip("Ride_Sit", [K(0, sit(0, 0.03)), K(0.2, sit(-5, 0.12, 4, 3, 6)), K(0.4, sit(3, 0.0, 0, 0, -4)),
                             K(0.6, sit(-4, 0.1, -4, -3, 6)), K(0.8, sit(0, 0.03))],
                loop=True, floor=False, note="Holding on properly: left hand on the handle, right hand on the hat, jostled along.")


HOOK = ((0.2, 2.42, 0.5), (0.95, 2.35, -0.25))     # the left leg thrown over the saddle


def slip_pose(level, k=0.0, kick=0.0):
    """level 1..3 is how far down the bull's right side; k -1..1 is the struggle in it, kick swings the loose leg."""
    if level == 1:
        return rider(lt=(-6 + 3 * k, -4, -17 - 4 * k, 0.42, -0.12 + 0.05 * k, 0.05), ut=(-10, -6, 6 + 3 * k), hd=(8 + 4 * k, 10, 12),
                     legs={"L": ((-1.18, 1.0, -0.2), (-1.3, 1.85, -0.72)), "R": ((1.6, 0.5, -0.35 + 0.25 * kick), (1.75, 1.4, -0.7))})
    if level == 2:
        return rider(lt=(-8 + 3 * k, -6, -40 - 4 * k, 1.12, -0.5 + 0.06 * k, 0.08), ut=(-14, -8, 14 + 4 * k), hd=(12 + 5 * k, 14, 22),
                     legs={"L": ((-0.98, 1.72, 0.1), (-0.72, 2.55, -0.62)), "R": ((1.95, -0.1, -0.2 + 0.6 * kick), (2.1, 0.85, -0.45))},
                     elbow=(-0.1, 3.1, -1.0))
    return rider(lt=(-8 + 4 * k, -12, -48 - 4 * k, 1.7, -1.12 + 0.08 * k, -0.15), ut=(-12, -14, 24 + 5 * k), hd=(14 + 6 * k, 22, 14),
                 legs={"L": HOOK, "R": ((2.2, -1.35, 0.1 + 0.85 * kick), (2.2, -0.35, -0.3 + 0.2 * kick))}, elbow=(0.75, 2.95, -0.9))


def clip_slip(level):
    length = (0.8, 0.8, 0.64)[level - 1]
    f = lambda a, b: slip_pose(level, a, b)
    return Clip("Ride_Slip%d" % level, [K(0, f(0, 0)), K(length * 0.25, f(1, 1)), K(length * 0.5, f(0, 0)), K(length * 0.75, f(-1, -1)), K(length, f(0, 0))],
                loop=True, floor=False, note=("Tipping: still astride, sliding to the right.", "Half off: one leg dragging, clinging to the handle.",
                                              "Hanging off the side by one hand and a heel.")[level - 1])


def whip(name, wind, hit, after, note):
    """The rider a beat behind the bull."""
    return Clip(name, [K(0, sit()), K(0.27, sit(*wind), EASE_ACCEL), K(BUCK_HIT + 0.05, sit(*hit), EASE_SETTLE, markers=["Hit"]),
                       K(0.76, sit(*after)), K(BUCK_END, sit())], priority="Action2", floor=False, note=note)


def whips():
    # lean, up, twist, side, nod, back
    return [
        whip("Ride_WhipUp", (8, 0.0, 0, 0, 0), (-34, 0.08, 0, 0, 14, 0.1), (-12, 0.0, 0, 0, -8), "The bull rears: thrown back, so lean right over its neck."),
        whip("Ride_WhipDown", (-10, 0.0, 0, 0, 0), (34, 0.42, 0, 0, -16, 0.1), (8, 0.0, 0, 0, 12), "The bull kicks: lean well back, out of the saddle for a moment."),
        whip("Ride_WhipLeft", (0, 0, 6, 9, 0), (-4, 0.22, -16, -30, 6), (0, 0.02, 4, 8, 0), "Thrown to the rider's left."),
        whip("Ride_WhipRight", (0, 0, -6, -9, 0), (-4, 0.22, 16, 30, 6), (0, 0.02, -4, -8, 0), "Thrown to the rider's right."),
    ]


def clip_fall():
    # The game carries the root from the saddle to the mat in FALL_LAND seconds; from then on it stands there.
    start = slip_pose(3)
    fly = P(lt=(24, -20, -40, 0.5, -0.7, 0), ut=(10, 0, 0), hd=(-10, 0, 0), lua=(150, 0, -30), lla=(30, 0, 0), rua=(120, 0, 60), rla=(30, 0, 0),
            lul=(70, 0, -16), lll=(-40, 0, 0), rul=(40, 0, 16), rll=(-60, 0, 0))
    seat = P(lt=(18, 0, 0, 0, -2.0, 0.4), ut=(4, 0, 0), hd=(-14, 0, 0), lua=(-52, 0, -20), lla=(10, 0, 0), lh=(40, 0, 0),
             rua=(-52, 0, 20), rla=(10, 0, 0), rh=(40, 0, 0), lul=(84, 0, -12), lll=(-44, 0, 0), rul=(70, 0, 12), rll=(-14, 0, 0))
    seat = ground_on(seat, ["lt"], 0.05)
    for _ in range(2):
        seat = ik_leg(ik_leg(seat, "L", -1.05, sole(20), 20), "R", -1.35, sole(24), 24)
        seat = ground_on(seat, ["lul", "rul"], 0.02)
    seat = hand_to_ground(hand_to_ground(seat, "L", lo=-100, hi=-20), "R", lo=-100, hi=-20)
    dizzy = lambda a: add(seat, hd=(14, a * 14, a * 12), ut=(0, a * 4, 0))
    return Clip("Ride_Fall", [
        K(0, start, EASE_ACCEL), K(0.26, fly, EASE_ACCEL), K(0.55, seat, EASE_SETTLE, markers=["Thud"]), K(0.75, add(seat, hd=(-10, 0, 0))),
        K(1.05, dizzy(1)), K(1.4, dizzy(-1)), K(1.75, dizzy(0.8)), K(2.1, dizzy(0)), K(2.6, dizzy(0)),
    ], priority="Action3", floor=False, note="Loses the handle, sails off and lands sitting on the mat, seeing stars.")


def clip_win():
    def wave(a):
        """Hat off, swung in a circle overhead."""
        p = sit(10, 0.05, 0, -4 * math.sin(a), 8)
        c = (1.35 + 0.5 * math.cos(a), 5.75, -0.15 + 0.5 * math.sin(a))
        return solve(p, ARM["R"], ("RightHand", (0, -0.05, 0)), c, (1.9, 4.75, 0.0))
    keys = [K(0, sit()), K(0.18, sit(4), EASE_ACCEL, markers=["HatOff"])]
    for i in range(13):
        keys.append(K(0.42 + i * 0.13, wave(-math.pi / 2 + i * math.pi / 2), EASE_LINEAR))
    return Clip("Ride_Win", keys, priority="Action3", floor=False, note="Rode it out: hat off and round and round overhead.")


# ---------------------------------------------------------------------------
# Bull. body rx + = nose up, rz + = rolls to its left; head rx + = head up; jaw rx - = open; turn ry + = swings left
# ---------------------------------------------------------------------------
def B(**kw):
    p = {rig.ALIAS[k]: full(v) for k, v in kw.items()}
    if "BullPiston" in p and len(kw["piston"]) == 1:
        p["BullPiston"] = (0, 0, 0, 0, kw["piston"][0], 0)
    return p


MOVING = ["BullTurn", "BullPiston", "BullBody", "BullTail", "BullHead", "BullJaw"]
EYES = ["BullEyeL", "BullEyeR"]
WINGS, RINGS = ["BullWingL", "BullWingR"], ["BullOrbit", "BullHalo"]     # only some of World 2's bulls have these


def bull(name, keys, joints=MOVING, **kw):
    return Clip(name, keys, joints=joints, floor=False, **kw)


def bull_clips():
    out = []
    out.append(bull("Bull_Idle", [
        K(0, B()), K(0.9, B(head=(-4, 7, 0), tail=(0, 0, 14), body=(0.8, 0, 0))), K(1.8, B(head=(1, 0, 3), tail=(0, 0, -14))),
        K(2.7, B(head=(-5, -8, 0), tail=(0, 0, 14), body=(-0.8, 0, 0))), K(3.6, B(tail=(0, 0, -10))), K(4.2, B())],
        loop=True, priority="Idle", note="Waiting: looks about, swishes its cable of a tail."))
    look = lambda x, y: B(eyel=(y, -x, 0), eyer=(y, -x, 0))            # x + = its right, degrees
    keys, t = [], 0.0
    for x, y, hold in ((0, 0, 0.5), (26, 4, 0.7), (26, -14, 0.25), (-28, -4, 0.8), (-10, 16, 0.3), (24, 12, 0.5), (0, -12, 0.35), (-24, 10, 0.55), (0, 0, 0.3)):
        keys += [K(round(t, 3), look(x, y), rig.EASE_LINEAR), K(round(t + hold, 3), look(x, y), EASE_SETTLE)]
        t += hold + 0.11
    keys[-1].t = round(keys[-1].t, 3)
    out.append(bull("Bull_Eyes", keys, joints=EYES, loop=True, priority="Action", note="The red eyes dart about, on their own joints, whatever else is playing."))
    beat = lambda up, back: B(wingl=(0, back, -up), wingr=(0, -back, up))    # degrees up from how they were modelled, and swept back
    out.append(bull("Bull_Wings", [
        K(0, beat(0, 0)), K(0.55, beat(11, 3), EASE_ACCEL), K(0.95, beat(-9, -5), EASE_SETTLE), K(1.25, beat(-11, -3)), K(2.0, beat(4, 2)), K(2.4, beat(0, 0))],
        joints=WINGS, loop=True, priority="Action", note="A slow, heavy beat of the wings, on their own joints, whatever else is playing."))
    out.append(bull("Bull_Orbit", [K(3 * i, B(orbit=(0, 90 * i, 0), halo=(0, 0, 90 * i)), EASE_LINEAR) for i in range(5)],
        joints=RINGS, loop=True, priority="Action", note="What floats round a bull and the wheel behind its rider: once right round, evenly."))
    out.append(bull("Bull_Ride", [
        K(0, B(piston=(0.05,))), K(0.2, B(turn=(0, 5, 0), piston=(0.28,), body=(5, 0, 3), head=(-7, 4, 0), tail=(18, 0, 14), jaw=(-6, 0, 0))),
        K(0.4, B(piston=(0.0,), body=(-4, 0, 0), head=(6, 0, 0), tail=(-8, 0, 0))),
        K(0.6, B(turn=(0, -5, 0), piston=(0.28,), body=(5, 0, -3), head=(-7, -4, 0), tail=(18, 0, -14), jaw=(-6, 0, 0))), K(0.8, B(piston=(0.05,)))],
        loop=True, priority="Movement", note="Between bucks: a steady, bad-tempered trot."))

    def buck(name, wind, hit, after, note):
        return bull(name, [K(0, B()), K(0.27, B(**wind), EASE_ACCEL), K(BUCK_HIT, B(**hit), EASE_SETTLE, markers=["Hit"]),
                           K(0.74, B(**after)), K(BUCK_END, B())], priority="Action2", note=note)
    out += [
        buck("Bull_BuckUp", dict(piston=(-0.2,), body=(-9, 0, 0), head=(-10, 0, 0)),
             dict(piston=(0.5,), body=(25, 0, 0), head=(16, 0, 0), jaw=(-24, 0, 0), tail=(-30, 0, 0)),
             dict(piston=(-0.05,), body=(-6, 0, 0), head=(-12, 0, 0), tail=(20, 0, 0)), "Rears right up."),
        buck("Bull_BuckDown", dict(piston=(0.12,), body=(8, 0, 0), head=(8, 0, 0)),
             dict(piston=(0.42,), body=(-25, 0, 0), head=(-20, 0, 0), jaw=(-10, 0, 0), tail=(46, 0, 0)),
             dict(piston=(-0.1,), body=(6, 0, 0), head=(12, 0, 0), tail=(-12, 0, 0)), "Kicks its back end up."),
        buck("Bull_BuckLeft", dict(piston=(-0.12,), body=(0, 0, -7), turn=(0, -8, 0)),
             dict(piston=(0.36,), body=(4, 0, 23), turn=(0, 24, 0), head=(-6, 18, 0), jaw=(-16, 0, 0), tail=(10, 0, -34)),
             dict(piston=(0.0,), body=(0, 0, -6), turn=(0, 6, 0), head=(0, -8, 0), tail=(0, 0, 16)), "Rolls and swings to its left."),
        buck("Bull_BuckRight", dict(piston=(-0.12,), body=(0, 0, 7), turn=(0, 8, 0)),
             dict(piston=(0.36,), body=(4, 0, -23), turn=(0, -24, 0), head=(-6, -18, 0), jaw=(-16, 0, 0), tail=(10, 0, 34)),
             dict(piston=(0.0,), body=(0, 0, 6), turn=(0, -6, 0), head=(0, 8, 0), tail=(0, 0, -16)), "Rolls and swings to its right."),
    ]
    out.append(bull("Bull_Snort", [
        K(0, B()), K(0.3, B(head=(9, 0, 0), jaw=(-5, 0, 0), body=(3, 0, 0))), K(0.5, B(head=(-15, 6, 0), jaw=(-20, 0, 0), body=(-4, 0, 0), tail=(30, 0, 0)), markers=["Steam"]),
        K(0.68, B(head=(-13, -8, 4), jaw=(-17, 0, 0), body=(-4, 0, 0))), K(0.86, B(head=(-14, 8, -4), jaw=(-19, 0, 0), body=(-4, 0, 0))),
        K(1.04, B(head=(-12, -6, 3), jaw=(-13, 0, 0), body=(-3, 0, 0))), K(1.5, B())],
        joints=["BullBody", "BullHead", "BullJaw", "BullTail"], priority="Action3", note="An angry breath: head down, jaw open, steam at the Steam marker."))
    spin = [K(0, B(), EASE_ACCEL)]
    for i in range(1, 5):
        spin.append(K(0.15 + i * 0.22, B(turn=(0, 90 * i, 0), piston=(0.3 if i < 4 else 0.0,), body=(0, 0, 11 if i < 4 else 0), head=(-6 if i < 4 else 0, 14 if i < 4 else 0, 0), tail=(20 if i < 4 else 0, 0, 0)),
                      EASE_LINEAR if i < 3 else EASE_SETTLE))
    out.append(bull("Bull_Spin", spin, priority="Action2", note="Once right round, at the end of a step."))
    shake = [K(0, B(), EASE_LINEAR)]
    for i in range(1, 15):
        s, k = (-1) ** i, i / 14
        shake.append(K(round(i * 0.08, 3), B(turn=(0, s * 5 * k, 0), piston=(0.25 * k + 0.05 * s,), body=(3 * s * k, 0, 5 * s * k), head=(-10 * k, -7 * s * k, 0), jaw=(-16 * k, 0, 0)), EASE_LINEAR))
    for i in range(1, 9):                                              # winds up into a spin, sinking out of sight in the steam
        shake.append(K(round(1.12 + (i ** 0.8) * 0.16, 3), B(turn=(0, 90 * i, 0), piston=(0.3 - i * 0.075,), head=(-14, 0, 0), jaw=(-10, 0, 0)), EASE_LINEAR, markers=["Swap"] if i == 8 else []))
    end = shake[-1].t
    for i in range(1, 9):
        shake.append(K(round(end + (i ** 1.25) * 0.075, 3), B(turn=(0, 90 * i, 0), piston=(-0.3 + 0.04 * i,), head=(-14, 0, 0)), EASE_LINEAR if i < 8 else EASE_SETTLE))
    t = round(shake[-1].t, 3)
    up = dict(turn=(0, 0, 0))
    shake += [
        K(t + 0.18, B(piston=(-0.2,), body=(-9, 0, 0), head=(-14, 0, 0), **up), EASE_ACCEL),
        K(t + 0.44, B(piston=(0.55,), body=(26, 0, 0), head=(18, 0, 0), jaw=(-30, 0, 0), tail=(-30, 0, 0), **up), EASE_SETTLE, markers=["Roar"]),
        K(t + 0.56, B(piston=(0.52,), body=(24, 0, 2), head=(16, 8, 0), jaw=(-26, 0, 0), tail=(-24, 0, 12), **up)),
        K(t + 0.7, B(piston=(0.52,), body=(25, 0, -2), head=(17, -8, 0), jaw=(-30, 0, 0), tail=(-24, 0, -12), **up)),
        K(t + 1.0, B(piston=(0.0,), body=(-5, 0, 0), head=(-8, 0, 0), **up)), K(t + 1.35, B(**up)),
    ]
    out.append(bull("Bull_Change", shake, priority="Action4", note="The new look: shakes itself to bits, spins up (the parts change at Swap, in the steam), and rears up roaring."))
    return out


# ---------------------------------------------------------------------------
# Moves: a few bucks in one go
# ---------------------------------------------------------------------------
BEAT, LEAD, SETTLE = 0.5, 0.45, 0.55     # BullRig.luau has the first two too
STYLES = os.path.join(rig.ROOT, "src", "shared", "Training", "BullStyles.luau")


def move_list():
    """{id: (ways, beats, may be mirrored)}, from the game's own list. Ways are as the player sees them, L R U D."""
    text = open(STYLES, encoding="utf-8").read()
    out = {}
    for name, ways, beats, mirror in re.findall(r"^\t(\w+) = \{ says = [^\n]*?ways = \{ ([^}]*) \}, beats = \{ ([^}]*) \}, mirror = (\w+)", text, re.M):
        out[name] = (ways.split(", "), [float(b) for b in beats.split(",")], mirror == "true")
    return out


# How the bull stands as each buck of a move lands. L is the player's left, which is the bull's own right: the camera
# looks it in the face. k: how hard.
def bull_hit(way, k=1.0, roll=1.0, swing=1.0):
    if way == "U":
        return dict(piston=(0, 0, 0, 0, 0.5 * k, 0), body=(25 * k, 0, 0), head=(16 * k, 0, 0), jaw=(-24, 0, 0), tail=(-30, 0, 0))
    if way == "D":
        return dict(piston=(0, 0, 0, 0, 0.44 * k + max(0, k - 1), 0), body=(-25 * k, 0, 0), head=(-20 * k, 0, 0), jaw=(-10, 0, 0), tail=(46, 0, 0))
    s = -1 if way == "L" else 1
    return dict(piston=(0, 0, 0, -s * 0.25 * roll, 0.34 * k, 0), body=(4, 0, s * 23 * k * roll),
                turn=(0, s * 24 * k * swing, 0), head=(-6, s * 18 * k, 0), jaw=(-16, 0, 0), tail=(10, 0, -s * 34))


def rider_hit(way, k=1.0):
    """lean, up, twist, side, nod, back: a beat behind the bull, as in whips()."""
    return {"U": (-34 * k, 0.08, 0, 0, 14, 0.1), "D": (min(32, 30 * k), 0.28, 0, 0, -16, -0.05), "L": (-4, 0.22, 16 * k, 30 * k, 6, 0), "R": (-4, 0.22, -16 * k, -30 * k, 6, 0)}[way]


def turned(kw, degrees):
    """The same pose with the whole bull turned on its pole."""
    out = dict(kw)
    t = list(full(out.get("turn", (0,) * 6)))
    t[1] += degrees
    out["turn"] = tuple(t)
    return out


def flip(kw):
    out = {}
    for j, v in kw.items():
        v = full(v)
        out[j] = (v[0], -v[1], -v[2], -v[3], v[4], v[5])
    return out


def flip_rider(v):
    lean, up, twist, side, nod, back = v
    return (lean, up, -twist, -side, nod, back)


def move_keys(name, ways, beats):
    """([(t, bull pose, ease, markers)], [(t, rider's sit, ease, markers)]), not mirrored."""
    at = [LEAD + b * BEAT for b in beats]
    end = at[-1] + SETTLE
    low = dict(piston=(0, 0, 0, 0, -0.2, 0), body=(-4, 0, 0), head=(-12, 0, 0), jaw=(-6, 0, 0))     # crouched, about to go
    b, r = [(0, {}, EASE_SMOOTH, [])], [(0, (0,) * 6, EASE_SMOOTH, [])]

    def hit(i, pose, ride, ease=EASE_SETTLE):
        b.append((at[i], pose, ease, ["Hit"]))
        r.append((at[i] + 0.05, ride, ease, ["Hit"]))

    def between(t, pose, ride, ease=EASE_ACCEL):
        b.append((t, pose, ease, []))
        r.append((t + 0.04, ride, ease, []))

    mid = lambda i: (at[i] + at[i + 1]) / 2
    if name == "kick":            # both hind legs, twice, the second one higher
        between(0.24, dict(piston=(0, 0, 0, 0, 0.1, 0), body=(9, 0, 0), head=(10, 0, 0), tail=(-14, 0, 0)), (-12, 0, 0, 0, 0, 0))
        hit(0, bull_hit("D", 1.0), rider_hit("D", 0.85))
        between(mid(0), dict(piston=(0, 0, 0, 0, -0.2, 0), body=(4, 0, 0), head=(8, 0, 0), tail=(-10, 0, 0)), (-10, 0, 0, 0, 6, 0))
        hit(1, bull_hit("D", 1.35), rider_hit("D", 1.15))
    elif name == "sway":          # slow and wide, like a boat
        between(0.22, dict(body=(0, 0, 8), turn=(0, 6, 0), head=(-4, 6, 0)), (0, 0, -5, -8, 0, 0))
        hit(0, bull_hit("L", 0.9, roll=1.3, swing=0.6), rider_hit("L", 1.0))
        hit(1, bull_hit("R", 0.95, roll=1.35, swing=0.6), rider_hit("R", 1.05))
    elif name == "buck":          # as high as it goes
        between(0.24, dict(low, body=(-12, 0, 0), piston=(0, 0, 0, 0, -0.3, 0)), (10, 0, 0, 0, 0, 0))
        hit(0, bull_hit("U", 1.3), rider_hit("U", 1.0))
        hit(1, bull_hit("D", 1.3), rider_hit("D", 1.1))
        hit(2, bull_hit("U", 1.4), rider_hit("U", 1.0))
    elif name == "stop":          # two swings, then it digs in and stands there quivering, and kicks after all
        between(0.24, dict(body=(0, 0, 7), turn=(0, 8, 0)), (0, 0, -6, -9, 0, 0))
        hit(0, bull_hit("L"), rider_hit("L"))
        hit(1, bull_hit("R"), rider_hit("R"))
        dug = lambda q: dict(piston=(0, 0, 0, 0, -0.32, -0.3), body=(-9, 0, q), head=(-16, q * 2, 0), jaw=(-4, 0, 0), tail=(-6, 0, q * 4))
        gap = at[2] - at[1]
        between(at[1] + gap * 0.28, dug(0), (-30, 0.06, 0, 0, 16, 0), EASE_LINEAR)
        for i, q in enumerate((1.6, -1.6, 1.6)):
            b.append((at[1] + gap * (0.38 + 0.1 * i), dug(q), EASE_LINEAR if i < 2 else EASE_ACCEL, []))
        r.append((at[1] + gap * 0.62, (-14, 0.02, 0, 0, -6, 0), EASE_ACCEL, []))
        hit(2, bull_hit("D", 1.4), rider_hit("D", 1.2))
    elif name == "shake":         # like a wet dog: from its pole, the head the other way
        between(0.24, dict(low, turn=(0, 10, 0)), (0, 0, -6, -6, 0, 0))
        for i, way in enumerate(ways):
            k = 0.85 + 0.12 * i
            pose = bull_hit(way, k, roll=0.6, swing=1.35)
            s = -1 if way == "L" else 1
            pose["head"] = (-14, -s * 26, s * 14)
            hit(i, pose, tuple(x * f for x, f in zip(rider_hit(way, 0.8), (1, 0.6, 1.4, 1, 1, 1))))
    elif name in ("spin", "twister"):   # once round on its pole, a buck at each quarter; the twister snaps back
        between(0.24, dict(low, turn=(0, -16, 0)), (0, 0, 8, 6, 0, 0))
        angle = [60, 160, 260, 360] if name == "spin" else [60, 150, 240, 330, 200]
        for i, way in enumerate(ways):
            pose = turned(bull_hit(way, 0.8, roll=0.7, swing=0.0), angle[i])
            v = list(full(pose["body"]))
            v[2] += 9 if i < 3 else 0                                  # leans into the turn
            pose["body"] = tuple(v)
            ride = list(rider_hit(way, 0.75))
            ride[3] -= 8 if i < 3 else 0                               # and the rider is flung out of it
            hit(i, pose, tuple(ride), EASE_SMOOTH if i < len(ways) - 1 else EASE_SETTLE)
        rest = 360 if name == "spin" else 0
        if name == "twister":
            b.append((at[-1] + 0.26, turned(dict(piston=(0, 0, 0, 0, 0.1, 0), body=(3, 0, -8)), 80), EASE_SETTLE, []))
        b.append((end, dict(turn=(0, rest, 0)), EASE_SMOOTH, []))
        r.append((end, (0,) * 6, EASE_SMOOTH, []))
        return b, r
    elif name == "stampede":      # gallops on the spot: surges out to one side, rears, the other side, rears
        surge = lambda pose, z: dict(pose, piston=tuple(x + y for x, y in zip(full(pose["piston"]), (0, 0, 0, 0, 0, z))))
        between(0.24, dict(low, piston=(0, 0, 0, 0, -0.2, 0.35)), (-10, 0, 0, 0, 0, 0))
        for i, way in enumerate(ways):
            hit(i, surge(bull_hit(way, 1.0 if way != "U" else 1.1), -0.5 if way != "U" else 0.3), rider_hit(way, 0.95))
            if i == 1:
                between(mid(1), dict(low, piston=(0, 0, 0, 0, -0.25, 0.2)), (6, 0, 0, 0, 0, 0))
    b.append((at[-1] + 0.26, dict(piston=(0, 0, 0, 0, -0.08, 0), body=(-4 if ways[-1] == "U" else 5, 0, 0), head=(-6 if ways[-1] == "U" else 8, 0, 0)), EASE_SMOOTH, []))
    b.append((end, {}, EASE_SMOOTH, []))
    r.append((at[-1] + 0.32, (-8 if ways[-1] == "U" else 8, 0.02, 0, 0, 0, 0), EASE_SMOOTH, []))
    r.append((end + 0.05, (0,) * 6, EASE_SMOOTH, []))
    return b, r


def move_clips():
    bulls, riders = [], []
    for name, (ways, beats, mirror) in move_list().items():
        b, r = move_keys(name, ways, beats)
        for m in (False, True) if mirror else (False,):
            called = name.capitalize() + ("_M" if m else "")
            bulls.append(bull("Bull_Move_" + called, [K(round(t, 3), B(**(flip(p) if m else p)), e, markers=k, joint_ease={"turn": EASE_LINEAR} if name in ("spin", "twister") else None) for t, p, e, k in b], priority="Action3",
                              note="The bull's %s%s: a buck lands at each Hit." % (name, ", mirrored" if m else "")))
            riders.append(Clip("Ride_Move_" + called, [K(round(t, 3), sit(*(flip_rider(v) if m else v)), e, markers=k) for t, v, e, k in r], priority="Action3",
                               floor=False, note="The rider through the bull's %s%s." % (name, ", mirrored" if m else "")))
    bulls.append(bull("Bull_Warn", [
        K(0, B()), K(0.16, B(head=(12, 0, 0), jaw=(-6, 0, 0), tail=(-14, 0, 0))), K(0.34, B(head=(-24, 8, 0), jaw=(-22, 0, 0), tail=(34, 0, 16)), markers=["Steam"]),
        K(0.46, B(head=(-20, -10, 5), jaw=(-18, 0, 0), tail=(30, 0, -16))), K(0.58, B(head=(-22, 8, -5), jaw=(-16, 0, 0), tail=(26, 0, 12))), K(0.85, B())],
        joints=["BullHead", "BullJaw", "BullTail"], priority="Action4", note="A move is coming: tosses its head down and snorts, over whatever the body is doing."))
    return riders, bulls


def build():
    move_riders, move_bulls = move_clips()
    riders = [clip_sit(), clip_slip(1), clip_slip(2), clip_slip(3)] + whips() + [clip_fall(), clip_win()] + move_riders
    return riders, bull_clips() + move_bulls


def main():
    riders, bulls = build()
    for name, (parent, at) in BULL.items():                            # let the shared writer know the new joints
        rig.RIG[name] = (parent, at, (0, 0, 0), (1, 1, 1))
    rig.JOINTS = PLAYER_JOINTS + BULL_JOINTS
    for c in riders:
        c.joints = PLAYER_JOINTS
    text = rig.data_luau(riders + bulls).replace("chase_r15.py", "bull_rig.py").replace("The player chase clips", "The mechanical bull's clips and its rider's") \
        .replace("docs/CHASE.md, Animations", "docs/TRAINING.md")
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote", os.path.relpath(OUT, rig.ROOT))
    for c in riders + bulls:
        print("  %-15s %.2fs  %2d keys%s" % (c.name, c.length, len(c.keys), "  loop" if c.loop else ""))


if __name__ == "__main__":
    main()
