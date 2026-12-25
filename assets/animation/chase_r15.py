#!/usr/bin/env python3
"""Player (R15) animation clips for the wild-animal chase.

Writes every clip as key-pose data to src/shared/Chase/AnimationData.luau.
At runtime Shared.Chase.ClipBuilder turns that data into a normal Roblox
KeyframeSequence, which plays through the Animator and opens in Studio's
Animation Editor (see EditorSetup). Edits made in Studio live in
ReplicatedStorage.ChaseAnimationEdits and aren't touched by this script.
(.rbxmx files are git-ignored in this repo, which is why the clips ship as
Luau data.)

    python3 assets/animation/chase_r15.py            # write AnimationData.luau + AnimationInfo.luau
    python3 assets/animation/chase_r15.py --rbxmx    # also write .rbxmx files to assets/animation/rbxmx
    python3 assets/animation/chase_r15.py --preview  # also render contact sheets
    python3 assets/animation/chase_r15.py --preview Chase_Sprint   # one clip's sheet
    python3 assets/animation/chase_r15.py --report   # per-key foot heights, lowest part (+ flip check)
    python3 assets/animation/chase_r15.py --flipcheck  # limbs taking the long way round (see flipcheck)

Needs python3 (+ numpy and Pillow for --preview).

HOW TO EDIT A CLIP
------------------
Each clip is a function near the bottom (search "CLIPS"). A clip is a list of
keys:  K(time, pose, ease=..., markers=[...]).  A pose is a dict
    joint -> (rx, ry, rz)            rotation in degrees
    joint -> (rx, ry, rz, tx, ty, tz) rotation + translation in studs
Joint names use short aliases (see ALIAS): lt=LowerTorso, ut=UpperTorso,
hd=Head, lua/lla/lh = LeftUpperArm/LeftLowerArm/LeftHand, rua/rla/rh,
lul/lll/lf = LeftUpperLeg/LeftLowerLeg/LeftFoot, rul/rll/rf.
A joint missing from a pose is at rest (0,0,0) in that key.

Axes (each joint rotates in its parent part's axes; rest = T-less A pose,
arms hanging, standing straight):
    rx +  : swing a hanging limb FORWARD (hip/shoulder flexion)
            LowerLeg rx -  = bend the knee      LowerArm rx + = bend the elbow
            LowerTorso/UpperTorso rx - = lean forward    Head rx + = look up
            Foot rx + = toes up
    ry +  : turn left (seen from above). On an arm/leg: twist about its length.
    rz +  : tilt toward +X (the character's right). Left arm rz - / right arm
            rz + = raise the arm out to the side. Torso rz + = lean left.
    lt translation moves the whole body (ty - = crouch, tz - = forward).
Helpers: mirror(pose) swaps left/right; ik_leg(pose, "L"/"R", z, y, pitch)
sets the hip/knee/ankle so the ankle reaches (z forward-negative, y up) in
character space (ground is y=0, ankle is 0.15 above the sole) with the foot at
`pitch` degrees (toes up +); ground(pose, "LR") moves lt.ty so the lowest
foot touches the ground; arm_ik(pose, side, elbow, hand) places an arm by
elbow/hand targets (hands on hips). After a clip is built, floor_fix() adds
in-between keys wherever interpolation would push a foot or hand through the
ground (see FLOOR_TOLERANCE; Clip(..., floor=False) turns it off). Easing: each key's ease applies from that key to the
next one (Roblox semantics). EASE_* constants below.

Rotation math: Pose.CFrame = CFrame.new(t) * CFrame.Angles(rx, ry, rz)
(= Rx*Ry*Rz) becomes Motor6D.Transform; part1 = part0 * C0 * Transform * C1^-1.
The preview renderer uses exactly the same math and the same interpolation.
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DATA_PATH = os.path.join(ROOT, "src", "shared", "Chase", "AnimationData.luau")
RBXMX_DIR = os.path.join(ROOT, "assets", "animation", "rbxmx")
INFO_PATH = os.path.join(ROOT, "src", "shared", "Chase", "AnimationInfo.luau")
PREVIEW_DIR = os.path.join(ROOT, "assets", "previews")

# --------------------------------------------------------------------------
# R15 rig (blocky R15 proportions). Joint name = Part1 name.
#   parent, C0 position (in parent part), C1 position (in this part), part size
# Rotations of C0/C1 are identity on the standard R15 rig.
# --------------------------------------------------------------------------
RIG = {
    "LowerTorso":    ("HumanoidRootPart", (0, -1.0, 0), (0, -0.2, 0), (2, 0.4, 1)),
    "UpperTorso":    ("LowerTorso", (0, 0.2, 0), (0, -0.8, 0), (2, 1.6, 1)),
    "Head":          ("UpperTorso", (0, 0.8, 0), (0, -0.5, 0), (1.2, 1.2, 1.2)),
    "LeftUpperArm":  ("UpperTorso", (-1.0, 0.56, 0), (0.5, 0.39, 0), (1, 1.17, 1)),
    "LeftLowerArm":  ("LeftUpperArm", (0, -0.33, 0), (0, 0.26, 0), (1, 1.05, 1)),
    "LeftHand":      ("LeftLowerArm", (0, -0.5, 0), (0, 0.125, 0), (1, 0.3, 1)),
    "RightUpperArm": ("UpperTorso", (1.0, 0.56, 0), (-0.5, 0.39, 0), (1, 1.17, 1)),
    "RightLowerArm": ("RightUpperArm", (0, -0.33, 0), (0, 0.26, 0), (1, 1.05, 1)),
    "RightHand":     ("RightLowerArm", (0, -0.5, 0), (0, 0.125, 0), (1, 0.3, 1)),
    "LeftUpperLeg":  ("LowerTorso", (-0.5, -0.2, 0), (0, 0.42, 0), (1, 1.22, 1)),
    "LeftLowerLeg":  ("LeftUpperLeg", (0, -0.41, 0), (0, 0.47, 0), (1, 1.05, 1)),
    "LeftFoot":      ("LeftLowerLeg", (0, -0.55, 0), (0, 0.0, 0), (1, 0.3, 1)),
    "RightUpperLeg": ("LowerTorso", (0.5, -0.2, 0), (0, 0.42, 0), (1, 1.22, 1)),
    "RightLowerLeg": ("RightUpperLeg", (0, -0.41, 0), (0, 0.47, 0), (1, 1.05, 1)),
    "RightFoot":     ("RightLowerLeg", (0, -0.55, 0), (0, 0.0, 0), (1, 0.3, 1)),
}
JOINTS = list(RIG.keys())
HRP_POS = (0.0, 3.0, 0.0)  # HipHeight 2 + half the 2-stud root part
ANKLE_H = 0.15             # ankle height above the sole when the foot is flat
UPPER = ["UpperTorso", "Head", "LeftUpperArm", "LeftLowerArm", "LeftHand",
         "RightUpperArm", "RightLowerArm", "RightHand"]

ALIAS = {
    "lt": "LowerTorso", "ut": "UpperTorso", "hd": "Head",
    "lua": "LeftUpperArm", "lla": "LeftLowerArm", "lh": "LeftHand",
    "rua": "RightUpperArm", "rla": "RightLowerArm", "rh": "RightHand",
    "lul": "LeftUpperLeg", "lll": "LeftLowerLeg", "lf": "LeftFoot",
    "rul": "RightUpperLeg", "rll": "RightLowerLeg", "rf": "RightFoot",
}

# Enum values (create.roblox.com: PoseEasingStyle / PoseEasingDirection /
# AnimationPriority).
STYLE = {"Linear": 0, "Constant": 1, "Elastic": 2, "Cubic": 3, "Bounce": 4, "CubicV2": 5}
DIRECTION = {"In": 0, "Out": 1, "InOut": 2}
PRIORITY = {"Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4,
            "Action4": 5, "Core": 1000}

# Easing presets. CubicV2 follows TweenService (measured in the engine, a 0..1
# joint over 1 s: In = 0.02/0.12/0.42 at t = .25/.5/.75, a slow start; Out =
# 0.58/0.88/0.98, a fast start). The legacy styles (Cubic, Elastic, Bounce) are
# the reverse, which is all Roblox's PoseEasingDirection page describes.
EASE_SMOOTH = ("CubicV2", "InOut")
EASE_SETTLE = ("CubicV2", "Out")   # fast out of this key, eases into the next
EASE_ACCEL = ("CubicV2", "In")     # slow out of this key, snaps into the next
EASE_LINEAR = ("Linear", "In")
EASE_HOLD = ("Constant", "In")


# --------------------------------------------------------------------------
# Math
# --------------------------------------------------------------------------
def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat_vec(a, v):
    return (a[0][0] * v[0] + a[0][1] * v[1] + a[0][2] * v[2],
            a[1][0] * v[0] + a[1][1] * v[1] + a[1][2] * v[2],
            a[2][0] * v[0] + a[2][1] * v[1] + a[2][2] * v[2])


def angles(rx, ry, rz):
    """CFrame.Angles(rx, ry, rz) in degrees = Rx * Ry * Rz."""
    x, y, z = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return mat_mul(mat_mul(Rx, Ry), Rz)


def cf_mul(a, b):
    ra, pa = a
    rb, pb = b
    q = mat_vec(ra, pb)
    return (mat_mul(ra, rb), (pa[0] + q[0], pa[1] + q[1], pa[2] + q[2]))


def cf_pos(p):
    return ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], tuple(p))


def mat_to_quat(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s)
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        return (0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    if m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        return ((m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
    return ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s)


def quat_to_mat(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def slerp(a, b, t):
    d = sum(i * j for i, j in zip(a, b))
    if d < 0:
        b = tuple(-i for i in b)
        d = -d
    if d > 0.9995:
        r = tuple(i + (j - i) * t for i, j in zip(a, b))
    else:
        th = math.acos(d)
        s = math.sin(th)
        wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
        r = tuple(wa * i + wb * j for i, j in zip(a, b))
    n = math.sqrt(sum(i * i for i in r))
    return tuple(i / n for i in r)


def ease(style, direction, t):
    """Pose easing as Roblox applies it: CubicV2 'In' = slow start (like
    TweenService); the legacy styles are reversed ('Out' = slow start)."""
    if style == "Linear":
        return t
    if style == "Constant":
        return 0.0 if t < 1 else 1.0

    def fwd(x):  # the 'forward' curve: slow start
        if style in ("Cubic", "CubicV2"):
            return x ** 3
        if style == "Elastic":
            if x in (0, 1):
                return x
            return -(2 ** (10 * (x - 1))) * math.sin((x - 1.075) * 2 * math.pi / 0.3)
        if style == "Bounce":
            return 1 - bounce_out(1 - x)
        return x

    slow_start = "In" if style == "CubicV2" else "Out"
    if direction == slow_start:
        return fwd(t)
    if direction in ("In", "Out"):
        return 1 - fwd(1 - t)
    return fwd(2 * t) / 2 if t < 0.5 else 1 - fwd(2 - 2 * t) / 2


def bounce_out(x):
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


# --------------------------------------------------------------------------
# Poses and keys
# --------------------------------------------------------------------------
def full(v):
    v = tuple(v)
    return v + (0.0,) * (6 - len(v))


def P(**kw):
    """Build a pose from aliases: P(lt=(-10,0,0,0,-0.3,0), rua=(40,0,10))."""
    pose = {}
    for k, v in kw.items():
        pose[ALIAS.get(k, k)] = full(v)
    return pose


def merge(*poses, **kw):
    """Later poses/keywords override earlier ones (whole joint values)."""
    out = {}
    for p in poses:
        out.update({k: full(v) for k, v in p.items()})
    out.update(P(**kw))
    return out


def add(pose, **kw):
    """Add rotation/translation offsets to joints of a pose."""
    out = dict(pose)
    for k, v in kw.items():
        j = ALIAS.get(k, k)
        base = full(out.get(j, (0,) * 6))
        out[j] = tuple(a + b for a, b in zip(base, full(v)))
    return out


def lerp_pose(a, b, w):
    joints = set(a) | set(b)
    z = (0.0,) * 6
    return {j: tuple(x + (y - x) * w for x, y in zip(full(a.get(j, z)), full(b.get(j, z)))) for j in joints}


def swap_name(j):
    if j.startswith("Left"):
        return "Right" + j[4:]
    if j.startswith("Right"):
        return "Left" + j[5:]
    return j


def mirror(pose):
    out = {}
    for j, v in pose.items():
        rx, ry, rz, tx, ty, tz = full(v)
        out[swap_name(j)] = (rx, -ry, -rz, -tx, ty, tz)
    return out


def fk(pose):
    """World CFrame of every part for a pose dict (joint -> 6-tuple)."""
    world = {"HumanoidRootPart": cf_pos(HRP_POS)}
    for j in JOINTS:
        parent, c0, c1, _ = RIG[j]
        rx, ry, rz, tx, ty, tz = full(pose.get(j, (0,) * 6))
        T = (angles(rx, ry, rz), (tx, ty, tz))
        w = cf_mul(cf_mul(world[parent], cf_pos(c0)), T)
        world[j] = cf_mul(w, cf_pos((-c1[0], -c1[1], -c1[2])))
    return world


def part_corners(cf, size):
    R, p = cf
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                v = mat_vec(R, (sx * hx, sy * hy, sz * hz))
                out.append((p[0] + v[0], p[1] + v[1], p[2] + v[2]))
    return out


def vis_size(p):
    """Box drawn for a part in previews (limbs thinner than the 1-stud R15
    blocks so overlapping limbs stay readable; also used for ground checks)."""
    size = RIG[p][3]
    limb = "Arm" in p or "Leg" in p or "Hand" in p
    wf = 0.62 if limb else 0.9
    return (size[0] * wf, size[1] * (0.88 if limb else 0.95), size[2] * (wf if "Foot" not in p else 0.95))


def lowest(world, part):
    return min(c[1] for c in part_corners(world[part], vis_size(part)))


def foot_pitch(world, side):
    R = world[side + "Foot"][0]
    f = mat_vec(R, (0, 0, -1))
    return math.degrees(math.atan2(f[1], -f[2]))


def sole(pitch):
    """Ankle height that puts the lowest corner of a foot pitched `pitch`
    degrees exactly on the ground."""
    p = math.radians(abs(pitch))
    return round(ANKLE_H * math.cos(p) + 0.5 * 0.95 * math.sin(p), 3)


def ik_leg(pose, side, z, y=ANKLE_H, pitch=0.0, x=None):
    """Solve hip flexion + knee bend so the ankle lands at (z, y) in character
    space, then set the foot's rotation for `pitch`. Keeps the leg's ry/rz."""
    side = "Left" if side in ("L", "Left") else "Right"
    ul, ll, ft = side + "UpperLeg", side + "LowerLeg", side + "Foot"
    pose = dict(pose)
    a = full(pose.get(ul, (20, 0, 0)))
    b = full(pose.get(ll, (-40, 0, 0)))
    ua, lb = a[0] if a[0] != 0 else 20.0, b[0] if b[0] < -5 else -40.0

    def ankle(ua_, lb_):
        p = dict(pose)
        p[ul] = (ua_,) + a[1:]
        p[ll] = (lb_,) + b[1:]
        return fk(p)[ft][1]

    for _ in range(60):
        ay = ankle(ua, lb)
        ey, ez = ay[1] - y, ay[2] - z
        if abs(ey) + abs(ez) < 1e-4:
            break
        h = 0.05
        da, db = ankle(ua + h, lb), ankle(ua, lb + h)
        j11, j12 = (da[1] - ay[1]) / h, (db[1] - ay[1]) / h
        j21, j22 = (da[2] - ay[2]) / h, (db[2] - ay[2]) / h
        lam = 1e-4
        # damped least squares
        a11 = j11 * j11 + j21 * j21 + lam
        a12 = j11 * j12 + j21 * j22
        a22 = j12 * j12 + j22 * j22 + lam
        g1 = j11 * ey + j21 * ez
        g2 = j12 * ey + j22 * ez
        det = a11 * a22 - a12 * a12
        step_a = -(a22 * g1 - a12 * g2) / det
        step_b = -(-a12 * g1 + a11 * g2) / det
        mx = 15.0
        sc = max(1.0, abs(step_a) / mx, abs(step_b) / mx)
        ua = max(-100.0, min(140.0, ua + step_a / sc))
        lb = max(-155.0, min(-3.0, lb + step_b / sc))
    pose[ul] = (round(ua, 2),) + a[1:]
    pose[ll] = (round(lb, 2),) + b[1:]
    f = full(pose.get(ft, (0,) * 6))
    fr = f[0]
    for _ in range(3):
        pose[ft] = (fr,) + f[1:]
        fr += pitch - foot_pitch(fk(pose), side)
    pose[ft] = (round(fr, 2),) + f[1:]
    err = math.dist(fk(pose)[ft][1][1:], (y, z))
    if err > 0.03:
        print(f"  ! ik_leg {side} could not reach z={z} y={y} (off by {err:.2f})")
    return pose


def ground(pose, feet="LR", height=0.0):
    """Move lt.ty so the lowest point of the given foot/feet sits at `height`."""
    w = fk(pose)
    parts = [("Left" if f == "L" else "Right") + "Foot" for f in feet]
    m = min(lowest(w, p) for p in parts)
    lt = full(pose.get("LowerTorso", (0,) * 6))
    out = dict(pose)
    out["LowerTorso"] = lt[:4] + (round(lt[4] + height - m, 3),) + lt[5:]
    return out


class K:
    def __init__(self, t, pose, ease=EASE_SMOOTH, markers=(), joint_ease=None):
        self.t = t
        self.pose = {ALIAS.get(k, k): full(v) for k, v in pose.items()}
        self.ease = ease
        self.markers = list(markers)
        self.joint_ease = {ALIAS.get(k, k): v for k, v in (joint_ease or {}).items()}


class Clip:
    def __init__(self, name, keys, loop=False, priority="Action", joints=None,
                 ground_speed=None, note="", floor=True):
        self.name = name
        self.keys = sorted(keys, key=lambda k: k.t)
        self.loop = loop
        self.priority = priority
        self.joints = joints or JOINTS
        self.ground_speed = ground_speed
        self.note = note
        self.floor = floor
        self.inserted = 0
        self.route_inserted = 0

    @property
    def length(self):
        return self.keys[-1].t

    def sample(self, t):
        """Pose at time t, interpolated like Roblox (ease of the earlier key)."""
        keys = self.keys
        if t <= keys[0].t:
            return dict(keys[0].pose)
        if t >= keys[-1].t:
            return dict(keys[-1].pose)
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            if a.t <= t <= b.t:
                break
        u = (t - a.t) / (b.t - a.t) if b.t > a.t else 1.0
        out = {}
        for j in self.joints:
            va = full(a.pose.get(j, (0,) * 6))
            vb = full(b.pose.get(j, (0,) * 6))
            st, di = a.joint_ease.get(j, a.ease)
            w = ease(st, di, u)
            qa = mat_to_quat(angles(*va[:3]))
            qb = mat_to_quat(angles(*vb[:3]))
            q = slerp(qa, qb, w)
            out[j] = ("M", quat_to_mat(q), tuple(x + (y - x) * w for x, y in zip(va[3:], vb[3:])))
        return out


def fk_sample(pose):
    """FK for a sampled pose whose entries may be ('M', matrix, translation)."""
    world = {"HumanoidRootPart": cf_pos(HRP_POS)}
    for j in JOINTS:
        parent, c0, c1, _ = RIG[j]
        v = pose.get(j)
        if v is None:
            T = cf_pos((0, 0, 0))
        elif v[0] == "M":
            T = (v[1], v[2])
        else:
            v = full(v)
            T = (angles(*v[:3]), v[3:])
        w = cf_mul(cf_mul(world[parent], cf_pos(c0)), T)
        world[j] = cf_mul(w, cf_pos((-c1[0], -c1[1], -c1[2])))
    return world


# ==========================================================================
# CLIPS
# ==========================================================================
# ---- shared poses -------------------------------------------------------

# Sprint cycle: 0.6 s, two steps. Step 1 (right foot stance) is authored, step
# 2 is its mirror. Stance is short (0.13 s of each 0.3 s step) for a real
# sprint with a big flight phase.
SPRINT_LEN = 0.6
STEP = SPRINT_LEN / 2
# Right foot during its stance (character space, -z = forward). The planted
# foot slides back at exactly ground speed between these targets.
STANCE = [  # (time, z, ankle y, foot pitch)
    (0.000, -0.85, sole(3), 3),
    (0.0325, -0.415, sole(2), 2),
    (0.065, 0.02, sole(0), 0),
    (0.0975, 0.46, sole(-12), -12),
    (0.130, 0.90, sole(-40), -40),
]
SPRINT_SPEED = (STANCE[-1][1] - STANCE[0][1]) / (STANCE[-1][0] - STANCE[0][0])

# Right-leg swing (thigh rx, shin rx, foot rx) for the rest of the cycle; the
# left leg uses these values shifted by half a cycle.
SWING_R = {
    0.3325: (46, -130, -7),
    0.3975: (82, -114, 2),
    0.200: (-26, -76, -30),
    0.260: (-6, -118, -24),
    0.300: (28, -132, -12),
    0.365: (68, -122, -2),
    0.430: (96, -104, 6),
    0.500: (88, -62, 10),
    0.560: (60, -28, 4),
}
# Root height (lt.ty) per key of a step; lowest at mid-stance, highest in flight.
SPRINT_TY = {0.000: -0.26, 0.0325: -0.42, 0.065: -0.50, 0.0975: -0.38, 0.130: -0.18, 0.200: 0.06, 0.260: -0.04}
# Pelvis yaw (ry) per key (+ = right hip forward) and the torso's counter-twist.
PELVIS_RY = {0.000: 9, 0.0325: 7, 0.065: 4, 0.0975: 0.5, 0.130: -3, 0.200: -8, 0.260: -9.5}
CHEST_RY = {0.000: -14, 0.0325: -12.5, 0.065: -10, 0.0975: -6, 0.130: -2, 0.200: 9, 0.260: 14}
PELVIS_RZ = {0.000: 1, 0.0325: 3, 0.065: 4, 0.0975: 3, 0.130: 2, 0.200: -1, 0.260: -1}
# Arms: (upper rx, lower rx) left / right. Right arm forward when left leg forward.
ARM_L = {0.000: (58, 96), 0.0325: (46, 93), 0.065: (30, 88), 0.0975: (8, 80), 0.130: (-16, 72), 0.200: (-56, 58), 0.260: (-66, 54)}
ARM_R = {0.000: (-62, 56), 0.0325: (-53, 58), 0.065: (-40, 62), 0.0975: (-14, 70), 0.130: (16, 80), 0.200: (58, 94), 0.260: (68, 100)}
# Head pitch counters the body lean; a small nod lags behind the root bob.
# Bigger, more aggressive pump than a real sprinter.
# Forward pump big, backswing small: a hand thrown out behind the body at
# shoulder height reads as the arms flying backwards (Alex), so the upper arm
# goes back at most ~35 degrees.
ARM_BACK = 0.45


def _pump(u):
    return round(u * 1.25 if u > 0 else u * ARM_BACK, 1)


ARM_L = {t: (_pump(u), l) for t, (u, l) in ARM_L.items()}
ARM_R = {t: (_pump(u), l) for t, (u, l) in ARM_R.items()}
HEAD_RX = {0.000: 16, 0.0325: 14, 0.065: 13, 0.0975: 14, 0.130: 15, 0.200: 18, 0.260: 17}


def sprint_step_pose(t, lean_lt=-16.0, lean_ut=-10.0, arm_l=None, arm_r=None,
                     head_extra=0.0, chest_extra=0.0):
    """Pose of the first (right-stance) step of the sprint at key time t."""
    arm_l = arm_l or ARM_L
    arm_r = arm_r or ARM_R
    ty = SPRINT_TY[t]
    lean = lean_lt + (-2.0 if t == 0.130 else 0.0)
    pose = P(
        lt=(lean, PELVIS_RY[t], PELVIS_RZ[t], 0, ty, 0),
        ut=(lean_ut, CHEST_RY[t] + chest_extra, -PELVIS_RZ[t] * 0.8),
        hd=(HEAD_RX[t] + head_extra - (lean_lt + lean_ut + 21), -(PELVIS_RY[t] + CHEST_RY[t]) * 0.8, 0),
        lua=(arm_l[t][0], 0, 6 if arm_l[t][0] > 0 else -4),
        lla=(arm_l[t][1], 0, 0),
        lh=(-8, 0, 0),
        rua=(arm_r[t][0], 0, -6 if arm_r[t][0] > 0 else 4),
        rla=(arm_r[t][1], 0, 0),
        rh=(-8, 0, 0),
    )
    # left leg = right leg half a cycle later
    tl = round(t + STEP, 4)
    th, sh, fo = SWING_R[tl]
    pose["LeftUpperLeg"] = full((th, 0, -2))
    pose["LeftLowerLeg"] = full((sh, 0, 0))
    pose["LeftFoot"] = full((fo, 0, 0))
    # right leg: stance via IK, or swing
    st = [s for s in STANCE if abs(s[0] - t) < 1e-6]
    if st:
        _, z, y, pitch = st[0]
        pose["RightUpperLeg"] = full((20, 0, 2))
        pose = ik_leg(pose, "R", z, y, pitch)
    else:
        th, sh, fo = SWING_R[t]
        pose["RightUpperLeg"] = full((th, 0, 2))
        pose["RightLowerLeg"] = full((sh, 0, 0))
        pose["RightFoot"] = full((fo, 0, 0))
    return pose


def sprint_keys(**kw):
    """Both steps of a sprint cycle as K list (second step mirrored)."""
    times = [0.000, 0.0325, 0.065, 0.0975, 0.130, 0.200, 0.260]
    poses = [sprint_step_pose(t, **{k: v for k, v in kw.items() if k not in ("arm_override",)}) for t in times]
    keys = []
    for t, p in zip(times, poses):
        keys.append(K(t, p, EASE_LINEAR, ["FootR"] if t == 0 else [],
                      joint_ease=arm_ease()))
    for t, p in zip(times, poses):
        keys.append(K(round(t + STEP, 4), mirror(p), EASE_LINEAR, ["FootL"] if t == 0 else [],
                      joint_ease=arm_ease()))
    keys.append(K(SPRINT_LEN, poses[0], EASE_LINEAR, joint_ease=arm_ease()))
    return keys


ARMS_LINEAR = {j: EASE_LINEAR for j in ("LeftUpperArm", "LeftLowerArm", "LeftHand",
                                         "RightUpperArm", "RightLowerArm", "RightHand")}


def arm_ease():
    # Arms and head swing like pendulums: smooth in/out between the keys.
    return {j: EASE_SMOOTH for j in UPPER}


def sprint_lead_in():
    """Right-foot stance of the sprint (keys 0 .. 0.13) for clips that start
    from Sprint at time 0 (Dive, Leap)."""
    sp = CLIPS_CACHE["Chase_Sprint"]
    out = []
    for k in sp.keys:
        if k.t <= 0.13 + 1e-6:
            out.append(K(k.t, dict(k.pose), k.ease, ["FootR"] if k.t == 0 else [], dict(k.joint_ease)))
    out[-1].ease = EASE_SMOOTH
    out[-1].joint_ease = {}
    return out


def sprint_pose_at(t):
    """Exact sprint key pose at a key time of the cycle (0, 0.065, ... 0.56)."""
    for k in CLIPS_CACHE["Chase_Sprint"].keys:
        if abs(k.t - t) < 1e-6:
            return dict(k.pose)
    raise KeyError(t)


CLIPS_CACHE = {}


# ---- clips --------------------------------------------------------------
# Style: anime / action-movie. Extreme, readable silhouettes; held key poses
# with fast transitions between them (EASE_SETTLE = snap out of a key,
# EASE_ACCEL = slow anticipation then snap into the next); overshoot keys.

def ground_on(pose, parts, height=0.0):
    """Move lt.ty so the lowest point of the given parts sits at `height`."""
    w = fk(pose)
    m = min(lowest(w, ALIAS.get(p, p)) for p in parts)
    lt = full(pose.get("LowerTorso", (0,) * 6))
    out = dict(pose)
    out["LowerTorso"] = lt[:4] + (round(lt[4] + height - m, 3),) + lt[5:]
    return out


def hand_to_ground(pose, side, height=0.02, lo=-40.0, hi=140.0):
    """Swing the upper arm (rx) so the hand's lowest point sits at `height`."""
    side = "Left" if side in ("L", "Left") else "Right"
    ua = side + "UpperArm"
    v = full(pose.get(ua, (0,) * 6))
    best = None
    rx = lo
    while rx <= hi:
        p = dict(pose)
        p[ua] = (rx,) + v[1:]
        d = abs(lowest(fk(p), side + "Hand") - height)
        if best is None or d < best[0]:
            best = (d, rx)
        rx += 1.0
    out = dict(pose)
    out[ua] = (best[1],) + v[1:]
    return out


def clip_sprint():
    return Clip("Chase_Sprint", sprint_keys(), loop=True, priority="Action",
                ground_speed=SPRINT_SPEED,
                note="Full sprint, one stride cycle (right contact at 0, left at 0.3). ~26 degree lean, big arm pump.")


def clip_sprint_b():
    # Hard forward lean, chin forward, the same arm pump as Chase_Sprint (the
    # old swept-back "ninja" arms read as arms flying backwards). Same legs,
    # cycle and ground speed as Chase_Sprint.
    keys = sprint_keys(lean_lt=-22.0, lean_ut=-18.0, head_extra=8.0)
    out = []
    for k in keys:
        p = dict(k.pose)
        ut = full(p["UpperTorso"])
        p["UpperTorso"] = (ut[0], ut[1] * 0.5) + ut[2:]
        hd = full(p["Head"])
        p["Head"] = (hd[0], hd[1] * 0.4) + hd[2:]
        out.append(K(k.t, p, k.ease, k.markers, k.joint_ease))
    return Clip("Chase_Sprint_B", out, loop=True, priority="Action",
                ground_speed=SPRINT_SPEED,
                note="Sprint variation: ~40 degree lean, chin forward, the same arm pump.")


# The fighter's "ready" stance that Notice ends on and Launch starts from:
# deep lunge, left foot forward, right leg stretched back on the toes, right
# hand clawing toward the animal, left arm swept back, head low, eyes forward.
def ready_pose(power=0.0, breath=0.0):
    p = P(
        lt=(-26 - 5 * power, -18, 4, 0, -0.56 - 0.08 * power + 0.05 * breath, 0),
        ut=(-14 - 4 * power + 5 * breath, 32 + 4 * power, -6),
        hd=(40 + 9 * power - 4 * breath, -16 - 2 * power, 4),
        lua=(-34 - 4 * power + 4 * breath, -10, -30 - 4 * breath), lla=(60, 0, 0), lh=(-16, 0, 0),  # back hand kept close
        rua=(146 + 4 * power - 4 * breath, 14, 8), rla=(22 + 6 * power, 0, 0), rh=(34, 0, 0),
    )
    p["LeftUpperLeg"] = full((70, 0, -10))
    p["RightUpperLeg"] = full((-10, 0, 10))
    p = ik_leg(p, "L", -1.25, ANKLE_H, 0)
    p = ik_leg(p, "R", 1.6, sole(-50), -50)
    return p


def clip_notice():
    neutral = P()
    # Startle: a little hop, shoulders and hands jump up, head snaps back.
    jump = stand(lt=(8, 0, 0), ut=(12, 0, 0), hd=(22, 0, 0),
                 lua=(30, 0, -52), lla=(86, 0, 0), lh=(0, 0, -20),
                 rua=(30, 0, 52), rla=(86, 0, 0), rh=(0, 0, 20))
    jump = add(jump, lt=(0, 0, 0, 0, 0.16, 0))
    jump2 = add(jump, lt=(1, 0, 0, 0, 0.03, 0), ut=(2, 0, 0), hd=(3, 0, 0), lua=(4, 0, -4), rua=(4, 0, 4))
    # Head snaps onto the animal; body starts to turn and drop.
    snap = P(lt=(-12, -10, 2, 0, -0.25, 0), ut=(-8, 20, 0), hd=(10, -14, 0),
             lua=(-34, 0, -26), lla=(50, 0, 0), rua=(76, 8, 10), rla=(56, 0, 0))
    snap["LeftUpperLeg"] = full((28, 0, -8))
    snap["RightUpperLeg"] = full((4, 0, 8))
    snap = ik_leg(ik_leg(snap, "L", -0.7, ANKLE_H, 0), "R", 0.7, sole(-25), -25)
    keys = [
        K(0.00, neutral, EASE_SETTLE),
        K(0.07, jump, EASE_SETTLE),
        K(0.20, jump2, EASE_ACCEL),
        K(0.26, snap, EASE_SETTLE),
        K(0.36, ready_pose(1.8), EASE_SMOOTH),        # overshoot, deep
        K(0.56, ready_pose(0.3), EASE_SMOOTH),
        K(0.90, ready_pose(0.5, breath=1.0), EASE_SMOOTH),   # power-up breathing
        K(1.20, ready_pose(0.7), EASE_SMOOTH),
        K(1.50, ready_pose(1.0), EASE_SMOOTH, markers=["Ready"]),
    ]
    return Clip("Chase_Notice", keys, priority="Action",
                note="Spots the animal: startled hop, head snap, drops into a fighter's lunge (hand clawing at "
                     "the animal), coils tighter while breathing. Holds the last key.")


def clip_launch():
    start = ready_pose(1.0)
    sink = ready_pose(1.8)
    sink = add(sink, rua=(-30, 0, 0), lua=(10, 0, 0), ut=(-4, 0, 0))  # rua stays far forward (146 - 30)
    # Explosion: body tips nearly horizontal, front (left) leg drives off,
    # right knee punches forward, arms whip.
    explode = P(lt=(-62, -6, 0, 0, -0.42, 0), ut=(-6, 8, 0), hd=(64, -4, 0),
                lua=(76, 0, -10), lla=(86, 0, 0), lh=(-10, 0, 0),
                rua=(-28, 0, 20), rla=(60, 0, 0), rh=(-10, 0, 0),
                rul=(118, 0, 6), rll=(-124, 0, 0), rf=(-20, 0, 0))
    explode["LeftUpperLeg"] = full((10, 0, -4))
    explode = ik_leg(explode, "L", 0.7, sole(-30), -30)
    # Stretch (held 2 frames): fully extended push leg, nearly horizontal.
    stretch = P(lt=(-70, -8, 0, 0, -0.42, 0), ut=(-4, 10, 0), hd=(70, -4, 0),
                lua=(96, 0, -12), lla=(70, 0, 0), lh=(-10, 0, 0),
                rua=(-30, 0, 22), rla=(56, 0, 0), rh=(-10, 0, 0),
                rul=(124, 0, 6), rll=(-100, 0, 0), rf=(-14, 0, 0))
    stretch["LeftUpperLeg"] = full((-10, 0, -4))
    stretch = ik_leg(stretch, "L", 1.5, sole(-60), -60)
    stretch2 = add(stretch, lt=(-2, 0, 0, 0, 0.03, 0))
    stretch2 = ik_leg(stretch2, "L", 1.56, sole(-70), -70)
    # Huge first stride in the air: right leg reaching far forward.
    stride = P(lt=(-40, 6, 0, 0, -0.12, 0), ut=(-10, -12, 0), hd=(46, 5, 0),
               lua=(70, 0, 6), lla=(96, 0, 0), lh=(-8, 0, 0),
               rua=(-34, 0, 6), rla=(62, 0, 0), rh=(-8, 0, 0),
               rul=(92, 0, 2), rll=(-34, 0, 0), rf=(4, 0, 0),
               lul=(-14, 0, -2), lll=(-110, 0, 0), lf=(-26, 0, 0))
    end = sprint_pose_at(0.0)
    keys = [
        K(0.00, start, EASE_ACCEL),
        K(0.06, sink, EASE_SETTLE, markers=["FootL"], joint_ease=ARMS_LINEAR),
        K(0.11, explode, EASE_LINEAR),
        K(0.15, stretch, EASE_LINEAR),
        K(0.19, stretch2, EASE_SMOOTH),
        K(0.31, stride, EASE_ACCEL),
        K(0.42, end, EASE_LINEAR, markers=["FootR"]),
    ]
    return Clip("Chase_Launch", keys, priority="Action",
                note="Explosive start from the Notice stance: sink, body almost horizontal for a held stretch, "
                     "huge first stride. Ends on Chase_Sprint's first key (right foot contact), so start "
                     "Sprint at TimePosition 0.")


def clip_boost():
    base = P(ut=(-8, 0, 0), hd=(14, 0, 0), lua=(0, 0, -4), lla=(72, 0, 0), rua=(0, 0, 4), rla=(72, 0, 0))
    gather = P(ut=(-2, 12, 0), hd=(8, -8, 0),
               lua=(-64, 0, -10), lla=(84, 0, 0), rua=(44, 0, 8), rla=(116, 0, 0))
    # Pump amplitude kept under 180 degrees per swing (+86 / -74): a bigger
    # swing makes Roblox's shortest-way interpolation throw the arms up over
    # the head and round the back instead of down past the hips.
    surge1 = P(ut=(-32, -18, 0), hd=(40, 12, 0),
               lua=(86, 0, 8), lla=(100, 0, 0), lh=(-20, 0, 0),
               rua=(-74, 0, 18), rla=(28, 0, 0), rh=(-20, 0, 0))
    surge1b = add(surge1, ut=(-2, -2, 0), lua=(4, 0, 0), rua=(-4, 0, 0))
    surge2 = P(ut=(-34, 18, 0), hd=(42, -12, 0),
               lua=(-74, 0, -18), lla=(28, 0, 0), lh=(-20, 0, 0),
               rua=(86, 0, -8), rla=(100, 0, 0), rh=(-20, 0, 0))
    surge2b = add(surge2, ut=(-2, 2, 0), lua=(-4, 0, 0), rua=(4, 0, 0))
    follow = P(ut=(-18, -6, 0), hd=(24, 4, 0),
               lua=(50, 0, 4), lla=(88, 0, 0), rua=(-44, 0, 6), rla=(62, 0, 0))
    keys = [
        K(0.00, base, EASE_ACCEL),
        K(0.03, gather, EASE_SETTLE, joint_ease=ARMS_LINEAR),
        K(0.07, surge1, EASE_LINEAR),
        K(0.12, surge1b, EASE_SETTLE, joint_ease=ARMS_LINEAR),
        K(0.17, surge2, EASE_LINEAR),
        K(0.24, surge2b, EASE_SMOOTH),
        K(0.32, follow, EASE_SMOOTH),
        K(0.42, base, EASE_SMOOTH),
    ]
    return Clip("Chase_Boost", keys, priority="Action2", joints=UPPER,
                note="Upper-body burst layered over the sprint: two snapping piston pumps. Starts/ends on the "
                     "sprint's average upper-body pose (not identity: a higher-priority track replaces, "
                     "not adds to, lower ones).")


DASH_RESUME = 0.3


def clip_dash():
    start = sprint_pose_at(0.0)
    # 1 frame of crouch on the planted right foot.
    crouch = P(lt=(-36, 8, 0, 0, -0.8, 0), ut=(-14, -12, 0), hd=(50, 4, 0),
               lua=(46, 0, -10), lla=(110, 0, 0), rua=(-44, 0, 10), rla=(84, 0, 0),
               lul=(76, 0, -4), lll=(-126, 0, 0), lf=(-10, 0, 0))
    crouch["RightUpperLeg"] = full((56, 0, 4))
    crouch = ik_leg(crouch, "R", -0.05, ANKLE_H, 0)
    # The dash: a long, low horizontal streak. Right leg stretched back,
    # left knee tucked forward, arms swept straight back.
    dash = P(lt=(-74, 4, 0, 0, -0.47, -0.2), ut=(-8, -4, 0), hd=(78, 0, 0),
             lua=(-14, 4, -20), lla=(6, 0, 0), lh=(-20, 0, 0),
             rua=(-14, -4, 20), rla=(6, 0, 0), rh=(-20, 0, 0),
             lul=(124, 0, -4), lll=(-112, 0, 0), lf=(-20, 0, 0),
             rul=(-6, 0, 4), rll=(-4, 0, 0), rf=(-54, 0, 0))
    dash2 = add(dash, lt=(-4, 0, 0, 0, -0.03, -0.35), ut=(-2, 0, 0), hd=(4, 0, 0),
                lua=(-6, 0, -4), rua=(-6, 0, 4), lul=(4, 0, 0))
    # Pop back up: left leg reaches for the next contact.
    reach = P(lt=(-36, -6, 0, 0, -0.18, -0.1), ut=(-10, 10, 0), hd=(40, -4, 0),
              lua=(-64, 0, -6), lla=(56, 0, 0), rua=(70, 0, 6), rla=(96, 0, 0),
              lul=(70, 0, -2), lll=(-34, 0, 0), lf=(4, 0, 0),
              rul=(-18, 0, 2), rll=(-112, 0, 0), rf=(-22, 0, 0))
    end = sprint_pose_at(DASH_RESUME)
    keys = [
        K(0.00, start, EASE_SETTLE),
        K(0.04, crouch, EASE_ACCEL, markers=["FootR"]),
        K(0.08, dash, EASE_LINEAR),
        K(0.23, dash2, EASE_SMOOTH),
        K(0.32, reach, EASE_SMOOTH),
        K(0.40, end, EASE_LINEAR, markers=["FootL"]),
    ]
    return Clip("Chase_Dash", keys, priority="Action2",
                note="Perfect-hit burst: 1-frame crouch, long low horizontal dash, snaps back into the sprint. "
                     "Ends on Chase_Sprint's key at 0.3 (left contact): resume Sprint at TimePosition 0.3.")


def clip_stumble():
    start = sprint_pose_at(0.0)
    # Left toe snags behind; head whips back, both arms fly up.
    snag = P(lt=(-26, 6, 6, 0, -0.32, 0), ut=(12, -10, -4), hd=(34, 10, 6),
             lua=(150, -10, -44), lla=(30, 0, 0), lh=(0, 0, -20),
             rua=(140, 10, 54), rla=(40, 0, 0), rh=(0, 0, 20),
             lul=(-30, 0, -2))
    snag["RightUpperLeg"] = full((14, 0, 4))
    snag = ik_leg(snag, "R", -0.1, ANKLE_H, 0)
    snag = ik_leg(snag, "L", 1.0, sole(-60), -60)
    # Lurch: pitches way over, right foot slaps forward, arms windmill.
    lurch = P(lt=(-50, -8, 10, 0, -0.55, -0.1), ut=(-16, 14, -8), hd=(64, -10, 10),
              lua=(176, -20, -60), lla=(20, 0, 0), lh=(0, 0, -20),
              rua=(-70, 20, 100), rla=(30, 0, 0), rh=(0, 0, 20),
              lul=(-40, 0, -10), lll=(-70, 0, 0), lf=(-40, 0, 0))
    lurch["RightUpperLeg"] = full((60, 0, 8))
    lurch = ik_leg(lurch, "R", -1.1, ANKLE_H, 8)
    # Cartoon scramble in the air: legs cycling, arms the other way round.
    scramble = P(lt=(-34, 10, -10, 0, 0.12, 0), ut=(-8, -18, 12), hd=(48, 14, -12),
                 lua=(-70, 10, -110), lla=(40, 0, 0), lh=(0, 0, -20),
                 rua=(172, -10, 40), rla=(20, 0, 0), rh=(0, 0, 20),
                 lul=(84, 0, -10), lll=(-120, 0, 0), lf=(-10, 0, 0),
                 rul=(-30, 0, 10), rll=(-96, 0, 0), rf=(-30, 0, 0))
    # Big catch step with the left: arms thrown out wide to balance.
    catch = P(lt=(-26, 6, -6, 0, -0.72, 0), ut=(-8, -10, 8), hd=(36, 8, -8),
              lua=(50, 0, -104), lla=(16, 0, 0), lh=(0, 0, -20),
              rua=(20, 0, 108), rla=(16, 0, 0), rh=(0, 0, 20),
              rul=(-34, 0, 6), rll=(-40, 0, 0), rf=(-30, 0, 0))
    catch["LeftUpperLeg"] = full((50, 0, -8))
    catch = ik_leg(catch, "L", -1.2, ANKLE_H, 8)
    recover = P(lt=(-20, 6, 2, 0, -0.42, 0), ut=(-8, -10, 0), hd=(26, 4, 0),
                lua=(40, 0, -36), lla=(70, 0, 0),
                rua=(-10, 0, 44), rla=(60, 0, 0),
                lul=(-20, 0, -2), lll=(-60, 0, 0), lf=(-26, 0, 0))
    recover["RightUpperLeg"] = full((30, 0, 4))
    recover = ik_leg(recover, "R", -0.7, ANKLE_H, 4)
    flight = lerp_pose(recover, sprint_pose_at(0.26), 0.6)
    flight = merge(flight, P(lt=(-14, -6, -1, 0, -0.1, 0)))
    end = sprint_pose_at(0.3)
    keys = [
        K(0.00, start, EASE_SETTLE, markers=["FootR"]),
        K(0.08, snag, EASE_SETTLE),
        K(0.18, lurch, EASE_SETTLE, markers=["FootR"]),
        K(0.30, scramble, EASE_SMOOTH),
        K(0.41, catch, EASE_SETTLE, markers=["FootL"]),
        K(0.53, recover, EASE_SMOOTH, markers=["FootR"]),
        K(0.64, flight, EASE_SMOOTH),
        K(0.75, end, EASE_LINEAR, markers=["FootL"]),
    ]
    return Clip("Chase_Stumble", keys, priority="Action2",
                note="Slapstick trip: toe snags, head whips, arms windmill, legs scramble in the air, big catch "
                     "step, recovers. Starts on Sprint at time 0 and ends on Sprint at time 0.3 (left contact): "
                     "resume Sprint at TimePosition 0.3.")


# Hanging on to the animal: leaning back against the pull, arms clamped
# forward around its neck/flank at chest height, head down.
HOLD_UPPER = P(
    ut=(-6, 0, 0),
    hd=(-12, 0, 0),
    lua=(62, -38, 12), lla=(50, 0, 0), lh=(0, 0, 20),
    rua=(62, 38, -12), rla=(50, 0, 0), rh=(0, 0, -20),
)


def hold_legs(pose, phase):
    """Skidding steps. phase in {0, 1}: 0 = right foot planting in front."""
    p = dict(pose)
    if phase == 0:
        p["RightUpperLeg"] = full((40, 0, 4))
        p = ik_leg(p, "R", -1.05, sole(18), 18)   # heel digging in
        p["LeftUpperLeg"] = full((10, 0, -4))
        p = ik_leg(p, "L", -0.35, 0.40, -10)
    else:
        p["RightUpperLeg"] = full((30, 0, 4))
        p = ik_leg(p, "R", -0.65, sole(10), 10)
        p["LeftUpperLeg"] = full((40, 0, -4))
        p = ik_leg(p, "L", -1.05, 0.55, 8)
    return p


def hold_pose(ty=-0.55, lean=20, upper=None):
    """Chase_Hold's first key (Dive and Leap end on it)."""
    p = merge(upper or HOLD_UPPER, P(lt=(lean, 0, 0, 0, ty, 0)))
    return hold_legs(p, 0)


def clip_hold():
    def lower(ty, lean, phase, twist=0.0, roll=0.0):
        return hold_legs(P(lt=(lean, twist, roll, 0, ty, 0)), phase)

    def kick(ty, lean, twist, roll, l, r):
        # both feet off the ground, legs flung about by the bucking
        return P(lt=(lean, twist, roll, 0, ty, 0),
                 lul=(l[0], 0, -8), lll=(l[1], 0, 0), lf=(l[2], 0, 0),
                 rul=(r[0], 0, 8), rll=(r[1], 0, 0), rf=(r[2], 0, 0))

    # Bull rider: right arm clamps tight, left arm flung up over the head.
    clamp_r = P(rua=(70, 34, -10), rla=(62, 0, 0), rh=(0, 0, -20))
    rise = merge(HOLD_UPPER, clamp_r, P(ut=(-2, -8, -4), hd=(-4, 6, -4),
                                        lua=(120, -10, -30), lla=(50, 0, 0)))
    fling = merge(HOLD_UPPER, clamp_r, P(ut=(4, -14, -10), hd=(4, 12, -8),
                                         lua=(172, -10, -30), lla=(24, 0, 0), lh=(0, 0, -20)))
    wave = merge(fling, P(ut=(6, -10, -14), hd=(0, 8, -12), lua=(150, 30, -72), lla=(46, 0, 0)))
    whip = merge(fling, P(ut=(-12, -18, -4), hd=(14, 12, 0), lua=(178, -30, -8), lla=(10, 0, 0)))
    back = merge(HOLD_UPPER, clamp_r, P(ut=(-2, -4, -2), hd=(-8, 2, 0), lua=(104, -24, -6), lla=(56, 0, 0)))
    pull = add(HOLD_UPPER, ut=(-6, 4, 0), hd=(-6, 0, 0), lua=(6, 0, 0), rua=(6, 0, 0),
               lla=(-10, 0, 0), rla=(-10, 0, 0))
    seq = [
        (0.00, hold_pose(), ["FootR"], EASE_SMOOTH),
        (0.10, merge(kick(-0.32, 24, 6, 3, (54, -104, -10), (-8, -84, -30)), rise), [], EASE_SMOOTH),
        (0.20, merge(mirror(lower(-0.5, 26, 0, 4, 4)), fling), ["FootL"], EASE_SMOOTH),
        (0.30, merge(kick(-0.2, 30, -8, -6, (-16, -110, -20), (72, -60, 0)), wave), [], EASE_ACCEL),
        (0.40, merge(lower(-0.64, 12, 0, 6, 2), whip), ["FootR"], EASE_SETTLE),      # slam
        (0.50, merge(kick(-0.3, 22, 4, 6, (64, -44, 0), (18, -120, -20)), wave), [], EASE_SMOOTH),
        (0.60, merge(mirror(lower(-0.56, 22, 0, 4, 1)), back), ["FootL"], EASE_SMOOTH),
        (0.70, merge(mirror(lower(-0.48, 19, 1, 2, 0)), pull), [], EASE_SMOOTH),
        (0.80, hold_pose(), [], EASE_SMOOTH),
    ]
    keys = [K(t, p, e, m) for t, p, m, e in seq]
    return Clip("Chase_Hold", keys, loop=True, priority="Action3",
                note="Rodeo hang-on: right arm clamped, left arm flung up like a bull rider, legs kicking "
                     "between skidding steps. First key = Dive/Leap last key.")


def clip_tug():
    base = {j: v for j, v in HOLD_UPPER.items()}
    yank = add(base, ut=(28, 0, 0), hd=(-30, 0, 0), lua=(-32, 0, 0), rua=(-32, 0, 0),
               lla=(46, 0, 0), rla=(46, 0, 0))
    whip = add(base, ut=(18, -4, 0), hd=(18, 4, 0), lua=(-24, 0, 0), rua=(-24, 0, 0),
               lla=(36, 0, 0), rla=(36, 0, 0))
    keys = [
        K(0.00, base, EASE_SETTLE),
        K(0.035, yank, EASE_SETTLE),
        K(0.07, whip, EASE_SMOOTH),
        K(0.18, base, EASE_SMOOTH),
    ]
    return Clip("Chase_Tug", keys, priority="Action4", joints=UPPER,
                note="One sharp yank per Space press (head whips), layered over Hold. Starts/ends on Hold's "
                     "upper-body pose.")


def stand(**kw):
    p = P(**kw)
    p.setdefault("LeftUpperLeg", full((0, 0, -4)))
    p.setdefault("RightUpperLeg", full((0, 0, 4)))
    p.setdefault("LeftFoot", full((0, 0, 4)))
    p.setdefault("RightFoot", full((0, 0, -4)))
    return ground(p, "LR")


def wide(knee=0.0, **kw):
    """Wide power stance: feet spread, knees bent by `knee` degrees."""
    p = P(**kw)
    p.setdefault("LeftUpperLeg", full((knee * 0.5, 0, -17)))
    p.setdefault("RightUpperLeg", full((knee * 0.5, 0, 17)))
    p.setdefault("LeftLowerLeg", full((-knee, 0, 0)))
    p.setdefault("RightLowerLeg", full((-knee, 0, 0)))
    p.setdefault("LeftFoot", full((knee * 0.5, 0, 17)))
    p.setdefault("RightFoot", full((knee * 0.5, 0, -17)))
    return ground(p, "LR")


def clip_victory():
    hold = hold_pose()
    release = stand(lt=(4, 0, 0), ut=(4, 0, 0), hd=(8, 0, 0),
                    lua=(40, 0, -34), lla=(30, 0, 0), rua=(40, 0, 34), rla=(30, 0, 0))
    # Anticipation: deep crouch, right fist wound down by the hip.
    cock = P(lt=(-16, 14, 0, 0, -0.75, 0), ut=(-14, 16, 0), hd=(-14, -20, 0),
             lua=(60, 0, -20), lla=(100, 0, 0),
             rua=(-40, 0, 14), rla=(120, 0, 0))
    cock["LeftUpperLeg"] = full((64, 0, -10))
    cock["RightUpperLeg"] = full((64, 0, 10))
    cock = ik_leg(ik_leg(cock, "L", -0.25, ANKLE_H, 0), "R", 0.05, ANKLE_H, 0)
    # Fist to the sky, knee up, little hop.
    sky = P(lt=(6, -8, 0, 0, 0.5, 0), ut=(10, -12, 6), hd=(34, 6, -4),
            lua=(-24, 0, -20), lla=(116, 0, 0),
            rua=(178, 0, -4), rla=(0, 0, 0), rh=(0, 0, 0),
            lul=(90, 0, -6), lll=(-96, 0, 0), lf=(-20, 0, 0),
            rul=(-4, 0, 4), rll=(-10, 0, 0), rf=(-40, 0, 0))
    apex = add(sky, lt=(0, 0, 0, 0, 0.18, 0), ut=(2, 0, 2), hd=(2, 0, 0), lul=(6, 0, 0))
    # Land into a wide stance.
    land = wide(knee=80, lt=(-14, 0, 0), ut=(-10, 0, 0), hd=(6, 0, 0),
                lua=(30, 0, -60), lla=(80, 0, 0), rua=(30, 0, 60), rla=(80, 0, 0))
    # Wide stance, left fist on the hip, right hand points at the camera.
    point = wide(knee=26, lt=(2, -16, 0), ut=(6, 30, -4), hd=(8, -18, 8),
                 lua=(-10, 0, -40), lla=(96, 0, 0), lh=(0, 0, 30),
                 rua=(92, 10, 8), rla=(4, 0, 0), rh=(0, 0, 0))
    point_b = add(point, ut=(2, 2, 0), hd=(2, 0, 2), rua=(2, 0, 0), lt=(0, 0, 0, 0, 0.02, 0))
    keys = [
        K(0.00, hold, EASE_SETTLE),
        K(0.14, release, EASE_SMOOTH),
        K(0.34, cock, EASE_ACCEL, joint_ease={"rua": EASE_LINEAR, "rla": EASE_LINEAR}),  # uppercut: forward, up
        K(0.44, sky, EASE_SETTLE, markers=["Cheer"]),
        K(0.66, apex, EASE_ACCEL),
        K(0.80, land, EASE_SMOOTH),
        K(0.98, add(land, lt=(0, 0, 0, 0, 0.0, 0)), EASE_ACCEL),
        K(1.10, point, EASE_SMOOTH),
        K(1.60, point_b, EASE_SMOOTH),
        K(2.20, point, EASE_SMOOTH),
    ]
    return Clip("Chase_Victory", keys, priority="Action3",
                note="Lets go, crouch, hops with a fist to the sky, lands in a wide stance and points at the camera.")


def arm_ik(pose, side, elbow, hand):
    """Find upper-arm (rx, ry, rz) + elbow bend that put the elbow and hand
    closest to the given points in UpperTorso space (studs from the torso
    centre; x right, y up, -z forward). For poses like hands on hips."""
    side = "Left" if side in ("L", "Left") else "Right"
    ua, la = side + "UpperArm", side + "LowerArm"
    pose = dict(pose)
    x = list(full(pose.get(ua, (0,) * 6))[:3]) + [full(pose.get(la, (0,) * 6))[0]]

    def cost(v):
        p = dict(pose)
        p[ua] = (v[0], v[1], v[2], 0, 0, 0)
        p[la] = (v[3], 0, 0, 0, 0, 0)
        w = fk(p)
        R, o = w["UpperTorso"]
        Rt = [[R[j][i] for j in range(3)] for i in range(3)]

        def local(cf, off):
            q = mat_vec(cf[0], off)
            d = (cf[1][0] + q[0] - o[0], cf[1][1] + q[1] - o[1], cf[1][2] + q[2] - o[2])
            return mat_vec(Rt, d)
        e = local(w[la], (0, 0.26, 0))
        h = local(w[side + "Hand"], (0, 0, 0))
        return math.dist(e, elbow) ** 2 + math.dist(h, hand) ** 2

    best = cost(x)
    for step in (24, 12, 6, 3, 1.5, 0.5):
        improved = True
        while improved:
            improved = False
            for i in range(4):
                for d in (step, -step):
                    y = list(x)
                    y[i] += d
                    if i == 3:
                        y[3] = max(0.0, min(150.0, y[3]))
                    c = cost(y)
                    if c < best - 1e-9:
                        best, x, improved = c, y, True
    pose[ua] = (round(x[0], 2), round(x[1], 2), round(x[2], 2), 0, 0, 0)
    pose[la] = (round(x[3], 2), 0, 0, 0, 0, 0)
    return pose


def hands_on_hips(p):
    # elbows out to the sides and a little back, knuckles on the hips
    p = merge(p, P(lua=(-10, 0, -40), lla=(90, 0, 0), lh=(0, 0, 30),
                   rua=(-10, 0, 40), rla=(90, 0, 0), rh=(0, 0, -30)))
    p = arm_ik(p, "L", (-1.6, -0.05, 0.25), (-1.22, -0.83, 0.1))
    p = arm_ik(p, "R", (1.6, -0.05, 0.25), (1.22, -0.83, 0.1))
    return p


def superhero_landing(sink=0.0, head=-20.0):
    """One knee down, left foot planted forward, right fist on the ground,
    left arm flung back and up."""
    p = P(lt=(-26, -8, 0, 0, 0, 0), ut=(-22 - 4 * sink, 10, 0), hd=(head, -6, 0),
          lua=(-70, 0, -40), lla=(20, 0, 0), lh=(0, 0, -10),
          rua=(40, 0, 8), rla=(10, 0, 0), rh=(0, 0, 0),
          rul=(-6, 0, 6), rll=(-96, 0, 0), rf=(-40, 0, 0))
    p = ground_on(p, ["RightLowerLeg"], 0.0 - 0.02 * sink)
    p["LeftUpperLeg"] = full((80, 0, -10))
    p = ik_leg(p, "L", -1.1, ANKLE_H, 0)
    p = hand_to_ground(p, "R", 0.0)
    return p


def clip_victory_b():
    hold = hold_pose()
    # Kicks off the animal: up and tucked, arms out.
    hop = P(lt=(10, 0, 0, 0, 0.6, 0), ut=(6, 0, 0), hd=(10, 0, 0),
            lua=(140, 0, -50), lla=(30, 0, 0), rua=(140, 0, 50), rla=(30, 0, 0),
            lul=(80, 0, -6), lll=(-110, 0, 0), lf=(-10, 0, 0),
            rul=(70, 0, 6), rll=(-100, 0, 0), rf=(-10, 0, 0))
    apex = P(lt=(-4, 0, 0, 0, 0.95, 0), ut=(-6, 0, 0), hd=(-6, 0, 0),
             lua=(150, 0, -70), lla=(20, 0, 0), rua=(160, 0, 60), rla=(20, 0, 0),
             lul=(100, 0, -6), lll=(-130, 0, 0), lf=(-10, 0, 0),
             rul=(30, 0, 6), rll=(-120, 0, 0), rf=(-10, 0, 0))
    land = superhero_landing(sink=1.0)
    land_hold = superhero_landing(sink=0.0, head=-16)
    look = superhero_landing(sink=0.0, head=26)
    rise = stand(lt=(-6, -6, 0), ut=(-4, 6, 0), hd=(14, -4, 0),
                 lua=(-30, 0, -40), lla=(20, 0, 0), rua=(10, 0, 30), rla=(30, 0, 0))
    hips = hands_on_hips(wide(knee=6, lt=(2, 0, 0), ut=(8, 0, 0), hd=(16, 0, 6)))
    chin = add(hips, hd=(6, 8, 4), ut=(2, 0, 0))
    keys = [
        K(0.00, hold, EASE_SETTLE),
        K(0.14, hop, EASE_SMOOTH),
        K(0.30, apex, EASE_ACCEL),
        K(0.42, land, EASE_SETTLE, markers=["Cheer"]),
        K(0.48, land_hold, EASE_SMOOTH),
        K(0.92, land_hold, EASE_SETTLE),
        K(1.02, look, EASE_SMOOTH),
        K(1.40, rise, EASE_SMOOTH),
        K(1.68, hips, EASE_SMOOTH),
        K(1.95, chin, EASE_SMOOTH),
        K(2.20, hips, EASE_SMOOTH),
    ]
    return Clip("Chase_Victory_B", keys, priority="Action3",
                note="Kicks off the animal, superhero landing (knee and fist down, Cheer on impact), head snaps "
                     "up, rises to hands on hips.")


# Lasso: braced stance with the left foot stepped forward toward the animal
# (-Z), right foot where it stood. Feet stay planted from 0.22 s on.
LASSO_LX, LASSO_LZ = -0.9, -0.85
LASSO_RX, LASSO_RZ = 0.62, 0.0


def lasso_plant(pose, side, x, z, pitch=0.0):
    """ik_leg plus hip roll (rz) so the ankle also hits `x`, and foot roll so
    the sole stays level across the stance (no side-to-side slip or tilt)."""
    s = "Left" if side == "L" else "Right"
    ul, ft = s + "UpperLeg", s + "Foot"
    z, y = lasso_heel_z(z, pitch), sole(pitch)
    for _ in range(8):
        pose = ik_leg(pose, side, z, y, pitch)
        ax = fk(pose)[ft][1][0]
        a = full(pose[ul])
        probe = ik_leg(merge(pose, {ul: (a[0], a[1], a[2] + 1.0)}), side, z, y, pitch)
        d = fk(probe)[ft][1][0] - ax
        if abs(ax - x) < 0.002 or abs(d) < 1e-6:
            break
        pose[ul] = (a[0], a[1], a[2] + max(-10.0, min(10.0, (x - ax) / d))) + a[3:]
    for _ in range(4):
        r = mat_vec(fk(pose)[ft][0], (1, 0, 0))
        f = full(pose[ft])
        pose[ft] = f[:2] + (f[2] + math.degrees(math.asin(max(-1.0, min(1.0, r[1])))),) + f[3:]
        f = full(pose[ft])
        r2 = mat_vec(fk(pose)[ft][0], (1, 0, 0))
        if abs(r2[1]) > abs(r[1]):  # wrong sign: go the other way
            pose[ft] = f[:2] + (f[2] - 2 * math.degrees(math.asin(max(-1.0, min(1.0, r[1])))),) + f[3:]
        pose = ik_leg(pose, side, z, y, pitch)
    return pose


def lasso_legs(p, ty=-0.35, lean=0.0, tz=0.0, lpitch=0.0, rpitch=0.0):
    """Braced stance under an upper-body pose: root dropped by `ty`, leaned
    by `lean` (rx, + = back), shifted by `tz` (- = onto the front foot);
    both feet stay on their planted marks."""
    p = merge(p, P(lt=(lean, 0, 0, 0, ty, tz),
                   lul=(40, 0, -14), lll=(-40, 0, 0), lf=(0, 0, 14),
                   rul=(10, 0, 5), rll=(-40, 0, 0), rf=(0, 0, -5)))
    p = lasso_plant(p, "L", LASSO_LX, LASSO_LZ, lpitch)
    p = lasso_plant(p, "R", LASSO_RX, LASSO_RZ, rpitch)
    return p


def lasso_heel_z(z, pitch):
    """Ankle z that keeps the heel on its flat-foot mark when the toes lift
    by `pitch` degrees (pivot on the heel)."""
    a = math.radians(pitch)
    return round(z + (0.475 - (0.475 * math.cos(a) - 0.1425 * math.sin(a))), 3)


def clip_lasso():
    # Rope coil held in the left hand in front of the chest (the right hand's
    # rope runs out of it).
    coil = P(lua=(30, 0, -10), lla=(80, 0, 0), lh=(0, 0, 10))

    def coiled(p):
        return arm_ik(p, "L", (-1.25, -0.45, -0.2), (-0.45, -0.05, -0.85))

    # The twirl: right arm reaching straight up past the head, forearm bent a
    # little. rua's rz tilts the arm inside its own twist, so turning ry swings
    # the whole arm round a cone and the hand rides a wide flat circle over the
    # head (about 0.75 studs round, just above the crown; the torso leans
    # left a little to lift the right shoulder). ry COUNTS DOWN:
    # counter-clockwise seen from above, the way a right-handed roper turns
    # the loop (back, right, front, left); 135 = hand in front.
    def twirl(ry, ty=-0.35, cock=0.0):
        s = math.sin(math.radians(ry))
        up = merge(coil, P(ut=(4 + 4 * cock, 6 * s - 10 * cock, 8), hd=(18 - 6 * cock, -6 * s, -6),
                           rua=(168 + 18 * cock, ry, -38), rla=(28 + 22 * cock, 0, 0), rh=(0, 0, -25)))
        return coiled(lasso_legs(up, ty=ty, lean=2 + 6 * cock, tz=0.12 * cock))

    start = stand(lua=(0, 0, -4), rua=(0, 0, 4))
    lift = merge(stand(lt=(0, 0, 0, 0, -0.12, 0), lua=(10, 0, -10), lla=(30, 0, 0),
                       rua=(30, 0, 14), rla=(40, 0, 0)),
                 P(lul=(50, 0, -12), lll=(-70, 0, 0), lf=(-10, 0, 12)))
    lift = ik_leg(lift, "L", -0.45, 0.45, -8)
    brace = coiled(lasso_legs(merge(coil, P(ut=(-4, 8, 0), hd=(2, -10, 0),
                                            rua=(110, 0, 20), rla=(60, 0, 0))), ty=-0.5, lean=-4))
    ry0 = 135
    raise_ = twirl(ry0 + 45, ty=-0.34)
    # 2 3/8 turns, one key per eighth of a turn (LINEAR, so the hand moves at
    # an even speed through each eighth), each eighth a little quicker than
    # the last: the loop builds speed. ry keeps counting (135, 90 .. -720) so
    # every step is -45 and the arm goes the way the numbers say.
    circle = []
    t = 0.40
    steps = 19
    for i in range(steps + 1):
        ry = ry0 - 45 * i
        bob = -0.38 if i % 2 == 0 else -0.33
        circle.append((round(t, 3), twirl(ry, ty=bob)))
        t += 0.054 - 0.014 * i / steps
    t_end = circle[-1][0]
    # Wind back: the hand carries on round (back-left, back, back-right) and
    # the arm cocks behind the crown, body turned to the right and leaning
    # back, weight on the back foot.
    windup = twirl(ry0 - 45 * steps - 90, ty=-0.42, cock=1.0)
    # Release: the arm whips forward over the right shoulder, straight at the
    # animal from above head height, weight thrown onto the front foot.
    throw = coiled(lasso_legs(merge(coil, P(ut=(-14, 22, 0), hd=(8, -18, 0),
                                            rua=(135, -10, -6), rla=(8, 0, 0), rh=(-10, 0, 0))),
                              ty=-0.3, lean=-10, tz=-0.3))
    # Follow-through: the arm drops to point at the animal and stays there
    # while the rope pays out.
    follow = coiled(lasso_legs(merge(coil, P(ut=(-16, 26, 2), hd=(12, -22, 0),
                                             rua=(92, -6, -4), rla=(6, 0, 0), rh=(-6, 0, 0))),
                               ty=-0.32, lean=-10, tz=-0.32))
    follow_b = coiled(lasso_legs(merge(coil, P(ut=(-14, 24, 2), hd=(10, -20, 0),
                                               rua=(86, -6, -2), rla=(10, 0, 0))),
                                 ty=-0.33, lean=-8, tz=-0.3))
    # Both hands on the rope in front of the chest, rope running to -Z.
    grab = lasso_legs(merge(P(ut=(-8, 6, 0), hd=(10, 0, 0),
                              lua=(60, 0, 0), lla=(40, 0, 0), rua=(70, 0, 0), rla=(20, 0, 0))),
                      ty=-0.34, lean=-6, tz=-0.16)
    grab = arm_ik(grab, "R", (0.8, -0.2, -0.4), (0.2, -0.1, -1.45))
    grab = arm_ik(grab, "L", (-0.9, -0.3, -0.2), (-0.1, -0.2, -0.95))
    # Yank: hands ripped back to the belly, big lean back, front heel dug in.
    yank = lasso_legs(merge(P(ut=(14, -6, 0), hd=(-10, 0, 0),
                              lua=(20, 0, -20), lla=(100, 0, 0), rua=(20, 0, 20), rla=(100, 0, 0))),
                      ty=-0.62, lean=18, tz=0.22, lpitch=22)
    yank = arm_ik(yank, "R", (1.2, -0.5, 0.2), (0.35, -0.85, -0.7))
    yank = arm_ik(yank, "L", (-1.2, -0.6, 0.3), (-0.25, -1.0, -0.45))
    # Hold: rope in both hands in front of the waist, slight lean back, chin up.
    hold = lasso_legs(P(ut=(4, 0, 0), hd=(8, 0, 0),
                        lua=(30, 0, -20), lla=(70, 0, 0), rua=(30, 0, 20), rla=(70, 0, 0)),
                      ty=-0.38, lean=6, tz=0.08, lpitch=8)
    hold = arm_ik(hold, "R", (1.25, -0.6, 0.0), (0.3, -1.0, -0.95))
    hold = arm_ik(hold, "L", (-1.25, -0.7, 0.1), (-0.25, -1.15, -0.6))
    hold_b = add(hold, ut=(1, 0, 0), hd=(3, 2, 0))

    keys = [
        K(0.00, start, EASE_SETTLE),
        K(0.10, lift, EASE_SMOOTH),
        K(0.22, brace, EASE_ACCEL),
        K(0.32, raise_, EASE_LINEAR),
    ]
    for i, (tt, pose) in enumerate(circle):
        keys.append(K(tt, pose, EASE_LINEAR, markers=["LassoSwing"] if i == 0 else []))
    t_wind = round(t_end + 0.11, 3)
    t_throw = round(t_wind + 0.09, 3)  # LassoThrow: the release
    t_tight = round(t_throw + 0.46, 3)  # LassoTight: Lasso.luau's flight time ends here
    keys += [
        # Into the wind-back at the loop's speed, a hitch at the back, then
        # the whip: slow out of the cocked pose, snapping into the release.
        K(t_wind, windup, EASE_ACCEL),
        K(t_throw, throw, EASE_SETTLE, markers=["LassoThrow"]),
        K(round(t_throw + 0.12, 3), follow, EASE_SMOOTH),
        K(round(t_throw + 0.30, 3), follow_b, EASE_ACCEL),
        K(round(t_tight - 0.1, 3), grab, EASE_ACCEL),
        K(t_tight, yank, EASE_SETTLE, markers=["LassoTight"]),
        K(round(t_tight + 0.30, 3), hold, EASE_SMOOTH),
        K(round(t_tight + 0.76, 3), hold_b, EASE_SMOOTH),
    ]
    return Clip("Chase_Lasso", keys, priority="Action4",
                note="After the win: steps into a braced stance, coil in the left hand in front of the chest, "
                     "raises the right hand over the head and turns the loop 2 3/8 times counter-clockwise, "
                     "speeding up (LassoSwing), winds back behind the head and whips the arm forward over the "
                     "right shoulder (LassoThrow at release), follows through pointing at the animal while the "
                     "rope pays out, grabs the rope and yanks it tight with both hands (LassoTight) and holds the "
                     "rope at the waist. Ends on the hold pose.")


# ---- rope tug-of-war --------------------------------------------------------
# The lassoed animal is 4-15 studs ahead (-Z) and drags the player by the rope.
# Brace: wide heel-dug stance, left foot forward with the toes up, right knee
# bent behind, torso leaned back ~30 degrees, both hands on the rope at waist
# height (right hand ahead of the left), the rope running straight out to -Z.
ROPE_Y = 2.42                   # rope height at the hands (ground = 0): belly / lower chest
ROPE_X = 0.08                   # the rope passes a hair right of centre
ROPE_LX, ROPE_LZ = -0.72, -1.4   # front (left) heel mark
ROPE_RX, ROPE_RZ = 0.74, 1.35    # back (right) foot mark: on the ball of the foot, pushing


def to_torso(pose, pt):
    """Character-space point (ground y = 0) -> UpperTorso space (for arm_ik)."""
    R, o = fk(pose)["UpperTorso"]
    d = (pt[0] - o[0], pt[1] - o[1], pt[2] - o[2])
    return (R[0][0] * d[0] + R[1][0] * d[1] + R[2][0] * d[2],
            R[0][1] * d[0] + R[1][1] * d[1] + R[2][1] * d[2],
            R[0][2] * d[0] + R[1][2] * d[1] + R[2][2] * d[2])


def shoulder(pose, side):
    s = -1 if side == "L" else 1
    return cf_mul(fk(pose)["UpperTorso"], cf_pos((s * 1.0, 0.56, 0)))[1]


def grip(pose, side, hand, out=0.3, drop=0.25, seed=(70, 0, 0, 20)):
    """arm_ik with the hand at a character-space point; the elbow sits a bit
    past half way from the shoulder, out to the side and dropped. `seed`
    (upper rx, ry, rz, elbow) starts the search near the right answer."""
    s = -1 if side == "L" else 1
    sh = shoulder(pose, side)
    elbow = tuple(a + (b - a) * 0.45 for a, b in zip(sh, hand))
    elbow = (elbow[0] + s * out, elbow[1] - drop, elbow[2])
    n = "Left" if side == "L" else "Right"
    pose = dict(pose)
    pose[n + "UpperArm"] = full((seed[0], s * seed[1], s * seed[2]))
    pose[n + "LowerArm"] = full((seed[3], 0, 0))
    return arm_ik(pose, side, to_torso(pose, elbow), to_torso(pose, hand))


def on_rope(pose, side, reach, y=ROPE_Y, x=ROPE_X):
    """The point of the rope line (x, y, running along z) `reach` studs from
    that side's shoulder, in front of it."""
    sh = shoulder(pose, side)
    dx, dy = x - sh[0], y - sh[1]
    return (x, y, sh[2] - math.sqrt(max(0.05, reach * reach - dx * dx - dy * dy)))


def rope_hands(pose, r_reach=1.6, l_reach=1.56, y=ROPE_Y, x=ROPE_X, out=0.12, drop=0.08, gap=0.42):
    """Both hands on the rope: right hand `r_reach` from its shoulder (1.6 =
    arm straight), left hand `l_reach` from its own but at least `gap`
    studs behind the right hand."""
    rh = on_rope(pose, "R", r_reach, y, x + 0.08)
    lh = on_rope(pose, "L", l_reach, y - 0.03, x - 0.08)
    lh = (lh[0], lh[1], max(lh[2], rh[2] + gap))
    pose = grip(pose, "R", rh, out, drop)
    pose = grip(pose, "L", lh, -0.1, drop + 0.45)   # left elbow tucked down, not across the chest
    return pose


def rope_legs(p, ty, lean, tz, lpitch=24.0, lz=ROPE_LZ, lx=ROPE_LX, rz=ROPE_RZ, rx=ROPE_RX, rpitch=-35.0,
              lfoot=None, rfoot=None):
    """Lower body for the rope clips. The pelvis takes 60 % of the lean
    (rx +, back), the chest the rest (set by the caller). A foot given as
    (z, y, pitch) in lfoot/rfoot is placed in the air there instead."""
    p = merge(p, P(lt=(lean, -6, 0, 0, ty, tz),
                   lul=(50, 0, -10), lll=(-20, 0, 0), lf=(0, 0, 10),
                   rul=(-10, 0, 6), rll=(-60, 0, 0), rf=(0, 0, -6)))
    if lfoot:
        p = ik_leg(p, "L", lfoot[0], lfoot[1], lfoot[2])
    else:
        p = lasso_plant(p, "L", lx, lz, lpitch)
    if rfoot:
        p = ik_leg(p, "R", rfoot[0], rfoot[1], rfoot[2])
    else:
        p = lasso_plant(p, "R", rx, rz, rpitch)
    return p


def brace_pose(bob=0.0, tremble=0.0, lean=0.0, tz=0.0):
    """bob -1..1 (dragged: pelvis dips and tips forward a hair), tremble -1..1
    (strain shake), lean = extra degrees back."""
    L = 28.0 + lean - 1.5 * bob
    p = P(ut=(L * 0.4 + 0.6 * tremble, 14 + 0.8 * tremble, 0.8 * tremble),
          hd=(-L * 0.55 - 4 + 1.0 * tremble, -12, -0.8 * tremble),
          lh=(0, 0, 10), rh=(0, 0, -10))
    p = rope_legs(p, ty=-0.72 - 0.035 * bob, lean=L * 0.6, tz=0.3 + tz)
    return rope_hands(p, r_reach=1.6 - 0.015 * tremble, l_reach=1.56 - 0.015 * tremble)


def clip_brace():
    # (time, bob, tremble): two drag bobs per loop, the strain shakes between.
    seq = [(0.000, 0.0, 0.0), (0.125, 0.7, 1.0), (0.250, 1.0, -0.8), (0.375, 0.5, 0.9),
           (0.500, -0.2, -1.0), (0.625, 0.6, 0.8), (0.750, 0.9, -0.9), (0.875, 0.3, 1.0)]
    keys = [K(t, brace_pose(b, tr), EASE_SMOOTH) for t, b, tr in seq]
    keys.append(K(1.0, dict(keys[0].pose), EASE_SMOOTH))
    return Clip("Chase_Brace", keys, loop=True, priority="Action",
                note="Rope tug-of-war: leans back ~30 degrees against the rope, heels dug in (left foot forward, "
                     "toes up; right knee bent behind), both hands on the rope at waist height running out to -Z "
                     "(right hand ahead). Strain trembles and a drag bob. Seamless loop; the first key is the "
                     "pose Chase_Heave and Chase_Slip start and end on.")


def clip_heave():
    b0 = brace_pose()
    # Set: comes forward a hair, arms out long, front foot lifting.
    setp = P(ut=(10, 14, 0), hd=(-18, -10, 0), lh=(0, 0, 10), rh=(0, 0, -10))
    setp = rope_legs(setp, ty=-0.58, lean=14, tz=0.22, lfoot=(ROPE_LZ + 0.1, 0.42, 14))
    setp = rope_hands(setp, r_reach=1.58, l_reach=1.52)
    # Haul: torso thrown way back, rope ripped in to the chest (right) and the
    # hip (left), front foot stamped down half a step back, heel dug in.
    haul = P(ut=(18, 18, 0), hd=(-30, -12, 0), lh=(0, 0, 10), rh=(0, 0, -10))
    haul = rope_legs(haul, ty=-0.7, lean=27, tz=0.55, lz=ROPE_LZ + 0.45, lpitch=30, rz=ROPE_RZ + 0.05)
    haul = grip(haul, "R", (0.2, 2.45, fk(haul)["LowerTorso"][1][2] - 0.75), out=0.5, drop=0.1)
    haul = grip(haul, "L", (-0.35, 1.75, fk(haul)["LowerTorso"][1][2] - 0.55), out=0.45, drop=0.05)
    haul_b = add(haul, ut=(2, 2, 0), hd=(-2, 0, 0))
    # Hand over hand: the left hand shoots out along the rope for a new grip.
    regrip = P(ut=(14, 10, 0), hd=(-24, -10, 0), lh=(0, 0, 10), rh=(0, 0, -10))
    regrip = rope_legs(regrip, ty=-0.66, lean=22, tz=0.45, lz=ROPE_LZ + 0.3, lpitch=26)
    z0 = fk(regrip)["LowerTorso"][1][2]
    regrip = grip(regrip, "R", (0.15, 2.35, z0 - 0.85), out=0.45, drop=0.1)
    regrip = grip(regrip, "L", (-0.05, ROPE_Y + 0.05, z0 - 1.25))
    keys = [
        K(0.00, b0, EASE_SMOOTH),
        K(0.07, setp, EASE_ACCEL),
        K(0.16, haul, EASE_SETTLE, markers=["Haul"]),
        K(0.21, haul_b, EASE_SMOOTH),
        K(0.29, regrip, EASE_SMOOTH),
        K(0.40, dict(b0), EASE_SMOOTH),
    ]
    return Clip("Chase_Heave", keys, priority="Action2",
                note="One big haul on the rope: comes forward a hair, then throws the torso back and rips the "
                     "rope in to the chest and hip (Haul marker at the peak) with a half-step back, the left "
                     "hand reaches out along the rope for a new grip. Starts and ends on Chase_Brace's first key.")


def ahead(p, lift=0.0):
    """Both arms ripped out straight in front by the rope (shoulder rx ~90
    with the torso pitched forward = pointing at the animal)."""
    return merge(p, P(rua=(104 + lift, 0, -20), rla=(6, 0, 0), rh=(0, 0, -6),
                      lua=(80 + lift, 0, 8), lla=(10, 0, 0), lh=(0, 0, 6)))


def clip_slip():
    b0 = brace_pose()
    # Jerk: the rope rips the arms straight out ahead, torso pitched forward,
    # the dug-in heel loses its bite, back heel comes up.
    jerk = P(ut=(-14, 4, 0), hd=(28, -4, 0))
    jerk = ahead(rope_legs(jerk, ty=-0.6, lean=-14, tz=-0.15, lpitch=6, rz=ROPE_RZ - 0.12, rpitch=-28), 6)
    # Stumble: the right foot swings through for one big catch step.
    swing = P(ut=(-16, 0, 0), hd=(30, 0, 0))
    swing = ahead(rope_legs(swing, ty=-0.45, lean=-20, tz=-0.45, lpitch=-14, rfoot=(-0.6, 0.62, 10)), 0)
    land = P(ut=(-12, -4, 0), hd=(26, 4, 0))
    land = ahead(rope_legs(land, ty=-0.82, lean=-16, tz=-0.55, lpitch=-24, rx=0.6, rz=-1.5, rpitch=4), -6)
    # Sits back against the rope again, then steps the right foot back home.
    sit = P(ut=(6, 6, 0), hd=(-6, -6, 0), lh=(0, 0, 8), rh=(0, 0, -8))
    sit = rope_legs(sit, ty=-0.76, lean=8, tz=-0.2, lpitch=4, rx=0.6, rz=-1.5)
    sit = rope_hands(sit, r_reach=1.56, l_reach=1.48)
    back = P(ut=(10, 10, 0), hd=(-14, -8, 0), lh=(0, 0, 10), rh=(0, 0, -10))
    back = rope_legs(back, ty=-0.62, lean=16, tz=0.1, lpitch=14, rfoot=(-0.35, 0.6, 0))
    back = rope_hands(back)
    # Lands back in the brace a little deeper than it rests, then settles.
    plant = P(ut=(13, 14, 0), hd=(-22, -12, 0), lh=(0, 0, 10), rh=(0, 0, -10))
    plant = rope_legs(plant, ty=-0.76, lean=19, tz=0.36)
    plant = rope_hands(plant)
    keys = [
        K(0.00, b0, EASE_SETTLE),
        K(0.07, jerk, EASE_SMOOTH, markers=["Slip"]),
        K(0.19, swing, EASE_SMOOTH),
        K(0.29, land, EASE_SMOOTH),
        K(0.41, sit, EASE_SMOOTH),
        K(0.51, back, EASE_SMOOTH),
        K(0.61, plant, EASE_SMOOTH),
        K(0.70, dict(b0), EASE_SMOOTH),
    ]
    return Clip("Chase_Slip", keys, priority="Action2",
                note="The rope yanks the player forward (Slip marker at the jerk): arms ripped out ahead, torso "
                     "pitched over, one big stumble step forward with the right foot, sits back against the rope "
                     "and steps the right foot home into Chase_Brace's first key by the end.")


# Standoff: square, symmetric gunslinger stance facing the animal (-Z), feet a
# bit wider than the shoulders and planted on these marks for the whole loop.
STANDOFF_X, STANDOFF_Z = 1.0, 0.0


def standoff_pose(breath=0.0, shift=0.0, twitch=0.0):
    """breath 0..1 = exhaled..inhaled (chest rises, shoulders lift a hair);
    shift -1..1 = weight toward the left..right foot; twitch 0..1 = the right
    fingers flex toward the (imaginary) coiled lasso at the hip."""
    p = P(lt=(-5, 0, -1.2 * shift, 0.05 * shift, -0.34 + 0.012 * breath, 0),
          ut=(-6 + 2.4 * breath, 0, 0.8 * shift), hd=(4 - 2.0 * breath, 0, -0.4 * shift),
          lua=(6 - 1.5 * breath, 0, -15 - 1.5 * breath), lla=(16, 0, 0), lh=(-6, 0, 6),
          rh=(-14 - 16 * twitch, 0, -14 + 4 * twitch))
    p = merge(p, P(lul=(14, 0, -18), lll=(-26, 0, 0), lf=(0, 0, 18),
                   rul=(14, 0, 18), rll=(-26, 0, 0), rf=(0, 0, -18)))
    p = lasso_plant(p, "L", -STANDOFF_X, STANDOFF_Z)
    p = lasso_plant(p, "R", STANDOFF_X, STANDOFF_Z)
    # Right hand hovers just outside and behind the right hip, elbow cocked
    # out and back; it creeps up a hair and back when the fingers twitch.
    p = merge(p, P(rua=(-14, 0, 30), rla=(40, 0, 0)))
    p = arm_ik(p, "R", (1.9, -0.18 + 0.03 * breath, 0.24),
               (1.5, -0.86 + 0.05 * twitch, 0.2 + 0.04 * twitch))
    return p


def clip_standoff():
    rest = standoff_pose(0.0, 0.0)
    keys = [
        K(0.00, rest, EASE_SMOOTH),
        K(0.55, standoff_pose(1.0, -0.6), EASE_SMOOTH),    # slow inhale, weight drifts left
        K(1.20, standoff_pose(0.2, 0.0), EASE_SMOOTH),     # exhale
        K(1.46, standoff_pose(0.0, 0.25), EASE_SETTLE),
        K(1.56, standoff_pose(0.1, 0.3, 1.0), EASE_SMOOTH, markers=["Twitch"]),  # fingers flick
        K(1.70, standoff_pose(0.2, 0.35, 0.1), EASE_SMOOTH),
        K(1.95, standoff_pose(0.8, 0.6), EASE_SMOOTH),     # second, shallower breath, weight right
        K(2.40, rest, EASE_SMOOTH),
    ]
    return Clip("Chase_Standoff", keys, loop=True, priority="Action",
                note="Western standoff facing the animal: square, low, wide stance, right hand hovering by the "
                     "right hip where the coiled lasso hangs, chin down. Slow breathing, small weight shift and "
                     "one finger twitch (Twitch marker) per loop. Seamless loop; blends into Chase_Launch.")


def prone(**kw):
    p = P(**kw)
    return ground_on(p, JOINTS, 0.0)


def clip_fail():
    hold = hold_pose()
    # Grip pops: arms fly up, jerked forward.
    slip = P(lt=(-30, 4, 0, 0, -0.3, 0), ut=(-10, 0, 0), hd=(40, 0, 0),
             lua=(160, 0, -40), lla=(20, 0, 0), rua=(160, 0, 40), rla=(20, 0, 0),
             lul=(-30, 0, -4), lll=(-40, 0, 0), lf=(-30, 0, 0))
    slip["RightUpperLeg"] = full((40, 0, 4))
    slip = ik_leg(slip, "R", -0.8, ANKLE_H, 4)
    # Flung through the air like a starfish.
    flung = P(lt=(-66, 10, 12, 0, 0.1, -0.6), ut=(-6, 0, 6), hd=(56, 10, 0),
              lua=(150, 0, -70), lla=(20, 0, 0), rua=(120, 0, 80), rla=(30, 0, 0),
              lul=(-20, 0, -30), lll=(-30, 0, 0), lf=(-40, 0, 0),
              rul=(10, 0, 26), rll=(-60, 0, 0), rf=(-30, 0, 0))
    # Face-plant, legs flip up over the back.
    plant = prone(lt=(-92, 4, 4, 0, 0, -1.0), ut=(-4, 0, 0), hd=(30, 10, 0),
                  lua=(170, 0, -50), lla=(20, 0, 0), rua=(170, 0, 50), rla=(30, 0, 0),
                  lul=(-10, 0, -10), lll=(-110, 0, 0), lf=(-40, 0, 0),
                  rul=(-6, 0, 10), rll=(-120, 0, 0), rf=(-40, 0, 0))
    bounce = prone(lt=(-80, 4, -6, 0, 0, -1.1), ut=(-6, 0, 0), hd=(50, -10, 0),
                   lua=(130, 0, -90), lla=(40, 0, 0), rua=(110, 0, 90), rla=(40, 0, 0),
                   lul=(-30, 0, -20), lll=(-60, 0, 0), lf=(-30, 0, 0),
                   rul=(-10, 0, 20), rll=(-80, 0, 0), rf=(-30, 0, 0))
    bounce = add(bounce, lt=(0, 0, 0, 0, 0.55, 0))
    flat = prone(lt=(-90, 0, 0, 0, 0, -1.1), ut=(0, 0, 0), hd=(40, 0, 0),
                 lua=(160, 0, -40), lla=(10, 0, 0), rua=(160, 0, 40), rla=(10, 0, 0),
                 lul=(0, 0, -10), lll=(-40, 0, 0), lf=(-40, 0, 0),
                 rul=(0, 0, 10), rll=(-30, 0, 0), rf=(-40, 0, 0))
    bounce2 = add(flat, lt=(2, 0, 0, 0, 0.16, 0), lll=(-30, 0, 0), rll=(-40, 0, 0), hd=(-6, 0, 0))
    splat = merge(flat, P(lll=(-8, 0, 0), rll=(-6, 0, 0), lf=(-60, 0, 0), rf=(-60, 0, 0)))
    splat = ground_on(splat, JOINTS, 0.0)
    twitch = merge(splat, P(rll=(-70, 0, 0), rf=(-20, 0, 0), hd=(34, 0, 0)))
    # Dazed: lifts the head, shakes it.
    dazed = prone(lt=(-80, 0, 0, 0, 0, -1.0), ut=(-10, 0, 0), hd=(70, 20, 10),
                  lua=(90, 0, -20), lla=(60, 0, 0), rua=(90, 0, 20), rla=(60, 0, 0),
                  lul=(0, 0, -8), lll=(-20, 0, 0), lf=(-50, 0, 0),
                  rul=(0, 0, 8), rll=(-20, 0, 0), rf=(-50, 0, 0))
    dazed_b = merge(dazed, P(hd=(68, -20, -10)))
    # Deflated slump: sits back on the heels, hunched, arms limp, head hung.
    def slump(sigh=0.0):
        p = P(lt=(-6 - 6 * sigh, 0, 0), ut=(-28 - 8 * sigh, 0, 0), hd=(-34 - 8 * sigh, 0, 0),
              lua=(14, 0, -6), lla=(20, 0, 0), lh=(10, 0, 0),
              rua=(14, 0, 6), rla=(20, 0, 0), rh=(10, 0, 0),
              lul=(86, 0, -4), lll=(-150, 0, 0), lf=(-30, 0, 0),
              rul=(86, 0, 4), rll=(-150, 0, 0), rf=(-30, 0, 0))
        return ground_on(p, ["LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot"], 0.0)
    keys = [
        K(0.00, hold, EASE_SETTLE),
        K(0.10, slip, EASE_SMOOTH),
        K(0.26, flung, EASE_ACCEL),
        K(0.36, plant, EASE_SETTLE, markers=["Impact"]),
        K(0.50, bounce, EASE_ACCEL),
        K(0.64, bounce2, EASE_SETTLE),
        K(0.72, splat, EASE_SMOOTH),
        K(1.00, splat, EASE_SETTLE),
        K(1.06, twitch, EASE_SMOOTH),
        K(1.14, splat, EASE_SMOOTH),
        K(1.42, dazed, EASE_SMOOTH),
        K(1.58, dazed_b, EASE_SMOOTH),
        K(1.72, dazed, EASE_SMOOTH),
        K(2.05, slump(0.0), EASE_SMOOTH),
        K(2.40, slump(1.0), EASE_SMOOTH),
        K(2.70, slump(0.7), EASE_SMOOTH),
    ]
    return Clip("Chase_Fail", keys, priority="Action3",
                note="Loses grip, flung like a starfish, face-plants and bounces, twitches, shakes the dizzy "
                     "head, ends slumped on the heels, head hung.")


def clip_dive():
    # Two quick gather steps: left, then a deep right plant.
    step_l = mirror(sprint_pose_at(0.065))
    step_l = merge(step_l, P(lt=(-22, -4, -2, 0, -0.6, 0)))
    step_l = ik_leg(step_l, "L", -0.2, ANKLE_H, 0)
    plant = P(lt=(-28, 6, 0, 0, -0.95, 0), ut=(-8, -4, 0), hd=(36, 0, 0),
              lua=(-96, 0, -18), lla=(30, 0, 0), lh=(-10, 0, 0),      # arms flung back
              rua=(-92, 0, 18), rla=(34, 0, 0), rh=(-10, 0, 0),
              lul=(-14, 0, -4), lll=(-110, 0, 0), lf=(-30, 0, 0))
    plant["RightUpperLeg"] = full((60, 0, 4))
    plant = ik_leg(plant, "R", -0.55, ANKLE_H, 2)
    # Takeoff: right leg drives through, arms whip forward.
    takeoff = P(lt=(-58, 4, 0, 0, -0.3, -0.4), ut=(-6, -4, 0), hd=(58, 0, 0),
                lua=(160, 0, -12), lla=(14, 0, 0), rua=(156, 0, 12), rla=(16, 0, 0),
                lul=(90, 0, -4), lll=(-100, 0, 0), lf=(-10, 0, 0))
    takeoff["RightUpperLeg"] = full((0, 0, 4))
    takeoff = ik_leg(takeoff, "R", 1.0, 0.5, -55)
    drive = lerp_pose(plant, takeoff, 0.5)
    drive = ik_leg(drive, "R", 0.25, sole(-14), -14)
    # Superman: dead horizontal, fully stretched, legs together, toes pointed.
    fly = P(lt=(-88, 2, 0, 0, 0.2, -1.2), ut=(-4, 0, 0), hd=(72, 0, 0),
            lua=(178, 0, -10), lla=(2, 0, 0), lh=(0, 0, -6),
            rua=(178, 0, 10), rla=(2, 0, 0), rh=(0, 0, 6),
            lul=(2, 0, -2), lll=(-6, 0, 0), lf=(-60, 0, 0),
            rul=(-2, 0, 2), rll=(-4, 0, 0), rf=(-60, 0, 0))
    fly2 = add(fly, lt=(-2, 0, 0, 0, 0.08, -0.1), lua=(0, 0, -6), rua=(0, 0, 6), lul=(0, 0, -4), rul=(0, 0, 4))
    # Grab: arms slam shut around the animal, knees snap up to grip.
    grab = P(lt=(-70, 2, 0, 0, 0.0, -1.0), ut=(-12, 0, 0), hd=(36, 0, 0),
             lua=(140, -44, 22), lla=(80, 0, 0), lh=(0, 0, 20),
             rua=(140, 44, -22), rla=(80, 0, 0), rh=(0, 0, -20),
             lul=(60, 0, -6), lll=(-110, 0, 0), lf=(-20, 0, 0),
             rul=(30, 0, 6), rll=(-90, 0, 0), rf=(-30, 0, 0))
    swing = P(lt=(-30, 0, 0, 0, -0.42, -0.5), ut=(-12, 0, 0), hd=(4, 0, 0),
              lua=(112, -40, 14), lla=(70, 0, 0), lh=(0, 0, 20),
              rua=(112, 40, -14), rla=(70, 0, 0), rh=(0, 0, -20),
              lul=(64, 0, -6), lll=(-96, 0, 0), lf=(-10, 0, 0),
              rul=(44, 0, 6), rll=(-74, 0, 0), rf=(-10, 0, 0))
    swing = ground(swing, "LR", 0.18)
    land = hold_pose(ty=-0.8, lean=6, upper=add(HOLD_UPPER, ut=(-8, 0, 0), hd=(-8, 0, 0)))
    end = hold_pose()
    keys = [
        *sprint_lead_in(),
        K(0.19, step_l, EASE_SMOOTH, markers=["FootL"]),
        K(0.27, plant, EASE_ACCEL, markers=["FootR"]),
        K(0.32, drive, EASE_LINEAR),
        K(0.36, takeoff, EASE_SETTLE),
        K(0.42, fly, EASE_LINEAR),
        K(0.52, fly2, EASE_SETTLE),
        K(0.56, grab, EASE_SMOOTH, markers=["Grab"]),
        K(0.68, swing, EASE_ACCEL),
        K(0.78, land, EASE_SETTLE, markers=["Land"]),
        K(0.90, end, EASE_SMOOTH),
    ]
    return Clip("Chase_Dive", keys, priority="Action3",
                note="Gather steps, arms flung back, superman dive held dead horizontal, arms slam shut on "
                     "contact, swings into the Hold pose (the last key equals Chase_Hold's first key).")


def clip_leap():
    # Plant: deep crouch with a twisting wind-up.
    load = P(lt=(-20, -20, 0, 0, -1.0, 0), ut=(-16, -30, 0), hd=(30, 40, 0),
             lua=(-70, 0, -24), lla=(40, 0, 0), rua=(-50, 0, 30), rla=(60, 0, 0),
             rul=(-20, 0, 4), rll=(-100, 0, 0), rf=(-30, 0, 0))
    load["LeftUpperLeg"] = full((66, 0, -4))
    load = ik_leg(load, "L", -0.55, ANKLE_H, 4)
    takeoff = P(lt=(-10, 10, 0, 0, 0.1, -0.3), ut=(6, 10, 0), hd=(26, -10, 0),
                lua=(160, 0, -26), lla=(30, 0, 0), rua=(170, 0, 26), rla=(20, 0, 0),
                rul=(100, 0, 4), rll=(-110, 0, 0), rf=(0, 0, 0))
    takeoff["LeftUpperLeg"] = full((0, 0, -4))
    takeoff = ik_leg(takeoff, "L", 0.6, 0.6, -55)
    # Corkscrew: tucked, the pelvis and chest wind round (root can't spin).
    spin1 = P(lt=(-6, 40, 10, 0, 1.1, -0.5), ut=(4, 36, 6), hd=(14, -24, 0),
              lua=(70, 30, -10), lla=(130, 0, 0), rua=(70, -30, 10), rla=(130, 0, 0),
              lul=(100, 0, -6), lll=(-130, 0, 0), lf=(-10, 0, 0),
              rul=(90, 0, 6), rll=(-126, 0, 0), rf=(-10, 0, 0))
    spin2 = P(lt=(-4, 70, 12, 0, 1.45, -0.7), ut=(2, 58, 8), hd=(16, -50, 0),
              lua=(64, 36, -6), lla=(136, 0, 0), rua=(64, -36, 6), rla=(136, 0, 0),
              lul=(104, 0, -6), lll=(-136, 0, 0), lf=(-10, 0, 0),
              rul=(40, 0, 6), rll=(-60, 0, 0), rf=(-20, 0, 0))
    # Unfurl: heroic spread, arms thrown wide, legs split.
    unfurl = P(lt=(-14, 18, 0, 0, 1.4, -0.9), ut=(-8, 6, 0), hd=(20, -10, 0),
               lua=(110, 0, -80), lla=(10, 0, 0), lh=(0, 0, -10),
               rua=(110, 0, 80), rla=(10, 0, 0), rh=(0, 0, 10),
               lul=(90, 0, -10), lll=(-110, 0, 0), lf=(-10, 0, 0),
               rul=(-20, 0, 8), rll=(-50, 0, 0), rf=(-30, 0, 0))
    clamp = P(lt=(-18, 0, 0, 0, 1.15, -0.9), ut=(-20, 0, 0), hd=(-8, 0, 0),
              lua=(108, -44, 22), lla=(86, 0, 0), lh=(0, 0, 20),
              rua=(108, 44, -22), rla=(86, 0, 0), rh=(0, 0, -20),
              lul=(86, 0, -6), lll=(-116, 0, 0), lf=(-10, 0, 0),
              rul=(76, 0, 6), rll=(-106, 0, 0), rf=(-10, 0, 0))
    drop = merge(clamp, P(lt=(-6, 0, 0, 0, 0.45, -0.6),
                         lul=(40, 0, -6), lll=(-60, 0, 0), lf=(-20, 0, 0),
                         rul=(30, 0, 6), rll=(-50, 0, 0), rf=(-20, 0, 0)))
    land = hold_pose(ty=-0.82, lean=4, upper=add(HOLD_UPPER, ut=(-10, 0, 0), hd=(-8, 0, 0)))
    end = hold_pose()
    keys = [
        *sprint_lead_in(),
        K(0.20, load, EASE_ACCEL, markers=["FootL"], joint_ease=ARMS_LINEAR),  # arms swing down-forward-up
        K(0.29, takeoff, EASE_SETTLE),
        K(0.36, spin1, EASE_LINEAR),
        K(0.43, spin2, EASE_SETTLE, joint_ease=ARMS_LINEAR),
        K(0.50, unfurl, EASE_SMOOTH, joint_ease=ARMS_LINEAR),
        K(0.56, clamp, EASE_SMOOTH, markers=["Grab"]),
        K(0.68, drop, EASE_ACCEL),
        K(0.78, land, EASE_SETTLE, markers=["Land"]),
        K(0.90, end, EASE_SMOOTH),
    ]
    return Clip("Chase_Leap", keys, priority="Action3",
                note="Twisting wind-up, corkscrew leap (pelvis 70 / chest 58 degree twist, tucked), heroic "
                     "spread, clamps on, drops into Hold (the last key equals Chase_Hold's first key).")


# ---- automatic floor clean-up --------------------------------------------
# Joint-angle interpolation between two keys can swing a foot (or a hand)
# through the ground even when both keys are clean. After a clip is built,
# floor_fix() samples it at 60 fps and, at the worst dip of each bad segment,
# inserts an in-between key: the pose the curve already has at that moment,
# with the dipping foot lifted by bending that leg a little more (or, for any
# other body part, by raising the root). The split segment keeps its overall
# easing (InOut becomes Out + In). Inserted keys are ordinary keys in the
# Animation Editor. Disable per clip with Clip(..., floor=False).
FLOOR_TOLERANCE = 0.065


def mat_to_euler(m):
    """Inverse of angles(): R = Rx*Ry*Rz -> degrees (rx, ry, rz)."""
    sy = max(-1.0, min(1.0, m[0][2]))
    ry = math.asin(sy)
    if abs(sy) < 0.9999:
        rx = math.atan2(-m[1][2], m[2][2])
        rz = math.atan2(-m[0][1], m[0][0])
    else:
        rx = math.atan2(m[2][1], m[1][1])
        rz = 0.0
    return (math.degrees(rx), math.degrees(ry), math.degrees(rz))


def sampled_to_pose(sp):
    out = {}
    for j, v in sp.items():
        if v[0] == "M":
            out[j] = tuple(round(a, 3) for a in mat_to_euler(v[1])) + tuple(round(a, 4) for a in v[2])
        else:
            out[j] = full(v)
    return out


def lift(pose):
    """Clear the ground: bend the leg of a dipping foot, else raise the root."""
    pose = dict(pose)
    for _ in range(40):
        w = fk(pose)
        lo, part = min((lowest(w, p), p) for p in JOINTS)
        if lo >= 0.0:
            break
        if part.endswith("Foot") or part.endswith("LowerLeg"):
            side = "Left" if part.startswith("Left") else "Right"
            ul, ll, ft = side + "UpperLeg", side + "LowerLeg", side + "Foot"
            a, b, f = full(pose.get(ul, (0,) * 6)), full(pose.get(ll, (0,) * 6)), full(pose.get(ft, (0,) * 6))
            d = 3.0
            if b[0] - d < -150:
                lt = full(pose.get("LowerTorso", (0,) * 6))
                pose["LowerTorso"] = lt[:4] + (lt[4] - lo,) + lt[5:]
                continue
            pose[ul] = (a[0] + d * 0.5,) + a[1:]
            pose[ll] = (b[0] - d,) + b[1:]
            pose[ft] = (f[0] + d * 0.5,) + f[1:]
        else:
            lt = full(pose.get("LowerTorso", (0,) * 6))
            pose["LowerTorso"] = lt[:4] + (lt[4] - lo,) + lt[5:]
    return pose


def euler_near(m, ref):
    """Euler angles (degrees) of rotation matrix m written as close to `ref`
    as possible: the same rotation, but continuous with the neighbouring keys
    (mat_to_euler alone wraps to +-180, which reads as a >180 degree swing)."""
    rx, ry, rz = mat_to_euler(m)
    best = None
    for cand in ((rx, ry, rz), (rx + 180, 180 - ry, rz + 180)):
        c = tuple(v + 360 * round((r - v) / 360) for v, r in zip(cand, ref))
        d = sum(abs(v - r) for v, r in zip(c, ref))
        if best is None or d < best[0]:
            best = (d, c)
    return best[1]


def euler_at(clip, i, t):
    """Per joint: the authored (Euler-lerp) value between keys i and i+1 at t."""
    a, b = clip.keys[i], clip.keys[i + 1]
    u = (t - a.t) / (b.t - a.t)
    out = {}
    for j in clip.joints:
        va, vb = full(a.pose.get(j, (0,) * 6)), full(b.pose.get(j, (0,) * 6))
        w = ease(*a.joint_ease.get(j, a.ease), u)
        out[j] = tuple(x + d * w for x, d in zip(va, route_delta(va, vb)))
    return out


def sampled_near(clip, i, t, authored=()):
    """The pose the curve has at t (between keys i, i+1) as key data, each
    joint's Euler numbers continuous with the authored route; joints in
    `authored` take the authored Euler route itself instead of the slerp."""
    sp = clip.sample(t)
    ref = euler_at(clip, i, t)
    out = {}
    for j, v in sp.items():
        if j in authored:
            out[j] = tuple(round(x, 3) for x in ref[j][:3]) + tuple(round(x, 4) for x in ref[j][3:])
        elif v[0] == "M":
            out[j] = tuple(round(x, 3) for x in euler_near(v[1], ref[j][:3])) + tuple(round(x, 4) for x in v[2])
        else:
            out[j] = full(v)
    return out


def split_ease(e):
    if e[0] in ("CubicV2", "Cubic"):
        return SPLIT.get(e[1], (e, e))
    return (e, e)


def insert_key(clip, i, t, pose):
    """Insert `pose` at time t between keys i and i+1; the segment keeps its
    overall easing (InOut becomes Out + In)."""
    a = clip.keys[i]
    first, second = split_ease(a.ease)
    jf = {j: split_ease(e)[0] for j, e in a.joint_ease.items()}
    js = {j: split_ease(e)[1] for j, e in a.joint_ease.items()}
    a.ease, a.joint_ease = first, jf
    clip.keys.insert(i + 1, K(t, pose, second, joint_ease=js))


def route_fix(clip, max_inserts=24):
    """Roblox takes the shortest way between two keys' rotations. Where a
    joint's authored Euler numbers describe a different route (a swing of more
    than 180 degrees, e.g. an arm pumped from behind the back, down past the
    hip and up overhead), or the turn is so big (> FLIP_MAX_ROT) that the
    shortest way is a coin toss, insert an in-between key on the authored
    route at the segment's midpoint, so each half is short and unambiguous."""
    inserted = 0
    i = 0
    while i < len(clip.keys) - 1 and inserted < max_inserts:
        a, b = clip.keys[i], clip.keys[i + 1]
        bad = set()
        for j in clip.joints:
            rot, dev = joint_flags(a.pose.get(j, (0,) * 6), b.pose.get(j, (0,) * 6))
            if rot > FLIP_MAX_ROT or dev > FLIP_MAX_PATH:
                bad.add(j)
        if not bad or b.t - a.t < 0.006:
            i += 1
            continue
        t = round((a.t + b.t) / 2, 4)
        insert_key(clip, i, t, sampled_near(clip, i, t, authored=bad))
        inserted += 1   # re-check the first half (i) on the next pass
    clip.route_inserted = inserted
    return clip


# Halves of a split CubicV2 key (In = slow start, Out = fast start).
SPLIT = {"InOut": (("CubicV2", "In"), ("CubicV2", "Out")),
         "In": (("CubicV2", "In"), EASE_LINEAR),
         "Out": (EASE_LINEAR, ("CubicV2", "Out"))}


def floor_fix(clip, max_inserts=14):
    if not clip.floor or "LowerTorso" not in clip.joints:
        return clip
    for k in clip.keys:  # keys themselves first
        w = fk(k.pose)
        if min(lowest(w, p) for p in JOINTS) < -FLOOR_TOLERANCE:
            k.pose = lift(k.pose)
    inserted = 0
    while inserted < max_inserts:
        worst = None
        for i in range(len(clip.keys) - 1):
            a, b = clip.keys[i], clip.keys[i + 1]
            n = max(2, int((b.t - a.t) * 60))
            for s_ in range(1, n):
                t = a.t + (b.t - a.t) * s_ / n
                w = fk_sample(clip.sample(t))
                lo = min(lowest(w, p) for p in JOINTS)
                if lo < -FLOOR_TOLERANCE and (worst is None or lo < worst[0]):
                    worst = (lo, i, round(t, 3))
        if worst is None:
            break
        _, i, t = worst
        a = clip.keys[i]
        pose = lift(sampled_near(clip, i, t))
        insert_key(clip, i, t, pose)
        inserted += 1
    clip.inserted = inserted
    return clip


def build_clips():
    CLIPS_CACHE.clear()
    CLIPS_CACHE["Chase_Sprint"] = floor_fix(route_fix(clip_sprint()))
    order = [clip_notice, clip_standoff, clip_launch, None, clip_sprint_b, clip_boost, clip_dash, clip_stumble,
             clip_dive, clip_leap, clip_hold, clip_tug, clip_victory, clip_victory_b, clip_lasso, clip_fail,
             clip_brace, clip_heave, clip_slip]
    clips = []
    for fn in order:
        c = CLIPS_CACHE["Chase_Sprint"] if fn is None else floor_fix(route_fix(fn()))
        CLIPS_CACHE[c.name] = c
        clips.append(c)
    return clips


# ==========================================================================
# Output: .rbxmx
# ==========================================================================
_ref = [0]


def ref():
    _ref[0] += 1
    return "RBX%032X" % _ref[0]


def fmt(x):
    s = "%.6f" % x
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def cframe_xml(v):
    R = angles(*v[:3])
    vals = [("X", v[3]), ("Y", v[4]), ("Z", v[5])]
    for i in range(3):
        for j in range(3):
            vals.append(("R%d%d" % (i, j), R[i][j]))
    inner = "".join("<%s>%s</%s>" % (k, fmt(x), k) for k, x in vals)
    return '<CoordinateFrame name="CFrame">%s</CoordinateFrame>' % inner


def pose_xml(name, key, clip, children_of, indent):
    pad = "\t" * indent
    used = name in clip.joints
    v = key.pose.get(name, (0,) * 6) if used else (0,) * 6
    st, di = key.joint_ease.get(name, key.ease) if used else EASE_LINEAR
    out = [
        f'{pad}<Item class="Pose" referent="{ref()}">',
        f"{pad}\t<Properties>",
        f'{pad}\t\t<string name="Name">{name}</string>',
        f"{pad}\t\t{cframe_xml(full(v))}",
        f'{pad}\t\t<token name="EasingDirection">{DIRECTION[di]}</token>',
        f'{pad}\t\t<token name="EasingStyle">{STYLE[st]}</token>',
        f'{pad}\t\t<float name="Weight">{1 if used else 0}</float>',
        f"{pad}\t</Properties>",
    ]
    for c in children_of.get(name, []):
        out.extend(pose_xml(c, key, clip, children_of, indent + 1))
    out.append(f"{pad}</Item>")
    return out


def needed_joints(clip):
    need = set()
    for j in clip.joints:
        while j != "HumanoidRootPart":
            need.add(j)
            j = RIG[j][0]
    return need


def clip_xml(clip):
    need = needed_joints(clip)
    children_of = {}
    for j in JOINTS:
        if j in need:
            children_of.setdefault(RIG[j][0], []).append(j)
    lines = [
        '<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">',
        f'\t<Item class="KeyframeSequence" referent="{ref()}">',
        "\t\t<Properties>",
        f'\t\t\t<string name="Name">{clip.name}</string>',
        f'\t\t\t<bool name="Loop">{"true" if clip.loop else "false"}</bool>',
        f'\t\t\t<token name="Priority">{PRIORITY[clip.priority]}</token>',
        '\t\t\t<float name="AuthoredHipHeight">2</float>',
        "\t\t</Properties>",
    ]
    for i, k in enumerate(clip.keys):
        lines += [
            f'\t\t<Item class="Keyframe" referent="{ref()}">',
            "\t\t\t<Properties>",
            f'\t\t\t\t<string name="Name">Keyframe</string>',
            f'\t\t\t\t<float name="Time">{fmt(k.t)}</float>',
            "\t\t\t</Properties>",
        ]
        # HumanoidRootPart placeholder pose (identity, weight 0) holds the tree.
        hrp = [
            f'\t\t\t<Item class="Pose" referent="{ref()}">',
            "\t\t\t\t<Properties>",
            '\t\t\t\t\t<string name="Name">HumanoidRootPart</string>',
            f"\t\t\t\t\t{cframe_xml((0,) * 6)}",
            '\t\t\t\t\t<token name="EasingDirection">0</token>',
            '\t\t\t\t\t<token name="EasingStyle">0</token>',
            '\t\t\t\t\t<float name="Weight">0</float>',
            "\t\t\t\t</Properties>",
        ]
        lines += hrp
        for c in children_of.get("HumanoidRootPart", []):
            lines += pose_xml(c, k, clip, children_of, 4)
        lines.append("\t\t\t</Item>")
        for m in k.markers:
            lines += [
                f'\t\t\t<Item class="KeyframeMarker" referent="{ref()}">',
                "\t\t\t\t<Properties>",
                f'\t\t\t\t\t<string name="Name">{m}</string>',
                '\t\t\t\t\t<string name="Value"></string>',
                "\t\t\t\t</Properties>",
                "\t\t\t</Item>",
            ]
        lines.append("\t\t</Item>")
    lines += ["\t</Item>", "</roblox>", ""]
    return "\n".join(lines)


def data_luau(clips):
    """Every clip as plain Luau data. Shared.Chase.ClipBuilder turns it into
    KeyframeSequence instances at runtime (Rojo doesn't have to sync model
    files, which didn't arrive in Studio)."""
    out = [
        "--!strict",
        "-- GENERATED by assets/animation/chase_r15.py -- do not edit by hand.",
        "-- The player chase clips as data. Shared.Chase.ClipBuilder builds the",
        "-- KeyframeSequences from it (see docs/CHASE.md, Animations).",
        "-- pose = { rx, ry, rz (degrees), tx, ty, tz (studs), easingStyle, easingDirection, weight }",
        "-- (Enum.PoseEasingStyle / PoseEasingDirection values; rotation is CFrame.Angles order)",
        "return {",
        "\tparents = {",
    ]
    for j in JOINTS:
        out.append(f'\t\t{j} = "{RIG[j][0]}",')
    out.append("\t},")
    out.append("\tclips = {")
    for clip in clips:
        need = needed_joints(clip)
        out.append(f"\t\t{clip.name} = {{")
        out.append(f'\t\t\tloop = {"true" if clip.loop else "false"},')
        out.append(f"\t\t\tpriority = {PRIORITY[clip.priority]},")
        out.append("\t\t\tkeys = {")
        for k in clip.keys:
            marks = ", ".join(f'"{m}"' for m in k.markers)
            out.append(f"\t\t\t\t{{ t = {fmt(k.t)}, markers = {{ {marks} }}, poses = {{")
            for j in JOINTS:
                if j not in need:
                    continue
                used = j in clip.joints
                v = full(k.pose.get(j, (0,) * 6)) if used else (0.0,) * 6
                st, di = k.joint_ease.get(j, k.ease) if used else EASE_LINEAR
                nums = ", ".join(fmt(x) for x in v)
                out.append(f"\t\t\t\t\t{j} = {{ {nums}, {STYLE[st]}, {DIRECTION[di]}, {1 if used else 0} }},")
            out.append("\t\t\t\t} },")
        out.append("\t\t\t},")
        out.append("\t\t},")
    out.append("\t},")
    out.append("}")
    out.append("")
    return "\n".join(out)


def info_luau(clips):
    out = [
        "--!strict",
        "-- GENERATED by assets/animation/chase_r15.py -- do not edit by hand;",
        "-- edit the clip in that script and re-run it (python3 assets/animation/chase_r15.py).",
        "-- One entry per player chase clip in ReplicatedStorage.Shared.Chase.Animations.",
        "--   length       seconds (last keyframe time)",
        "--   looped       KeyframeSequence.Loop",
        "--   priority     Enum.AnimationPriority name",
        "--   groundSpeed  studs/s the planted foot travels at playback speed 1",
        "--                (locomotion loops only): AdjustSpeed(velocity / groundSpeed)",
        "--   markers      KeyframeMarker names and times (GetMarkerReachedSignal)",
        "--   joints       joints the clip animates (others are left to lower tracks)",
        "--   note         what the clip does / how it connects to the others",
        "",
        "export type Marker = { name: string, time: number }",
        "export type Info = {",
        "\tlength: number,",
        "\tlooped: boolean,",
        "\tpriority: string,",
        "\tgroundSpeed: number?,",
        "\tmarkers: { Marker },",
        "\tjoints: { string },",
        "\tnote: string,",
        "}",
        "",
        "local AnimationInfo: { [string]: Info } = {",
    ]
    for c in clips:
        out.append(f"\t{c.name} = {{")
        out.append(f"\t\tlength = {fmt(c.length)},")
        out.append(f"\t\tlooped = {'true' if c.loop else 'false'},")
        out.append(f'\t\tpriority = "{c.priority}",')
        if c.ground_speed:
            out.append(f"\t\tgroundSpeed = {c.ground_speed:.2f},")
        ms = [(m, k.t) for k in c.keys for m in k.markers]
        out.append("\t\tmarkers = {" + ", ".join(f'{{ name = "{m}", time = {fmt(t)} }}' for m, t in ms) + "},")
        out.append("\t\tjoints = { " + ", ".join(f'"{j}"' for j in c.joints) + " },")
        out.append(f'\t\tnote = "{c.note}",')
        out.append("\t},")
    out += ["}", "", "return AnimationInfo", ""]
    return "\n".join(out)


# ==========================================================================
# Diagnostics
# ==========================================================================
def report(clips):
    for c in clips:
        print(f"{c.name}  len={c.length}  loop={c.loop}  {c.priority}")
        for k in c.keys:
            w = fk(k.pose)
            lf, rf = lowest(w, "LeftFoot"), lowest(w, "RightFoot")
            other = min((lowest(w, p), p) for p in JOINTS if not p.endswith("Foot"))
            flag = ""
            if min(lf, rf) < -0.05 or other[0] < -0.05:
                flag = "  <-- below ground"
            print(f"  t={k.t:5.3f}  footL={lf:5.2f} footR={rf:5.2f}  lowest other={other[0]:5.2f} ({other[1]})"
                  f"  {' '.join(k.markers)}{flag}")
        # check sampled frames too
        n = max(2, int(c.length * 30))
        worst = 9
        for i in range(n + 1):
            w = fk_sample(c.sample(c.length * i / n))
            worst = min(worst, min(lowest(w, p) for p in JOINTS))
        print(f"  lowest point over all frames: {worst:.2f}")
    sp = CLIPS_CACHE["Chase_Sprint"]
    zs = []
    for i in range(14):
        t = 0.13 * i / 13
        zs.append((t, fk_sample(sp.sample(t))["RightFoot"][1][2]))
    v = (zs[-1][1] - zs[0][1]) / (zs[-1][0] - zs[0][0])
    dev = max(abs(z - (zs[0][1] + v * t)) for t, z in zs)
    print(f"Sprint stance foot speed (FK) {v:.2f} studs/s, max deviation from constant {dev:.3f} studs")


# ---- flip check ------------------------------------------------------------
# Roblox interpolates each Pose's rotation along the SHORTEST quaternion path
# (as Clip.sample does). Euler numbers that differ by more than 180 degrees,
# or two orientations that are nearly opposite, make a limb take the other way
# round (an arm meant to swing forward past the hip flies up over the back).
# flipcheck() samples every clip at 120 fps exactly like Roblox and flags
#   ROT   a joint turning more than FLIP_MAX_ROT degrees between two keys
#   PATH  the shortest path leaving the route the authored Euler numbers
#         describe by more than FLIP_MAX_PATH degrees (the long-way-round case)
#   JUMP  a hand or foot moving more than FLIP_MAX_STEP studs in one 1/120 s
#         frame (in character space)
# and the same ROT/PATH test for the fades the game does between clips.
FLIP_FPS = 120
FLIP_MAX_ROT = 150.0
FLIP_MAX_PATH = 45.0
FLIP_FADE_RISK = 170.0
FLIP_MAX_STEP = 1.25   # 150 studs/s: faster than any intended snap
EXTREMITIES = ["LeftHand", "RightHand", "LeftFoot", "RightFoot"]

# (from clip, the part of it the fade can start from, to clip) for the fades
# the game does (src/client/Chase/Controller.luau, Training/RaceGame.luau):
# "all" = anywhere in the clip, "end" = its last key, (t0, t1) = a window.
TRANSITIONS = [
    ("Chase_Standoff", "all", "Chase_Launch"),
    ("Chase_Launch", "end", "Chase_Sprint"),
    ("Chase_Launch", "end", "Chase_Sprint_B"),
    ("Chase_Sprint", "all", "Chase_Boost"),
    ("Chase_Sprint_B", "all", "Chase_Boost"),
    ("Chase_Sprint", "all", "Chase_Dash"),
    ("Chase_Sprint_B", "all", "Chase_Dash"),
    ("Chase_Sprint", "all", "Chase_Stumble"),
    ("Chase_Sprint_B", "all", "Chase_Stumble"),
    ("Chase_Sprint", "all", "Chase_Dive"),
    ("Chase_Sprint_B", "all", "Chase_Dive"),
    ("Chase_Sprint", "all", "Chase_Leap"),
    ("Chase_Sprint_B", "all", "Chase_Leap"),
    ("Chase_Sprint", "all", "Chase_Victory"),
    ("Chase_Dive", "end", "Chase_Hold"),
    ("Chase_Leap", "end", "Chase_Hold"),
    ("Chase_Hold", "all", "Chase_Tug"),
    ("Chase_Hold", "all", "Chase_Victory"),
    ("Chase_Hold", "all", "Chase_Victory_B"),
    ("Chase_Hold", "all", "Chase_Fail"),
    ("Chase_Victory", (1.8, 2.2), "Chase_Lasso"),
    ("Chase_Victory_B", (1.8, 2.2), "Chase_Lasso"),
    ("Chase_Lasso", "end", "Chase_Brace"),
    ("Chase_Brace", "all", "Chase_Heave"),
    ("Chase_Brace", "all", "Chase_Slip"),
    ("Chase_Heave", "end", "Chase_Brace"),
    ("Chase_Slip", "end", "Chase_Brace"),
]


def quat_angle(qa, qb):
    d = abs(sum(i * j for i, j in zip(qa, qb)))
    return math.degrees(2 * math.acos(min(1.0, d)))


def rot_of(v):
    if v[0] == "M":
        return mat_to_quat(v[1])
    return mat_to_quat(angles(*full(v)[:3]))


def route_delta(va, vb):
    """The authored change between two keys' values: Euler differences, less
    any whole turns (a key at ry 720 after one at 0 is the same rotation; no
    one means a full spin, which Roblox can't play anyway)."""
    va, vb = full(va), full(vb)
    return tuple((y - x) - 360 * int((y - x) / 360) if i < 3 else y - x
                 for i, (x, y) in enumerate(zip(va, vb)))


def joint_flags(va, vb):
    """(shortest-path angle, worst deviation of that path from the Euler route)."""
    va, vb = full(va), full(vb)
    qa, qb = mat_to_quat(angles(*va[:3])), mat_to_quat(angles(*vb[:3]))
    rot = quat_angle(qa, qb)
    dv = route_delta(va, vb)
    dev = 0.0
    for u in (0.25, 0.5, 0.75):
        qs = slerp(qa, qb, u)
        qe = mat_to_quat(angles(*(x + d * u for x, d in zip(va[:3], dv[:3]))))
        dev = max(dev, quat_angle(qs, qe))
    return rot, dev


def flipcheck(clips, quiet=False):
    by_name = {c.name: c for c in clips}
    total = 0
    for c in clips:
        flags = []
        keys = c.keys
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            for j in c.joints:
                rot, dev = joint_flags(a.pose.get(j, (0,) * 6), b.pose.get(j, (0,) * 6))
                if rot > FLIP_MAX_ROT:
                    flags.append(f"ROT  {a.t:5.3f}->{b.t:5.3f} {j} turns {rot:.0f} deg")
                if dev > FLIP_MAX_PATH:
                    flags.append(f"PATH {a.t:5.3f}->{b.t:5.3f} {j} leaves the authored route by {dev:.0f} deg "
                                 f"{tuple(round(x) for x in full(a.pose.get(j, (0,) * 6))[:3])} -> "
                                 f"{tuple(round(x) for x in full(b.pose.get(j, (0,) * 6))[:3])}")
        if c.loop and keys:
            for j in c.joints:
                rot, _ = joint_flags(keys[-1].pose.get(j, (0,) * 6), keys[0].pose.get(j, (0,) * 6))
                if rot > 1.0:
                    flags.append(f"LOOP last key != first key at {j} ({rot:.0f} deg)")
        n = max(2, int(round(c.length * FLIP_FPS)))
        prev = None
        worst = (0.0, 0.0, "")
        for s in range(n + 1):
            t = c.length * s / n
            w = fk_sample(c.sample(t))
            pos = {p: w[p][1] for p in EXTREMITIES}
            if prev is not None:
                for p in EXTREMITIES:
                    d = math.dist(pos[p], prev[p])
                    if d > worst[0]:
                        worst = (d, t, p)
                    if d > FLIP_MAX_STEP:
                        flags.append(f"JUMP t={t:5.3f} {p} moves {d:.2f} studs in one frame")
            prev = pos
        total += len(flags)
        if not quiet or flags:
            print(f"{c.name}: {len(flags)} flag(s); fastest extremity {worst[0]:.2f} studs/frame "
                  f"({worst[0] * FLIP_FPS:.0f} studs/s, {worst[2]} at {worst[1]:.3f})")
            for f in flags[:40]:
                print("   ", f)
            if len(flags) > 40:
                print(f"    ... {len(flags) - 40} more")
    print("Transitions (fades between clips):")
    for src, when, dst in TRANSITIONS:
        if src not in by_name or dst not in by_name:
            continue
        a, b = by_name[src], by_name[dst]
        if when == "end":
            times = [a.length]
        else:
            t0, t1 = (0.0, a.length) if when == "all" else (min(when[0], a.length), min(when[1], a.length))
            times = [t0 + (t1 - t0) * i / 24 for i in range(25)]
        tt = 0.0
        target = b.sample(tt)
        worst = (0.0, 0.0, "")
        for t in times:
            sp = a.sample(t)
            for j in b.joints:
                if j not in a.joints:
                    continue
                ra = rot_of(sp.get(j, (0,) * 6))
                rb = rot_of(target.get(j, (0,) * 6))
                ang = quat_angle(ra, rb)
                if ang > worst[0]:
                    worst = (ang, t, j)
        # A fade blends the two tracks the shortest way too. Below ~170 degrees
        # that way is unambiguous (the limb swings straight across); only
        # near 180 can it pick the far side (round the back).
        bad = worst[0] > FLIP_FADE_RISK
        total += bad
        if not quiet or bad or worst[0] > FLIP_MAX_ROT:
            print(f"  {src} -> {dst}: biggest joint turn {worst[0]:.0f} deg ({worst[2]} from t={worst[1]:.2f})"
                  + ("  <-- FLIP RISK" if bad else "  (big, but direct)" if worst[0] > FLIP_MAX_ROT else ""))
    print(f"flip check: {total} flag(s) in total")
    return total


# ==========================================================================
# Preview renderer
# ==========================================================================
COLORS = {
    "LowerTorso": (90, 96, 110), "UpperTorso": (120, 128, 145), "Head": (235, 200, 80),
    "LeftUpperArm": (70, 110, 200), "LeftLowerArm": (80, 125, 215), "LeftHand": (150, 180, 240),
    "RightUpperArm": (220, 120, 60), "RightLowerArm": (230, 135, 70), "RightHand": (250, 190, 140),
    "LeftUpperLeg": (60, 95, 180), "LeftLowerLeg": (70, 110, 195), "LeftFoot": (40, 60, 120),
    "RightUpperLeg": (200, 100, 50), "RightLowerLeg": (215, 115, 60), "RightFoot": (130, 60, 30),
}
FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def camera(view):
    if view == "side":  # from the right, turned 18 degrees toward the front
        a = math.radians(18)
        f = (-math.cos(a), 0.0, math.sin(a))
    else:  # front-right three-quarter, a little from above
        a, e = math.radians(48), math.radians(14)
        c = (math.cos(a) * math.cos(e), math.sin(e), -math.sin(a) * math.cos(e))
        f = (-c[0], -c[1], -c[2])
    up = (0.0, 1.0, 0.0)
    r = (f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0])
    n = math.sqrt(sum(i * i for i in r))
    r = tuple(i / n for i in r)
    u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    return r, u, f


def draw_figure(draw, world, view, cx, cy, scale, offset_z=0.0):
    r, u, f = camera(view)
    dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    light = (0.4, 0.8, -0.45)
    ln = math.sqrt(sum(i * i for i in light))
    light = tuple(i / ln for i in light)
    polys = []
    parts = list(JOINTS)
    for p in parts:
        cs = part_corners(world[p], vis_size(p))
        cs = [(c[0], c[1], c[2] + offset_z) for c in cs]
        for fc in FACES:
            pts = [cs[i] for i in fc]
            a, b, c = pts[0], pts[1], pts[2]
            e1 = tuple(b[i] - a[i] for i in range(3))
            e2 = tuple(c[i] - a[i] for i in range(3))
            nrm = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            nn = math.sqrt(sum(i * i for i in nrm)) or 1
            nrm = tuple(i / nn for i in nrm)
            cen = tuple(sum(q[i] for q in pts) / 4 for i in range(3))
            pc = tuple(cen[i] - world[p][1][i] - (offset_z if i == 2 else 0) for i in range(3))
            if dot(nrm, pc) < 0:
                nrm = tuple(-i for i in nrm)
            if dot(nrm, f) > 0.02:
                continue  # back face
            shade = 0.45 + 0.55 * max(0.0, dot(nrm, light))
            col = tuple(int(min(255, ch * shade)) for ch in COLORS[p])
            depth = dot(cen, f)
            scr = [(cx + dot(q, r) * scale, cy - dot(q, u) * scale) for q in pts]
            polys.append((depth, scr, col))
    # face marker (nose) on the head
    hcf = world["Head"]
    nose = mat_vec(hcf[0], (0, -0.05, -0.75))
    np_ = (hcf[1][0] + nose[0], hcf[1][1] + nose[1], hcf[1][2] + nose[2] + offset_z)
    polys.sort(key=lambda x: -x[0])
    for _, scr, col in polys:
        draw.polygon(scr, fill=col, outline=(30, 30, 35))
    ns = (cx + dot(np_, r) * scale, cy - dot(np_, u) * scale)
    draw.ellipse([ns[0] - 3, ns[1] - 3, ns[0] + 3, ns[1] + 3], fill=(200, 40, 40))
    # bone lines (joint to joint) so limbs stay readable where boxes overlap
    def jp(part, local):
        cf = world[part]
        v = mat_vec(cf[0], local)
        q = (cf[1][0] + v[0], cf[1][1] + v[1], cf[1][2] + v[2] + offset_z)
        return (cx + dot(q, r) * scale, cy - dot(q, u) * scale)
    for side, col in (("Left", (20, 50, 140)), ("Right", (150, 50, 10))):
        chain = [jp("LowerTorso", (-0.5 if side == "Left" else 0.5, -0.2, 0)),
                 jp(side + "LowerLeg", (0, 0.47, 0)), jp(side + "Foot", (0, 0, 0)),
                 jp(side + "Foot", (0, -0.1, -0.5))]
        draw.line(chain, fill=col, width=3)
        chain = [jp(side + "UpperArm", (0.5 if side == "Left" else -0.5, 0.39, 0)),
                 jp(side + "LowerArm", (0, 0.26, 0)), jp(side + "Hand", (0, 0.125, 0)),
                 jp(side + "Hand", (0, -0.2, 0))]
        draw.line(chain, fill=col, width=3)


def render_sheet(clip, path, frames=10, font=None):
    from PIL import Image, ImageDraw
    cw, ch, scale = 190, 250, 30
    W, H = cw * frames, 34 + ch * 2
    img = Image.new("RGB", (W, H), (245, 243, 238))
    d = ImageDraw.Draw(img)
    title = f"{clip.name}   {clip.length:.2f}s  {'loop' if clip.loop else 'once'}  {clip.priority}"
    if clip.ground_speed:
        title += f"  groundSpeed {clip.ground_speed:.1f}"
    d.text((8, 8), title, fill=(20, 20, 20), font=font)
    for row, view in enumerate(("side", "q")):
        for i in range(frames):
            t = clip.length * i / (frames - 1)
            draw_cell(d, clip, t, view, i * cw, 34 + row * ch, cw, ch, scale, font)
    img.save(path)


def draw_cell(d, clip, t, view, x0, y0, cw, ch, scale, font):
    world = fk_sample(clip.sample(t))
    gy = y0 + ch - 30
    cx = x0 + cw / 2
    d.rectangle([x0 + 2, y0 + 2, x0 + cw - 2, y0 + ch - 2], outline=(210, 205, 195))
    if view == "side":
        d.line([x0 + 6, gy, x0 + cw - 6, gy], fill=(110, 90, 60), width=2)
        for k in range(-3, 4):
            d.line([cx + k * scale, gy, cx + k * scale, gy + 4], fill=(150, 130, 100))
    else:
        r, u, f = camera("q")
        pts = []
        for gx, gz in ((-2.5, -3), (2.5, -3), (2.5, 3), (-2.5, 3)):
            p = (gx, 0, gz)
            pts.append((cx + sum(p[i] * r[i] for i in range(3)) * scale,
                        gy - sum(p[i] * u[i] for i in range(3)) * scale))
        d.polygon(pts, fill=(225, 218, 200), outline=(170, 150, 120))
    cyy = gy
    draw_figure(d, world, view, cx, cyy, scale)
    lo = min(lowest(world, p) for p in JOINTS)
    col = (200, 30, 30) if lo < -0.06 else (40, 40, 40)
    lab = f"{t:.2f}s"
    mk = [m for k in clip.keys for m in k.markers if abs(k.t - t) < 0.02]
    if mk:
        lab += " " + ",".join(mk)
    d.text((x0 + 8, y0 + 6), lab, fill=col, font=font)
    if lo < -0.06:
        d.text((x0 + 8, y0 + 20), f"below ground {lo:.2f}", fill=col, font=font)


def render_overview(clips, path, font=None):
    from PIL import Image, ImageDraw
    frames, cw, ch, scale = 10, 130, 165, 19
    W, H = 150 + cw * frames, ch * len(clips)
    img = Image.new("RGB", (W, H), (245, 243, 238))
    d = ImageDraw.Draw(img)
    for row, c in enumerate(clips):
        d.text((6, row * ch + 8), c.name, fill=(20, 20, 20), font=font)
        d.text((6, row * ch + 26), f"{c.length:.2f}s {'loop' if c.loop else ''}", fill=(80, 80, 80), font=font)
        for i in range(frames):
            t = c.length * i / (frames - 1)
            draw_cell(d, c, t, "side", 150 + i * cw, row * ch, cw, ch, scale, font)
    img.save(path)


def load_font():
    try:
        from PIL import ImageFont
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    except Exception:
        return None


# ==========================================================================
def main(argv):
    clips = build_clips()
    with open(DATA_PATH, "w", encoding="utf-8") as fh:
        fh.write(data_luau(clips))
    with open(INFO_PATH, "w", encoding="utf-8") as fh:
        fh.write(info_luau(clips))
    if "--rbxmx" in argv:
        # Optional: KeyframeSequence model files, for File > Import in Studio.
        os.makedirs(RBXMX_DIR, exist_ok=True)
        for c in clips:
            with open(os.path.join(RBXMX_DIR, c.name + ".rbxmx"), "w", encoding="utf-8") as fh:
                fh.write(clip_xml(c))
    print(f"wrote {len(clips)} clips to {os.path.relpath(DATA_PATH, ROOT)} and {os.path.relpath(INFO_PATH, ROOT)}")
    if "--report" in argv:
        report(clips)
    if "--report" in argv or "--flipcheck" in argv:
        flipcheck(clips, quiet="--report" in argv and "--flipcheck" not in argv)
    if "--preview" in argv:
        only = [a for a in argv if not a.startswith("--")]
        font = load_font()
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        for c in clips:
            if only and c.name not in only:
                continue
            p = os.path.join(PREVIEW_DIR, "chase_" + c.name.replace("Chase_", "").lower() + ".png")
            render_sheet(c, p, font=font)
            print("preview", os.path.relpath(p, ROOT))
        if not only:
            p = os.path.join(PREVIEW_DIR, "chase_overview.png")
            render_overview(clips, p, font=font)
            print("preview", os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
