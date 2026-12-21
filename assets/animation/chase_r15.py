#!/usr/bin/env python3
"""Player (R15) animation clips for the wild-animal chase.

Writes every clip as a Roblox KeyframeSequence model file that Rojo syncs to
ReplicatedStorage.Shared.Chase.Animations.<ClipName>. They open in Studio's
Animation Editor like any other animation (right-click the KeyframeSequence >
"Load" in the editor's "..." menu, or drag it onto a rig), so the keys can also
be tweaked by hand there. If you edit a clip in Studio, export/save it over the
.rbxmx (or port the change back into this file) or the next run of this
script will overwrite it.

    python3 assets/animation/chase_r15.py            # write .rbxmx + AnimationInfo.luau
    python3 assets/animation/chase_r15.py --preview  # also render contact sheets
    python3 assets/animation/chase_r15.py --preview Chase_Sprint   # one clip's sheet
    python3 assets/animation/chase_r15.py --report   # per-key foot heights, lowest part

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
OUT_DIR = os.path.join(ROOT, "src", "shared", "Chase", "Animations")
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

# Easing presets. Roblox's PoseEasingDirection is the reverse of TweenService:
# Pose "In" starts fast and settles into the next key, Pose "Out" starts slow
# and speeds up into it.
EASE_SMOOTH = ("CubicV2", "InOut")
EASE_SETTLE = ("CubicV2", "In")    # fast out of this key, eases into the next
EASE_ACCEL = ("CubicV2", "Out")    # slow out of this key, snaps into the next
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
    """Pose easing as Roblox applies it (Pose 'Out' = curve forward = slow start)."""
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

    if direction == "Out":
        return fwd(t)
    if direction == "In":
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
SPRINT_TY = {0.000: -0.22, 0.0325: -0.34, 0.065: -0.40, 0.0975: -0.31, 0.130: -0.16, 0.200: 0.0, 0.260: -0.07}
# Pelvis yaw (ry) per key (+ = right hip forward) and the torso's counter-twist.
PELVIS_RY = {0.000: 9, 0.0325: 7, 0.065: 4, 0.0975: 0.5, 0.130: -3, 0.200: -8, 0.260: -9.5}
CHEST_RY = {0.000: -14, 0.0325: -12.5, 0.065: -10, 0.0975: -6, 0.130: -2, 0.200: 9, 0.260: 14}
PELVIS_RZ = {0.000: 1, 0.0325: 3, 0.065: 4, 0.0975: 3, 0.130: 2, 0.200: -1, 0.260: -1}
# Arms: (upper rx, lower rx) left / right. Right arm forward when left leg forward.
ARM_L = {0.000: (58, 96), 0.0325: (46, 93), 0.065: (30, 88), 0.0975: (8, 80), 0.130: (-16, 72), 0.200: (-56, 58), 0.260: (-66, 54)}
ARM_R = {0.000: (-62, 56), 0.0325: (-53, 58), 0.065: (-40, 62), 0.0975: (-14, 70), 0.130: (16, 80), 0.200: (58, 94), 0.260: (68, 100)}
# Head pitch counters the body lean; a small nod lags behind the root bob.
HEAD_RX = {0.000: 16, 0.0325: 14, 0.065: 13, 0.0975: 14, 0.130: 15, 0.200: 18, 0.260: 17}


def sprint_step_pose(t, lean_lt=-13.0, lean_ut=-8.0, arm_l=None, arm_r=None,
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

def clip_sprint():
    return Clip("Chase_Sprint", sprint_keys(), loop=True, priority="Action",
                ground_speed=SPRINT_SPEED,
                note="Full sprint, one stride cycle (right contact at 0, left at 0.3).")


def clip_sprint_b():
    # More desperate: deeper lean, head craned up, right arm reaching out for
    # the animal on its forward swing instead of pumping.
    keys = sprint_keys(lean_lt=-17.0, lean_ut=-12.0, head_extra=4.0)
    reach = {  # time -> (upper rx, upper ry twist, lower rx, chest ry extra)
        0.200: (78, 8, 40, 4),
        0.260: (102, 12, 20, 8),
        0.300: (112, 14, 12, 10),
        0.3325: (110, 14, 14, 10),
        0.365: (104, 12, 18, 8),
        0.3975: (80, 8, 36, 6),
        0.430: (40, 4, 62, 2),
    }
    out = []
    for k in keys:
        p = dict(k.pose)
        if round(k.t, 4) in reach:
            urx, ury, lrx, cry = reach[round(k.t, 4)]
            p["RightUpperArm"] = full((urx, ury, -8))
            p["RightLowerArm"] = full((lrx, 0, 0))
            p["RightHand"] = full((10, 0, 0))
            ut = full(p["UpperTorso"])
            p["UpperTorso"] = (ut[0], ut[1] + cry) + ut[2:]
            hd = full(p["Head"])
            p["Head"] = (hd[0], hd[1] - cry * 0.8) + hd[2:]
        out.append(K(k.t, p, k.ease, k.markers, k.joint_ease))
    return Clip("Chase_Sprint_B", out, loop=True, priority="Action",
                ground_speed=SPRINT_SPEED,
                note="Sprint variation: deeper lean, right arm reaches for the animal every stride.")


# The coiled "ready" crouch that Notice ends on and Launch starts from:
# left foot forward, right foot back, right hand pointing at the animal.
def ready_pose(deeper=0.0):
    p = P(
        lt=(-26, -6, 2, 0, -0.5 - deeper, 0),
        ut=(-14, 10, -2),
        hd=(30, -4, 0),
        lua=(-38, 0, -10), lla=(72, 0, 0), lh=(-10, 0, 0),
        rua=(122, 14, -8), rla=(10, 0, 0), rh=(-6, 0, 0),
    )
    p["LeftUpperLeg"] = full((60, 0, -6))
    p["RightUpperLeg"] = full((5, 0, 8))
    p = ik_leg(p, "L", -0.7, ANKLE_H, 0)
    p = ik_leg(p, "R", 1.2, sole(-55), -55)
    return p


def clip_notice():
    neutral = P()
    startle = P(
        lt=(3, 0, 0, 0, 0.06, 0),
        ut=(5, -4, 0),
        hd=(10, 6, 0),
        lua=(-6, 0, -12), lla=(22, 0, 0),
        rua=(-4, 0, 12), rla=(24, 0, 0),
    )
    startle = ground(startle, "LR")
    snap = P(
        lt=(-6, -2, 0, 0, -0.12, 0),
        ut=(-6, 4, 0),
        hd=(-4, -2, 0),            # eyes lock on, chin down
        lua=(-16, 0, -14), lla=(40, 0, 0),
        rua=(30, 6, 10), rla=(40, 0, 0),
    )
    snap = ground(snap, "LR")
    drop = ready_pose(deeper=0.12)  # overshoot into the crouch
    drop = add(drop, ut=(-4, 0, 0), hd=(4, 0, 0), rua=(6, 0, 0))
    coiled = ready_pose()
    hold = add(ready_pose(deeper=0.04), ut=(-2, 2, 0), hd=(2, 0, 0), rua=(2, 0, 0))
    keys = [
        K(0.00, neutral, EASE_SETTLE),
        K(0.10, startle, EASE_ACCEL),
        K(0.20, snap, EASE_SETTLE, joint_ease={"Head": EASE_SETTLE}),
        K(0.48, drop, EASE_SMOOTH),
        K(0.70, coiled, EASE_SMOOTH),
        K(1.10, hold, EASE_SMOOTH, markers=["Ready"]),
    ]
    return Clip("Chase_Notice", keys, priority="Action",
                note="Spots the animal: startle, head snap, drop into a coiled sprinter's crouch.")


def clip_launch():
    start = add(ready_pose(deeper=0.04), ut=(-2, 2, 0), hd=(2, 0, 0), rua=(2, 0, 0))
    sink = add(ready_pose(deeper=0.14), lt=(-4, 0, 0), ut=(-2, 0, 0), rua=(-10, 0, 0), lua=(-8, 0, 0))
    sink = ik_leg(ik_leg(sink, "L", -0.7, ANKLE_H, 0), "R", 1.2, sole(-55), -55)
    # Drive: left leg pushes, right knee punches through, arms swing hard.
    drive = P(
        lt=(-34, 6, -2, 0, -0.55, 0),
        ut=(-10, -12, 2),
        hd=(40, 6, 0),
        lua=(82, 0, 8), lla=(92, 0, 0), lh=(-10, 0, 0),
        rua=(-70, 0, 10), rla=(50, 0, 0), rh=(-10, 0, 0),
    )
    drive["RightUpperLeg"] = full((100, 0, 4))
    drive["RightLowerLeg"] = full((-118, 0, 0))
    drive["RightFoot"] = full((-8, 0, 0))
    drive = ik_leg(drive, "L", 0.25, ANKLE_H, 0)
    # Left toe-off: fully extended push leg, right knee high.
    push = P(
        lt=(-30, 9, -2, 0, -0.34, 0),
        ut=(-10, -16, 2),
        hd=(37, 6, 0),
        lua=(62, 0, 6), lla=(94, 0, 0), lh=(-10, 0, 0),
        rua=(-66, 0, 6), rla=(56, 0, 0), rh=(-10, 0, 0),
    )
    push["RightUpperLeg"] = full((98, 0, 4))
    push["RightLowerLeg"] = full((-100, 0, 0))
    push["RightFoot"] = full((4, 0, 0))
    push = ik_leg(push, "L", 1.3, sole(-45), -45)
    # Flight: right leg reaching for the first stride, left heel kicking up.
    flight = P(
        lt=(-20, 9, 0, 0, -0.12, 0),
        ut=(-9, -15, 0),
        hd=(26, 5, 0),
        lua=(54, 0, 6), lla=(92, 0, 0), lh=(-8, 0, 0),
        rua=(-60, 0, 4), rla=(54, 0, 0), rh=(-8, 0, 0),
        rul=(58, 0, 2), rll=(-34, 0, 0), rf=(2, 0, 0),
        lul=(-4, 0, -2), lll=(-96, 0, 0), lf=(-22, 0, 0),
    )
    end = sprint_pose_at(0.0)
    keys = [
        K(0.00, start, EASE_SMOOTH),
        K(0.08, sink, EASE_SETTLE, markers=["FootL"]),
        K(0.20, drive, EASE_SMOOTH),
        K(0.31, push, EASE_SMOOTH),
        K(0.43, flight, EASE_SMOOTH),
        K(0.55, end, EASE_LINEAR, markers=["FootR"]),
    ]
    return Clip("Chase_Launch", keys, priority="Action",
                note="Explosive start from the Notice crouch. Ends on Chase_Sprint's first key "
                     "(right foot contact at time 0), so start Sprint at TimePosition 0.")


def clip_boost():
    base = P(ut=(-8, 0, 0), hd=(14, 0, 0), lua=(0, 0, -4), lla=(72, 0, 0), rua=(0, 0, 4), rla=(72, 0, 0))
    gather = P(ut=(-4, 6, 0), hd=(10, -4, 0),
               lua=(-40, 0, -8), lla=(70, 0, 0), rua=(30, 0, 6), rla=(90, 0, 0))
    surge1 = P(ut=(-24, -14, 0), hd=(30, 10, 0),
               lua=(88, 0, 6), lla=(96, 0, 0), lh=(-12, 0, 0),
               rua=(-74, 0, 12), rla=(46, 0, 0), rh=(-12, 0, 0))
    surge2 = P(ut=(-26, 14, 0), hd=(32, -10, 0),
               lua=(-72, 0, -12), lla=(48, 0, 0), lh=(-12, 0, 0),
               rua=(90, 0, -6), rla=(96, 0, 0), rh=(-12, 0, 0))
    follow = P(ut=(-16, -6, 0), hd=(22, 4, 0),
               lua=(46, 0, 4), lla=(86, 0, 0), rua=(-40, 0, 6), rla=(64, 0, 0))
    keys = [
        K(0.00, base, EASE_ACCEL),
        K(0.05, gather, EASE_SETTLE),
        K(0.13, surge1, EASE_SMOOTH),
        K(0.23, surge2, EASE_SMOOTH),
        K(0.33, follow, EASE_SMOOTH),
        K(0.45, base, EASE_SMOOTH),
    ]
    return Clip("Chase_Boost", keys, priority="Action2", joints=UPPER,
                note="Upper-body burst layered over the sprint. Starts/ends on the sprint's "
                     "average upper-body pose (not identity: a higher-priority track replaces, "
                     "not adds to, lower ones).")


def clip_stumble():
    start = sprint_pose_at(0.0)
    # Left toe catches the ground behind.
    snag = P(
        lt=(-24, 5, 4, 0, -0.38, 0),
        ut=(-14, -8, -2),
        hd=(30, 4, 0),
        lua=(40, 0, -30), lla=(50, 0, 0),
        rua=(-10, 0, 40), rla=(40, 0, 0),
        lul=(-12, 0, -2), lll=(-58, 0, 0), lf=(-48, 0, 0),
    )
    snag["RightUpperLeg"] = full((10, 0, 4))
    snag = ik_leg(snag, "R", -0.15, ANKLE_H, 0)
    # Lurch: body pitches over, right foot slaps down far forward, arms fly out.
    lurch = P(
        lt=(-36, -4, 6, 0, -0.62, -0.1),
        ut=(-14, 6, -4),
        hd=(50, -2, 6),
        lua=(70, -20, -70), lla=(30, 0, 0), lh=(10, 0, 0),
        rua=(-40, 10, 66), rla=(26, 0, 0), rh=(10, 0, 0),
        lul=(-28, 0, -4), lll=(-40, 0, 0), lf=(-40, 0, 0),
    )
    lurch["RightUpperLeg"] = full((40, 0, 6))
    lurch = ik_leg(lurch, "R", -0.9, ANKLE_H, 6)
    # Left foot swings through and catches: big step, arms windmill.
    catch = P(
        lt=(-30, 6, -4, 0, -0.66, 0),
        ut=(-10, -8, 4),
        hd=(42, 6, -4),
        lua=(120, 0, -50), lla=(40, 0, 0), lh=(10, 0, 0),
        rua=(30, 0, 84), rla=(30, 0, 0), rh=(10, 0, 0),
        rul=(-30, 0, 4), rll=(-30, 0, 0), rf=(-30, 0, 0),
    )
    catch["LeftUpperLeg"] = full((44, 0, -6))
    catch = ik_leg(catch, "L", -1.1, ANKLE_H, 8)
    # Quick recovery step with the right; arms coming back in.
    recover = P(
        lt=(-20, 6, 2, 0, -0.42, 0),
        ut=(-8, -10, 0),
        hd=(26, 4, 0),
        lua=(30, 0, -30), lla=(70, 0, 0),
        rua=(10, 0, 40), rla=(60, 0, 0),
        lul=(-20, 0, -2), lll=(-60, 0, 0), lf=(-26, 0, 0),
    )
    recover["RightUpperLeg"] = full((30, 0, 4))
    recover = ik_leg(recover, "R", -0.7, ANKLE_H, 4)
    # swing keys: the stepping foot lifts clear while it travels forward
    swing_r = merge(lerp_pose(snag, lurch, 0.5), P(rul=(70, 0, 6), rll=(-96, 0, 0), rf=(0, 0, 0)))
    swing_l = merge(lerp_pose(lurch, catch, 0.5), P(lul=(56, 0, -6), lll=(-118, 0, 0), lf=(0, 0, 0)))
    swing_r2 = merge(lerp_pose(catch, recover, 0.5), P(rul=(54, 0, 6), rll=(-108, 0, 0), rf=(0, 0, 0)))
    flight = lerp_pose(recover, sprint_pose_at(0.26), 0.6)
    flight = merge(flight, P(lt=(-14, -6, -1, 0, -0.1, 0)))
    end = sprint_pose_at(0.3)
    keys = [
        K(0.00, start, EASE_LINEAR, markers=["FootR"]),
        K(0.10, snag, EASE_SMOOTH),
        K(0.16, swing_r, EASE_SMOOTH),
        K(0.22, lurch, EASE_SMOOTH, markers=["FootR"]),
        K(0.30, swing_l, EASE_SMOOTH),
        K(0.38, catch, EASE_SMOOTH, markers=["FootL"]),
        K(0.455, swing_r2, EASE_SMOOTH),
        K(0.53, recover, EASE_SMOOTH, markers=["FootR"]),
        K(0.65, flight, EASE_SMOOTH),
        K(0.75, end, EASE_LINEAR, markers=["FootL"]),
    ]
    return Clip("Chase_Stumble", keys, priority="Action2",
                note="Trips on the left toe, lurches, flails, recovers. Starts on Sprint at "
                     "time 0 and ends on Sprint at time 0.3 (left contact): resume Sprint at "
                     "TimePosition 0.3.")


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
    p = merge(upper or HOLD_UPPER, P(lt=(lean, 0, 0, 0, ty, 0)))
    return hold_legs(p, 0)


def clip_hold():
    def lower(ty, lean, phase, twist=0.0, roll=0.0):
        return hold_legs(P(lt=(lean, twist, roll, 0, ty, 0)), phase)

    up_base = HOLD_UPPER
    up_pull = add(HOLD_UPPER, ut=(-6, 4, 0), hd=(-6, 0, 0), lua=(6, 0, 0), rua=(6, 0, 0),
                  lla=(-10, 0, 0), rla=(-10, 0, 0))
    up_yank = add(HOLD_UPPER, ut=(-14, -6, 2), hd=(12, 4, 0), lua=(12, 0, 0), rua=(12, 0, 0),
                  lla=(-24, 0, 0), rla=(-24, 0, 0))
    up_brace = add(HOLD_UPPER, ut=(2, 2, -1), hd=(-10, 0, 0), lua=(-4, 0, 0), rua=(-4, 0, 0),
                   lla=(12, 0, 0), rla=(12, 0, 0))
    # legs: right plant (0), left plant (0.2) ... each step mirrored
    l0 = lower(-0.55, 20, 0, 4, 1)
    l1 = lower(-0.48, 19, 1, 2, 0)
    seq = [
        (0.00, merge(l0, up_base)),
        (0.10, merge(l1, up_pull)),
        (0.20, merge(mirror(l0), mirror(up_base))),
        (0.30, merge(mirror(l1), mirror(up_pull))),
        (0.40, merge(lower(-0.6, 12, 0, 6, 2), up_yank)),           # the animal yanks
        (0.50, merge(lower(-0.46, 25, 1, 2, 0), up_brace)),         # lean back hard
        (0.60, merge(mirror(lower(-0.56, 22, 0, 4, 1)), mirror(up_brace))),
        (0.70, merge(mirror(l1), mirror(up_pull))),
        (0.80, merge(l0, up_base)),
    ]
    steps = {0.0: "FootR", 0.2: "FootL", 0.4: "FootR", 0.6: "FootL"}
    keys = [K(t, p, EASE_SMOOTH, [steps[t]] if t in steps else []) for t, p in seq]
    keys[4].ease = EASE_SETTLE
    return Clip("Chase_Hold", keys, loop=True, priority="Action3",
                note="Hanging on: arms clamped forward, leaning back, feet skidding in quick steps.")


def clip_tug():
    base = {j: v for j, v in HOLD_UPPER.items()}
    yank = add(base, ut=(20, 0, 0), hd=(-22, 0, 0), lua=(-22, 0, 0), rua=(-22, 0, 0),
               lla=(34, 0, 0), rla=(34, 0, 0))
    whip = add(base, ut=(16, 0, 0), hd=(6, 0, 0), lua=(-18, 0, 0), rua=(-18, 0, 0),
               lla=(28, 0, 0), rla=(28, 0, 0))
    keys = [
        K(0.00, base, EASE_SETTLE),
        K(0.05, yank, EASE_SMOOTH),
        K(0.10, whip, EASE_SMOOTH),
        K(0.22, base, EASE_SMOOTH),
    ]
    return Clip("Chase_Tug", keys, priority="Action4", joints=UPPER,
                note="One sharp yank per Space press, layered over Hold. Starts/ends on Hold's "
                     "upper-body pose.")


def stand(**kw):
    p = P(**kw)
    p.setdefault("LeftUpperLeg", full((0, 0, -4)))
    p.setdefault("RightUpperLeg", full((0, 0, 4)))
    p.setdefault("LeftFoot", full((0, 0, 4)))
    p.setdefault("RightFoot", full((0, 0, -4)))
    return ground(p, "LR")


def clip_victory():
    hold = hold_pose()
    release = P(
        lt=(4, 0, 0, 0, -0.45, 0), ut=(2, 0, 0), hd=(6, 0, 0),
        lua=(40, 0, -30), lla=(30, 0, 0), rua=(40, 0, 30), rla=(30, 0, 0),
    )
    release["LeftUpperLeg"] = full((30, 0, -6))
    release["RightUpperLeg"] = full((22, 0, 6))
    release = ik_leg(ik_leg(release, "L", -0.3, ANKLE_H, 0), "R", -0.1, ANKLE_H, 0)
    # Anticipation: crouch, fists pulled in to the chest.
    cock = P(
        lt=(-10, 0, 0, 0, -0.6, 0), ut=(-8, 0, 0), hd=(-10, 0, 0),
        lua=(18, 0, -16), lla=(128, 0, 0), lh=(0, 0, 0),
        rua=(18, 0, 16), rla=(128, 0, 0),
    )
    cock["LeftUpperLeg"] = full((40, 0, -6))
    cock["RightUpperLeg"] = full((40, 0, 6))
    cock = ik_leg(ik_leg(cock, "L", -0.1, ANKLE_H, 0), "R", -0.1, ANKLE_H, 0)
    # Cheer: both fists punch the sky, little hop.
    pump = P(
        lt=(4, 0, 0, 0, 0.35, 0), ut=(8, 0, 0), hd=(26, 0, 0),
        lua=(168, 0, -14), lla=(12, 0, 0), lh=(0, 0, 0),
        rua=(168, 0, 14), rla=(12, 0, 0),
        lul=(8, 0, -4), lll=(-14, 0, 0), lf=(-30, 0, 0),
        rul=(4, 0, 4), rll=(-10, 0, 0), rf=(-30, 0, 0),
    )
    apex = P(
        lt=(2, 0, 0, 0, 0.55, 0), ut=(6, 0, 0), hd=(22, 0, 0),
        lua=(176, 0, -20), lla=(18, 0, 0),
        rua=(176, 0, 20), rla=(18, 0, 0),
        lul=(30, 0, -4), lll=(-60, 0, 0), lf=(-20, 0, 0),
        rul=(20, 0, 4), rll=(-46, 0, 0), rf=(-20, 0, 0),
    )
    land = P(
        lt=(-8, 0, 0, 0, -0.5, 0), ut=(-4, 0, 0), hd=(4, 0, 0),
        lua=(20, 0, -78), lla=(118, 0, 0), rua=(20, 0, 78), rla=(118, 0, 0),
    )
    land["LeftUpperLeg"] = full((34, 0, -8))
    land["RightUpperLeg"] = full((34, 0, 8))
    land = ik_leg(ik_leg(land, "L", -0.25, ANKLE_H, 0), "R", 0.0, ANKLE_H, 0)
    pump2 = stand(lt=(2, 0, 0), ut=(6, 6, 0), hd=(20, -4, 0),
                  lua=(30, 0, -40), lla=(110, 0, 0),
                  rua=(165, 0, 10), rla=(20, 0, 0))
    proud = stand(lt=(0, -8, 0), ut=(5, 10, 0), hd=(10, -6, 0),
                  lua=(-6, 0, -10), lla=(18, 0, 0),
                  rua=(46, -30, 26), rla=(118, 0, 0),
                  lul=(0, 0, -7), rul=(0, 0, 7), lf=(0, 0, 7), rf=(0, 0, -7))
    breathe = add(proud, ut=(2, 0, 0), hd=(1, 0, 0), lt=(0, 0, 0, 0, 0.02, 0))
    keys = [
        K(0.00, hold, EASE_SMOOTH),
        K(0.22, release, EASE_SMOOTH),
        K(0.48, cock, EASE_ACCEL),
        K(0.66, pump, EASE_SMOOTH, markers=["Cheer"]),
        K(0.80, apex, EASE_ACCEL),
        K(0.98, land, EASE_SMOOTH),
        K(1.28, pump2, EASE_SMOOTH),
        K(1.62, proud, EASE_SMOOTH),
        K(1.95, breathe, EASE_SMOOTH),
        K(2.20, proud, EASE_SMOOTH),
    ]
    return Clip("Chase_Victory", keys, priority="Action3",
                note="Lets go, double fist pump to the sky with a hop, settles proud.")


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


def clip_victory_b():
    hold = hold_pose()
    release = stand(lt=(2, 0, 0), ut=(0, 0, 0), hd=(4, 0, 0),
                    lua=(30, 0, -20), lla=(40, 0, 0), rua=(30, 0, 20), rla=(40, 0, 0))
    wind = P(lt=(-6, -28, 0, 0, -0.35, 0), ut=(-4, -12, 0), hd=(0, 16, 0),
             lua=(20, 0, -10), lla=(90, 0, 0), rua=(40, 0, 10), rla=(100, 0, 0))
    wind["LeftUpperLeg"] = full((24, -20, -6))
    wind["RightUpperLeg"] = full((24, -20, 6))
    wind = ik_leg(ik_leg(wind, "L", -0.2, ANKLE_H, 0), "R", 0.1, ANKLE_H, 0)
    spin = P(lt=(0, 40, 0, 0, 0.0, 0), ut=(6, 18, 0), hd=(24, -10, 0),
             lua=(10, 0, -96), lla=(10, 0, 0), lh=(0, 0, -10),
             rua=(10, 0, 96), rla=(10, 0, 0), rh=(0, 0, 10),
             rul=(36, 0, 14), rll=(-62, 0, 0), rf=(-20, 0, 0))
    spin["LeftUpperLeg"] = full((0, -40, -4))
    spin = ground(spin, "L")
    spread = P(lt=(2, 52, 0, 0, 0, 0), ut=(8, 8, 0), hd=(26, -4, 0),
               lua=(20, 0, -110), lla=(6, 0, 0), lh=(0, 0, -14),
               rua=(20, 0, 110), rla=(6, 0, 0), rh=(0, 0, 14),
               rul=(12, -20, 8), rll=(-16, 0, 0), rf=(-8, 0, 0),
               lul=(0, -52, -6))
    spread = ground(spread, "LR")
    back = stand(lt=(0, 14, 0), ut=(4, 4, 0), hd=(12, -4, 0),
                 lua=(0, 0, -50), lla=(40, 0, 0), rua=(0, 0, 50), rla=(40, 0, 0),
                 lul=(0, -14, -6), rul=(0, -14, 6))
    hips = hands_on_hips(stand(lt=(0, 0, 0), ut=(6, 0, 0), hd=(12, 0, 0),
                               lul=(0, 0, -8), rul=(0, 0, 8), lf=(0, 0, 8), rf=(0, 0, -8)))
    nod = add(hips, hd=(-12, 0, 0), ut=(2, 0, 0))
    keys = [
        K(0.00, hold, EASE_SMOOTH),
        K(0.25, release, EASE_SMOOTH),
        K(0.50, wind, EASE_ACCEL),
        K(0.80, spin, EASE_SMOOTH, markers=["Cheer"]),
        K(1.05, spread, EASE_SMOOTH),
        K(1.40, back, EASE_SMOOTH),
        K(1.70, hips, EASE_SMOOTH),
        K(1.90, nod, EASE_SMOOTH),
        K(2.20, hips, EASE_SMOOTH),
    ]
    return Clip("Chase_Victory_B", keys, priority="Action3",
                note="Lets go, arms flung wide with a ~50 degree turn, then hands on hips.")


def clip_fail():
    hold = hold_pose()
    slip = P(lt=(-24, 4, 0, 0, -0.42, 0), ut=(-10, 0, 0), hd=(30, 0, 0),
             lua=(150, 0, -30), lla=(20, 0, 0), rua=(150, 0, 30), rla=(20, 0, 0),
             lul=(-20, 0, -4), lll=(-40, 0, 0), lf=(-30, 0, 0))
    slip["RightUpperLeg"] = full((40, 0, 4))
    slip = ik_leg(slip, "R", -0.8, ANKLE_H, 4)
    flung = P(lt=(-62, 6, 4, 0, -0.5, -0.6), ut=(-8, 0, 0), hd=(50, 0, 0),
              lua=(120, 0, -40), lla=(30, 0, 0), rua=(110, 0, 36), rla=(36, 0, 0),
              lul=(-20, 0, -6), lll=(-50, 0, 0), lf=(-40, 0, 0),
              rul=(10, 0, 6), rll=(-20, 0, 0), rf=(-30, 0, 0))
    impact = P(lt=(-84, 4, 6, 0, -1.48, -1.0), ut=(-4, 0, 0), hd=(56, 10, 0),
               lua=(150, 0, -40), lla=(40, 0, 0), rua=(140, 0, 46), rla=(50, 0, 0),
               lul=(-6, 0, -8), lll=(-30, 0, 0), lf=(-50, 0, 0),
               rul=(2, 0, 8), rll=(-40, 0, 0), rf=(-50, 0, 0))
    bounce = add(impact, lt=(4, 0, 0, 0, 0.14, 0), hd=(-8, 0, 0), lll=(-14, 0, 0), rll=(-20, 0, 0))
    lie = add(impact, lt=(-2, 0, -2, 0, -0.02, 0), hd=(-14, 0, 0), lua=(-10, 0, 0), rua=(-6, 0, 0))
    lie_b = add(lie, hd=(4, 14, 0))
    # Push up: hands under the shoulders, chest up, knees drawn in.
    push = P(lt=(-62, 0, 0, 0, -1.2, -0.9), ut=(-6, 0, 0), hd=(40, 0, 0),
             lua=(70, 0, -10), lla=(10, 0, 0), lh=(30, 0, 0),
             rua=(70, 0, 10), rla=(10, 0, 0), rh=(30, 0, 0),
             lul=(40, 0, -6), lll=(-110, 0, 0), lf=(-40, 0, 0),
             rul=(30, 0, 6), rll=(-100, 0, 0), rf=(-40, 0, 0))
    kneel = P(lt=(-24, 0, 0, 0, -1.1, -0.5), ut=(-16, 0, 0), hd=(26, 0, 0),
              lua=(36, 0, -8), lla=(20, 0, 0),
              rua=(36, 0, 8), rla=(20, 0, 0),
              lul=(70, 0, -6), lll=(-120, 0, 0), lf=(-40, 0, 0),
              rul=(20, 0, 6), rll=(-110, 0, 0), rf=(-50, 0, 0))
    # Hands on knees, panting.
    pant = P(lt=(-40, 0, 0, 0, -0.62, 0), ut=(-22, 0, 0), hd=(42, 0, 0),
             lua=(36, 0, -4), lla=(12, 0, 0), lh=(-10, 0, 0),
             rua=(36, 0, 4), rla=(12, 0, 0), rh=(-10, 0, 0))
    pant["LeftUpperLeg"] = full((60, 0, -6))
    pant["RightUpperLeg"] = full((60, 0, 6))
    pant = ik_leg(ik_leg(pant, "L", -0.2, ANKLE_H, 0), "R", 0.15, ANKLE_H, 0)
    inhale = add(pant, ut=(6, 0, 0), hd=(-4, 0, 0), lua=(-4, 0, 0), rua=(-4, 0, 0))
    exhale = add(pant, ut=(-4, 0, 0), hd=(2, 0, 0), lt=(0, 0, 0, 0, -0.04, 0))
    keys = [
        K(0.00, hold, EASE_SMOOTH),
        K(0.16, slip, EASE_SMOOTH),
        K(0.36, flung, EASE_ACCEL),
        K(0.55, impact, EASE_SETTLE, markers=["Impact"]),
        K(0.65, bounce, EASE_SMOOTH),
        K(0.78, lie, EASE_SMOOTH),
        K(1.15, lie_b, EASE_SMOOTH),
        K(1.45, push, EASE_SMOOTH),
        K(1.72, kneel, EASE_SMOOTH),
        K(1.98, pant, EASE_SMOOTH),
        K(2.10, inhale, EASE_SMOOTH),
        K(2.20, exhale, EASE_SMOOTH),
        K(2.30, inhale, EASE_SMOOTH),
        K(2.40, pant, EASE_SMOOTH),
    ]
    return Clip("Chase_Fail", keys, priority="Action3",
                note="Loses grip, flung forward onto the ground, pushes up to hands-on-knees panting.")


def clip_dive():
    start = sprint_pose_at(0.0)
    # Two quick gather steps: left, then a deep right plant.
    step_l = mirror(sprint_pose_at(0.065))
    step_l = merge(step_l, P(lt=(-18, -4, -2, 0, -0.52, 0)))
    step_l = ik_leg(step_l, "L", -0.2, ANKLE_H, 0)
    plant = P(
        lt=(-22, 6, 0, 0, -0.82, 0),
        ut=(-6, -4, 0),
        hd=(28, 0, 0),
        lua=(-70, 0, -16), lla=(40, 0, 0), lh=(-10, 0, 0),     # arms swung back
        rua=(-64, 0, 16), rla=(44, 0, 0), rh=(-10, 0, 0),
        lul=(-14, 0, -4), lll=(-96, 0, 0), lf=(-30, 0, 0),
    )
    plant["RightUpperLeg"] = full((50, 0, 4))
    plant = ik_leg(plant, "R", -0.55, ANKLE_H, 2)
    # Takeoff: right leg drives through, body tips toward horizontal,
    # arms whip forward.
    takeoff = P(
        lt=(-52, 4, 0, 0, -0.28, -0.4),
        ut=(-8, -4, 0),
        hd=(52, 0, 0),
        lua=(150, 0, -12), lla=(20, 0, 0), lh=(0, 0, 0),
        rua=(146, 0, 12), rla=(22, 0, 0), rh=(0, 0, 0),
        lul=(76, 0, -4), lll=(-90, 0, 0), lf=(-10, 0, 0),
    )
    takeoff["RightUpperLeg"] = full((0, 0, 4))
    takeoff = ik_leg(takeoff, "R", 0.95, 0.5, -50)
    # mid-push: the planted right foot rolls back under the hips
    drive = lerp_pose(plant, takeoff, 0.5)
    drive = ik_leg(drive, "R", 0.25, sole(-14), -14)
    # Superman: horizontal, fully stretched, reaching for the animal.
    fly = P(
        lt=(-80, 2, 0, 0, 0.02, -1.1),
        ut=(-4, 0, 0),
        hd=(66, 0, 0),
        lua=(176, 0, -12), lla=(6, 0, 0), lh=(0, 0, -6),
        rua=(176, 0, 12), rla=(6, 0, 0), rh=(0, 0, 6),
        lul=(8, 0, -6), lll=(-56, 0, 0), lf=(-40, 0, 0),
        rul=(-4, 0, 6), rll=(-12, 0, 0), rf=(-50, 0, 0),
    )
    # Grab: arms close around the animal.
    grab = P(
        lt=(-70, 2, 0, 0, -0.1, -1.0),
        ut=(-10, 0, 0),
        hd=(40, 0, 0),
        lua=(142, -40, 20), lla=(72, 0, 0), lh=(0, 0, 20),
        rua=(142, 40, -20), rla=(72, 0, 0), rh=(0, 0, -20),
        lul=(20, 0, -6), lll=(-80, 0, 0), lf=(-30, 0, 0),
        rul=(10, 0, 6), rll=(-40, 0, 0), rf=(-40, 0, 0),
    )
    # Swinging down: clinging on, legs coming under.
    swing = P(
        lt=(-34, 0, 0, 0, -0.42, -0.5),
        ut=(-12, 0, 0),
        hd=(4, 0, 0),
        lua=(112, -40, 14), lla=(70, 0, 0), lh=(0, 0, 20),
        rua=(112, 40, -14), rla=(70, 0, 0), rh=(0, 0, -20),
        lul=(60, 0, -6), lll=(-90, 0, 0), lf=(-10, 0, 0),
        rul=(40, 0, 6), rll=(-70, 0, 0), rf=(-10, 0, 0),
    )
    swing = ground(swing, "LR", 0.18)
    land = hold_pose(ty=-0.72, lean=8, upper=add(HOLD_UPPER, ut=(-6, 0, 0), hd=(-6, 0, 0)))
    end = hold_pose()
    keys = [
        *sprint_lead_in(),
        K(0.20, step_l, EASE_SMOOTH, markers=["FootL"]),
        K(0.29, plant, EASE_ACCEL, markers=["FootR"]),
        K(0.34, drive, EASE_SMOOTH),
        K(0.39, takeoff, EASE_SMOOTH),
        K(0.48, fly, EASE_SMOOTH),
        K(0.56, grab, EASE_SETTLE, markers=["Grab"]),
        K(0.68, swing, EASE_ACCEL),
        K(0.78, land, EASE_SETTLE, markers=["Land"]),
        K(0.90, end, EASE_SMOOTH),
    ]
    return Clip("Chase_Dive", keys, priority="Action3",
                note="Two gather steps, superman dive, wraps the arms on contact, swings into "
                     "the Hold pose (the last key equals Chase_Hold's first key).")


def clip_leap():
    start = sprint_pose_at(0.0)
    load = P(
        lt=(-18, -4, 0, 0, -0.9, 0),
        ut=(-14, 4, 0),
        hd=(26, 0, 0),
        lua=(-64, 0, -14), lla=(40, 0, 0), rua=(-60, 0, 14), rla=(40, 0, 0),
        rul=(-18, 0, 4), rll=(-92, 0, 0), rf=(-30, 0, 0),
    )
    load["LeftUpperLeg"] = full((60, 0, -4))
    load = ik_leg(load, "L", -0.5, ANKLE_H, 4)
    takeoff = P(
        lt=(-14, 4, 0, 0, 0.0, -0.3),
        ut=(4, -4, 0),
        hd=(30, 0, 0),
        lua=(150, 0, -16), lla=(30, 0, 0), rua=(160, 0, 16), rla=(20, 0, 0),
        rul=(90, 0, 4), rll=(-100, 0, 0), rf=(0, 0, 0),
    )
    takeoff["LeftUpperLeg"] = full((0, 0, -4))
    takeoff = ik_leg(takeoff, "L", 0.6, 0.55, -50)
    apex = P(
        lt=(-6, 2, 0, 0, 1.35, -0.8),
        ut=(2, 0, 0),
        hd=(24, 0, 0),
        lua=(170, 0, -18), lla=(18, 0, 0), lh=(0, 0, -6),
        rua=(174, 0, 18), rla=(14, 0, 0), rh=(0, 0, 6),
        lul=(96, 0, -6), lll=(-126, 0, 0), lf=(-10, 0, 0),
        rul=(80, 0, 6), rll=(-118, 0, 0), rf=(-14, 0, 0),
    )
    clamp = P(
        lt=(-16, 0, 0, 0, 1.15, -0.9),
        ut=(-18, 0, 0),
        hd=(-6, 0, 0),
        lua=(108, -40, 20), lla=(80, 0, 0), lh=(0, 0, 20),
        rua=(108, 40, -20), rla=(80, 0, 0), rh=(0, 0, -20),
        lul=(80, 0, -6), lll=(-110, 0, 0), lf=(-10, 0, 0),
        rul=(70, 0, 6), rll=(-100, 0, 0), rf=(-10, 0, 0),
    )
    drop = merge(clamp, P(lt=(-6, 0, 0, 0, 0.45, -0.6),
                         lul=(40, 0, -6), lll=(-60, 0, 0), lf=(-20, 0, 0),
                         rul=(30, 0, 6), rll=(-50, 0, 0), rf=(-20, 0, 0)))
    land = hold_pose(ty=-0.8, lean=4, upper=add(HOLD_UPPER, ut=(-10, 0, 0), hd=(-8, 0, 0)))
    end = hold_pose()
    keys = [
        *sprint_lead_in(),
        K(0.21, load, EASE_ACCEL, markers=["FootL"]),
        K(0.33, takeoff, EASE_SMOOTH),
        K(0.46, apex, EASE_SMOOTH),
        K(0.55, clamp, EASE_SMOOTH, markers=["Grab"]),
        K(0.68, drop, EASE_ACCEL),
        K(0.78, land, EASE_SETTLE, markers=["Land"]),
        K(0.90, end, EASE_SMOOTH),
    ]
    return Clip("Chase_Leap", keys, priority="Action3",
                note="Plant, big leap up and forward with knees tucked, clamps on, drops into Hold.")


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


SPLIT = {"InOut": (("CubicV2", "Out"), ("CubicV2", "In")),
         "Out": (("CubicV2", "Out"), EASE_LINEAR),
         "In": (EASE_LINEAR, ("CubicV2", "In"))}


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
        pose = lift(sampled_to_pose(clip.sample(t)))
        def split(e):
            if e[0] in ("CubicV2", "Cubic"):
                return SPLIT.get(e[1], (e, e))
            return (e, e)
        first, second = split(a.ease)
        jf = {j: split(e)[0] for j, e in a.joint_ease.items()}
        js = {j: split(e)[1] for j, e in a.joint_ease.items()}
        a.ease, a.joint_ease = first, jf
        new = K(t, pose, second, joint_ease=js)
        clip.keys.insert(i + 1, new)
        inserted += 1
    clip.inserted = inserted
    return clip


def build_clips():
    CLIPS_CACHE.clear()
    CLIPS_CACHE["Chase_Sprint"] = floor_fix(clip_sprint())
    order = [clip_notice, clip_launch, None, clip_sprint_b, clip_boost, clip_stumble,
             clip_dive, clip_leap, clip_hold, clip_tug, clip_victory, clip_victory_b, clip_fail]
    clips = []
    for fn in order:
        c = CLIPS_CACHE["Chase_Sprint"] if fn is None else floor_fix(fn())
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


def render_sheet(clip, path, frames=8, font=None):
    from PIL import Image, ImageDraw
    cw, ch, scale = 210, 250, 30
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
    os.makedirs(OUT_DIR, exist_ok=True)
    for c in clips:
        with open(os.path.join(OUT_DIR, c.name + ".rbxmx"), "w", encoding="utf-8") as fh:
            fh.write(clip_xml(c))
    with open(INFO_PATH, "w", encoding="utf-8") as fh:
        fh.write(info_luau(clips))
    print(f"wrote {len(clips)} clips to {os.path.relpath(OUT_DIR, ROOT)} and {os.path.relpath(INFO_PATH, ROOT)}")
    if "--report" in argv:
        report(clips)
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
