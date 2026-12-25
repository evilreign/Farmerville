"""Joints and clips of the ponds: rainbow koi, koi pond, frog pond and small pond. Run decor_rig.py, not this file.
The models are in assets/blender/water_ponds.py, which takes where everything stands from here. All places are in Blender's axes (front -y, up z),
from the middle of the item on the ground; pose() turns them into the game's."""
import math

from decor_rig import LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, beats, clip, sway
from decor_water_small import flip, mul, pose, rot

TAU = math.tau

# ---------------------------------------------------------------------------
# Fish. Each rests at its place in the model looking to +x; its keys are where it swims.
# ---------------------------------------------------------------------------


def unit(v):
    n = math.sqrt(sum(a * a for a in v)) or 1.0
    return [a / n for a in v]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def facing(ahead, up=(0, 0, 1), roll=0.0):
    """The turn from looking to +x, back up, to looking `ahead`."""
    x = unit(ahead)
    y = unit(cross(up, x))
    z = cross(x, y)
    m = [[x[i], y[i], z[i]] for i in range(3)]
    return mul(m, rot(0, roll)) if roll else m


def swim(name, rest, where, times, tail=22, beat=0.55):
    """Keys for the joint and its tail. where(t) = (place, turn)."""
    body = []
    for t in times:
        at, turn = where(t)
        body.append((round(t, 3), pose(turn, [a - b for a, b in zip(at, rest)]), LINEAR))
    end = times[-1]
    n = round(end / beat / 2) * 2
    wag = [(round(end * i / n, 3), (0, tail * (1 if i % 2 else -1), 0), SMOOTH) for i in range(n + 1)]
    return {name: body, name + "Tail": wag}


def grid(end, step, *fine):
    """Times from 0 to end, every `step`, and every s between a and b for (a, b, s) in fine."""
    ts = {round(end * i / round(end / step), 3) for i in range(round(end / step) + 1)}
    for a, b, s in fine:
        ts = {t for t in ts if t < a - 0.02 or t > b + 0.02}
        n = round((b - a) / s)
        ts |= {round(a + (b - a) * i / n, 3) for i in range(n + 1)}
    return sorted(ts)


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


# ---------------------------------------------------------------------------
# The rainbow koi. Seven lanes round the pond, violet inside and red outside. Each koi leaps by itself once; then all seven come to the left at
# the same moment and leap over the pond together, every one along its own band of the rainbow.
# ---------------------------------------------------------------------------
RAIN = "ABCDEFG"                                                   # red, orange, yellow, green, blue, indigo, violet
LANE = {q: 4.68 - 0.47 * i for i, q in enumerate(RAIN)}
RAIN_WATER, RAIN_DEEP = 0.98, 0.84                                 # the surface, and where they swim
ROUNDS = dict(A=3, B=3, C=3, D=5, E=5, F=7, G=9)                   # half rounds between two leaps together
RAIN_REST = {q: (LANE[q] * math.cos(a), LANE[q] * math.sin(a), RAIN_DEEP) for q, a in zip(RAIN, (0.4, 1.5, 2.7, 3.9, 5.0, 0.9, 3.3))}
RAIN_END, TOGETHER, OVER = 30.0, 24.2, 1.9
SOLO = dict(D=2.4, A=5.2, F=8.0, C=10.8, G=13.4, B=16.0, E=18.8)   # when each one jumps by itself
HOP, HIGH, FAR = 1.25, 2.5, 3.0                                    # seconds, studs up, studs further than swimming


def rain_where(q):
    r, k = LANE[q], ROUNDS[q]
    land = TOGETHER + OVER
    span = RAIN_END - OVER
    solo = (SOLO[q] - land) % RAIN_END
    boost = FAR / r
    speed = (k * math.pi - boost) / span

    def angle(s):                                                  # s = seconds since landing
        return speed * s + boost * smooth((s - solo) / HOP)

    def circle(s):
        a = angle(s)
        u = (s - solo) / HOP
        z = RAIN_DEEP + 0.05 * math.sin(1.3 * s + r * 5) + (HIGH * 4 * u * (1 - u) if 0 < u < 1 else 0)
        return [r * math.cos(a), r * math.sin(a), z]

    def where(t):
        s = (t - land) % RAIN_END
        if s > span:                                               # over the rainbow
            f = math.pi * (1 - (s - span) / OVER)
            at = [r * math.cos(f), 0.0, RAIN_DEEP + r * math.sin(f)]
            return at, facing([math.sin(f), 0, -math.cos(f)], [math.cos(f), 0, math.sin(f)])
        at = circle(s)
        ahead = [b - a for a, b in zip(circle(s - 0.04), circle(s + 0.04))]
        u = (s - solo) / HOP
        roll = 360 * smooth((u - 0.12) / 0.76) if q in "BDF" and 0 < u < 1 else 0
        turn = facing(ahead, [0, 0, 1], roll)
        w = max(1 - s / 0.35, 1 - (span - s) / 0.35)               # turning under water, into the leap and out of it
        if w > 0:
            f = 0.0 if s < span / 2 else math.pi
            goal = [math.sin(f), 0, -math.cos(f)]
            v = smooth(w)
            up = [math.cos(f) * v, 0, 1 - v + 0.05]
            turn = facing([a * (1 - v) + b * v + 1e-4 for a, b in zip(unit(ahead), goal)], up)
        return at, turn
    return where


def rain():
    joints, marks = {}, []
    for q in RAIN:
        s = SOLO[q]
        ts = grid(RAIN_END, 0.5, (s, s + HOP, HOP / 10), (TOGETHER - 0.36, TOGETHER, 0.12), (TOGETHER, TOGETHER + OVER, OVER / 12), (TOGETHER + OVER, TOGETHER + OVER + 0.36, 0.12))
        joints.update(swim("RainKoi" + q, RAIN_REST[q], rain_where(q), ts, 24, 0.5))
        marks += [(round(s + 0.12, 3), "Burst RainOut" + q), (round(s + HOP * 0.36, 3), "Glow RainGlow" + q), (round(s + HOP - 0.1, 3), "Burst RainIn" + q)]
        marks += [(round(TOGETHER + 0.1, 3), "Burst RainOut" + q), (round(TOGETHER + OVER - 0.08, 3), "Burst RainIn" + q)]
        marks.append((TOGETHER + 0.75, "Shine RainBow" + q))
    marks += [(TOGETHER + 0.75 + 0.25 * i, "Burst RainStars%d" % i) for i in range(4)]
    joints["RainLotusA"] = sway(RAIN_END, (0, 9, 0, 0.05, 0.02, 0.04), 5)
    joints["RainLotusB"] = sway(RAIN_END, (0, -8, 0, 0.04, 0.02, -0.05), 4)
    joints["RainLotusC"] = sway(RAIN_END, (0, 10, 0, -0.04, 0.02, 0.05), 6)
    joints["RainPearl"] = sway(RAIN_END, (0, 20, 0, 0, 0.05, 0), 5)
    clip("Water_RainbowKoi_Idle", joints, markers=sorted(marks))


# ---------------------------------------------------------------------------
# The koi pond: five koi on rounds of their own, a bamboo that fills, tips and knocks on its stone.
# ---------------------------------------------------------------------------
KOI_MID, KOI_WATER, KOI_DEEP = (1.5, 0.0), 0.72, 0.57
KOI = {"A": (3.05, 1, 0.3, 0.35), "B": (2.5, -1, 2.2, 0.3), "C": (1.8, 1, 3.6, 0.25), "D": (3.2, 1, 3.3, 0.2), "E": (1.15, -1, 5.2, 0.15)}   # distance, way round, start, how oval
KOI_END = 20.0
SPOUT = (-3.72, -1.55, 1.42)                                       # where the bamboo turns


def koi_where(q):
    r, way, a0, oval = KOI[q]
    turns = 2 if r < 2 else 1

    def place(t):
        a = a0 + way * TAU * turns * t / KOI_END
        d = r * (1 + 0.07 * math.sin(3 * a + a0))
        return [KOI_MID[0] + d * math.cos(a), KOI_MID[1] + d * (1 - oval * 0.35) * math.sin(a), KOI_DEEP + 0.03 * math.sin(2 * TAU * t / KOI_END + a0)]

    def where(t):
        return place(t), facing([b - a for a, b in zip(place(t - 0.05), place(t + 0.05))])
    return where


KOI_REST = {q: tuple(koi_where(q)(0)[0]) for q in KOI}


def koi():
    joints, marks = {}, []
    for q in KOI:
        joints.update(swim("PondKoi" + q, KOI_REST[q], koi_where(q), grid(KOI_END, 0.62), 20, 0.62))
    spout = []
    for i in range(2):                                             # it fills slowly, tips, pours and falls back with a knock
        t = 10.0 * i
        spout += [(t, (0, 0, 0), SMOOTH), (t + 5.6, (0, 0, 0), SMOOTH), (t + 6.5, (0, 0, 6), SPEED_UP), (t + 6.95, (0, 0, 38), SMOOTH), (t + 7.9, (0, 0, 38), SPEED_UP),
                  (t + 8.3, (0, 0, -1), SLOW_DOWN), (t + 8.42, (0, 0, 4), SPEED_UP), (t + 8.55, (0, 0, 0), SMOOTH)]
        marks += [(t + 6.9, "Burst KoiPour"), (t + 7.2, "Burst KoiPour"), (t + 7.5, "Burst KoiPour")]
    joints["KoiSpout"] = beats(KOI_END, *spout)
    joints["KoiPadA"] = sway(KOI_END, (0, 8, 0, 0.03, 0.01, 0.02), 3)
    joints["KoiPadB"] = sway(KOI_END, (0, -7, 0, 0.02, 0.01, -0.03), 4)
    clip("Water_KoiPond_Idle", joints, markers=marks)


# ---------------------------------------------------------------------------
# The frog pond. A: the king, who croaks on his log. B hops from pad to pad, dives and climbs out on the far side. C is small and copies B.
# Their legs: Thighs turn at the hip, Shins at the knee, Feet at the ankle, both sides together.
# ---------------------------------------------------------------------------
FROG_WATER = 0.55
FROG_PADS = {"FrogPadA": (-1.9, -1.75, 1.05), "FrogPadB": (1.15, -2.3, 0.9), "FrogPadC": (2.7, 0.35, 0.82), "FrogPadD": (-0.2, 0.75, 0.74)}
FROG_TOP = 0.61                                                    # what sits on a pad stands here
FROG_KING = (-2.75, 2.75, 1.5)
FROG_B, FROG_C = (-1.9, -1.75, FROG_TOP), (2.7, 0.35, FROG_TOP)
FROG_END = 26.0
HIP, KNEE, ANKLE = (0, 0.24, 0.24), (0, -0.14, 0.34), (0, 0.32, 0.07)   # of a frog 1 long
FROG_SIZE = dict(King=1.35, B=1.0, C=0.74)


class Frog:
    def __init__(self, name, rest, size):
        self.name, self.rest, self.size = name, rest, size
        self.keys = {name + p: [] for p in ("", "Thighs", "Shins", "Feet")}
        self.marks = []
        self.now = (list(rest), 0.0)

    def put(self, t, at, yaw, pitch=0, ease=SMOOTH):
        """pitch: nose up. yaw 0 looks to the front, 90 to +x."""
        self.keys[self.name].append((round(t, 3), pose(mul(rot(2, yaw), rot(0, -pitch)), [a - b for a, b in zip(at, self.rest)]), ease))
        self.now = (list(at), yaw)

    def legs(self, t, out, ease=SMOOTH):
        """out: 0 folded, 1 stretched back."""
        for part, most in (("Thighs", 158), ("Shins", -150), ("Feet", 150)):
            self.keys[self.name + part].append((round(t, 3), pose(rot(0, most * out)), ease))

    def turn(self, t, yaw):
        a, y = self.now
        yaw = y + (yaw - y + 180) % 360 - 180
        self.put(t, a, y)
        self.put(t + 0.12, [a[0], a[1], a[2] + 0.08 * self.size], (y + yaw) / 2, 6)
        self.put(t + 0.24, a, yaw)

    def aim(self, to):
        a, y = self.now
        yaw = math.degrees(math.atan2(to[0] - a[0], -(to[1] - a[1])))
        return y + (yaw - y + 180) % 360 - 180

    def leap(self, t, to, high=1.2, long=0.62, dive=False):
        """Turns, crouches, leaps and lands (or goes in nose first)."""
        yaw = self.aim(to)
        self.turn(t, yaw)
        a, _ = self.now
        t += 0.5
        self.put(t, a, yaw)
        self.legs(t, 0)
        self.put(t + 0.2, [a[0], a[1], a[2] - 0.04], yaw, -4, SPEED_UP)
        self.legs(t + 0.2, 0, SLOW_DOWN)
        t += 0.2
        for i in range(1, 7):
            u = i / 6
            at = [p + (q - p) * u for p, q in zip(a, to)]
            at[2] += 4 * high * u * (1 - u)
            up = math.degrees(math.atan2(to[2] - a[2] + 4 * high * (1 - 2 * u), math.dist(a[:2], to[:2])))
            self.put(t + long * u, at, yaw, (max(-62, min(up, 48)) * 0.8) if dive or i < 6 else 0, LINEAR if i < 6 else SMOOTH)
        self.legs(t + long * 0.28, 1)
        self.legs(t + long * (0.55 if not dive else 0.95), 1)
        if not dive:
            self.legs(t + long, 0)
        t += long
        if not dive:
            self.put(t + 0.12, [to[0], to[1], to[2] - 0.05], yaw, -5)
            self.put(t + 0.3, to, yaw, 0)
        return t

    def paddle(self, t, pts, step=0.75):
        """Under water, a kick for every stretch."""
        for i, p in enumerate(pts):
            yaw = self.aim(p)
            self.put(t + step, p, yaw, 0, SMOOTH)
            self.legs(t + step * 0.25, 0.2)
            self.legs(t + step * 0.6, 0.95)
            self.legs(t + step * 0.98, 0.3)
            t += step
        return t

    def done(self, end):
        self.keys[self.name] = [(0, (0, 0, 0), SMOOTH)] + [k for k in self.keys[self.name] if k[0] > 0]
        self.keys[self.name].append((end, (0, 0, 0), SMOOTH))
        for p in ("Thighs", "Shins", "Feet"):
            self.keys[self.name + p] = beats(end, *self.keys[self.name + p])
        for j, keys in self.keys.items():
            assert all(a[0] < b[0] for a, b in zip(keys, keys[1:])), (j, [k[0] for k in keys])
        return self.keys


def frogs():
    top = lambda n: [FROG_PADS[n][0], FROG_PADS[n][1], FROG_TOP]
    dip = {n: [] for n in FROG_PADS}
    marks = []

    def land(n, t):
        dip[n] += [(t - 0.02, (0, 0, 0), SLOW_DOWN), (t + 0.14, (4, 0, 3, 0, -0.07, 0), SMOOTH), (t + 0.42, (-2, 0, -2, 0, 0.02, 0), SMOOTH), (t + 0.75, (1, 0, 1, 0, -0.01, 0), SMOOTH), (t + 1.1, (0, 0, 0), SMOOTH)]
        marks.append((round(t, 3), "Burst " + n))

    b = Frog("FrogB", FROG_B, FROG_SIZE["B"])
    b.put(0, FROG_B, 0)
    land("FrogPadB", b.leap(2.2, top("FrogPadB"), 1.35))
    b.turn(4.6, 20)
    t = b.leap(9.0, [0.75, 1.9, 0.3], 1.3, 0.8, dive=True)         # right over the little pad and in
    marks.append((round(t - 0.04, 3), "Burst FrogDiveB"))
    t = b.paddle(t, [[-1.1, 2.1, 0.24], [-3.0, 1.2, 0.22], [-3.9, -0.4, 0.24]], 0.8)
    b.put(t + 0.9, [-3.75, -1.0, 0.4], b.aim([-1.9, -1.75, 0]), 12)     # looks out for a while
    t = t + 2.4
    marks.append((round(t + 0.72, 3), "Burst FrogOutB"))
    t = b.leap(t, top("FrogPadA"), 1.0, 0.55)
    land("FrogPadA", t)
    b.turn(t + 1.0, 0)

    c = Frog("FrogC", FROG_C, FROG_SIZE["C"])
    c.put(0, FROG_C, 0)
    land("FrogPadD", c.leap(6.2, top("FrogPadD"), 1.1))
    c.turn(8.2, 15)
    land("FrogPadB", c.leap(13.0, top("FrogPadB"), 1.1))
    t = c.leap(17.0, [2.9, -1.35, 0.3], 0.9, 0.6, dive=True)
    marks.append((round(t - 0.04, 3), "Burst FrogDiveC"))
    t = c.paddle(t, [[3.9, -0.6, 0.24], [3.95, 0.4, 0.26]], 0.7)
    c.put(t + 0.6, [3.85, 0.6, 0.36], c.aim([2.7, 0.35, 0]), 10)
    marks.append((round(t + 2.12, 3), "Burst FrogOutC"))
    t = c.leap(t + 1.4, top("FrogPadC"), 0.8, 0.5)
    land("FrogPadC", t)
    c.turn(t + 0.9, 0)

    king, throat = [], []
    for t in (0.6, 1.5, 4.6, 5.5, 12.0, 12.9, 13.8, 20.6, 21.5):   # croaks: the throat swells and he rises a little
        throat += [(t, (0, 0, 0), SMOOTH), (t + 0.22, (0, 0, 0, 0, -0.03, -0.27), SMOOTH), (t + 0.45, (0, 0, 0, 0, -0.03, -0.25), SMOOTH), (t + 0.7, (0, 0, 0), SMOOTH)]
        king += [(t, (0, 0, 0), SMOOTH), (t + 0.22, (3, 0, 0, 0, 0.04, 0), SMOOTH), (t + 0.7, (0, 0, 0), SMOOTH)]
        marks.append((t + 0.2, "Burst FrogCroak"))
    king += [(8.6, (0, 0, 0), SMOOTH), (8.9, (0, -28, 0), SMOOTH), (11.0, (0, -28, 0), SMOOTH), (11.3, (0, 0, 0), SMOOTH)]      # sees the big dive
    king.sort(key=lambda k: k[0])

    fly = []                                                       # the dragonfly darts and hovers
    stops = [(0, 0, 0, 0), (2.2, 0.1, 0.15, 10), (2.7, 2.0, -1.4, 80), (5.2, 2.1, -1.2, 95), (5.8, 4.3, 0.6, 150), (9.4, 4.2, 0.5, 170), (10.0, 2.4, 2.6, 235), (13.6, 2.5, 2.7, 250), (14.3, -0.8, 1.6, 300), (18.2, -0.7, 1.5, 320), (19.0, 0.2, 0.1, 360), (FROG_END, 0, 0, 360)]
    for i, (t, x, y, yaw) in enumerate(stops):
        z = 0.22 * math.sin(2.1 * i) if 0 < i < len(stops) - 1 else 0
        fly.append((t, (0, yaw, 0, -x, z, y), SMOOTH))
    joints = {**b.done(FROG_END), **c.done(FROG_END), "FrogKing": beats(FROG_END, *king), "FrogKingThroat": beats(FROG_END, *throat), "FrogFly": fly}
    joints.update({n: beats(FROG_END, *sorted(keys, key=lambda k: k[0])) for n, keys in dip.items()})
    clip("Water_FrogPond_Idle", joints, markers=sorted(marks))


# ---------------------------------------------------------------------------
# The small pond: a duck and her three ducklings, one behind the other. Now and then she dips for something to eat.
# ---------------------------------------------------------------------------
DUCK_END, DUCK_WATER = 24.0, 0.42
DUCKS = {"DuckMum": 0.0, "DuckOne": -1.75, "DuckTwo": -2.95, "DuckThree": -4.1}      # seconds behind her
DUCK_A, DUCK_B = 3.9, 2.35


def duck_place(t):
    a = 4.35 + TAU * t / DUCK_END
    return [DUCK_A * math.cos(a) * (1 + 0.06 * math.sin(3 * a)), DUCK_B * math.sin(a) * (1 + 0.08 * math.sin(2 * a)), DUCK_WATER]


DUCK_REST = {n: tuple(duck_place(d)) for n, d in DUCKS.items()}


def ducks():
    joints, marks = {}, []
    for i, (n, d) in enumerate(DUCKS.items()):
        def where(t, d=d, i=i):
            wide = 0.12 * math.sin(TAU * 3 * t / DUCK_END + i * 2.1) if i else 0
            at, ahead = duck_place(t + d), [b - a for a, b in zip(duck_place(t + d - 0.05), duck_place(t + d + 0.05))]
            side = unit([-ahead[1], ahead[0], 0])
            at = [p + q * wide for p, q in zip(at, side)]
            at[2] += 0.02 * math.sin(TAU * (8 if i else 5) * t / DUCK_END + i)
            return at, facing(ahead, (0, 0, 1), 3 * math.sin(TAU * (12 if i else 6) * t / DUCK_END + i))
        keys = []
        for t in grid(DUCK_END, 0.5):
            at, turn = where(t)
            keys.append((t, pose(turn, [a - b for a, b in zip(at, DUCK_REST[n])]), LINEAR))
        joints[n] = keys
    head = []
    for t in (3.0, 14.0):                                          # looks round at them
        head += [(t, (0, 0, 0), SMOOTH), (t + 0.35, (0, 70, 0), SMOOTH), (t + 1.5, (0, 70, 0), SMOOTH), (t + 1.85, (0, 0, 0), SMOOTH)]
    for t in (8.0, 9.4, 19.5):                                     # and dips her beak
        head += [(t, (0, 0, 0), SMOOTH), (t + 0.4, (0, 0, -78, 0, -0.1, 0), SMOOTH), (t + 0.85, (0, 0, -70, 0, -0.1, 0), SMOOTH), (t + 1.2, (0, 0, 6), SMOOTH), (t + 1.36, (0, 0, 0), SMOOTH)]
        marks.append((t + 0.36, "Burst DuckDip"))
    joints["DuckMumHead"] = beats(DUCK_END, *sorted(head, key=lambda k: k[0]))
    for i, n in enumerate(("PondPadA", "PondPadB")):
        joints[n] = sway(DUCK_END, (0, 7, 0, 0.03, 0.01, 0.03), 3 + i, 1 if i else -1)
    clip("Water_SmallPond_Idle", joints, markers=marks)


FISH = lambda name, all_: {name + q + p: (TOP if not p else name + q) for q in all_ for p in ("", "Tail")}
RIGS = {
    "deco_rainbow_koi": dict(idle="Water_RainbowKoi_Idle", joints={**FISH("RainKoi", RAIN), "RainLotusA": TOP, "RainLotusB": TOP, "RainLotusC": TOP, "RainPearl": TOP},
                             welds={"RainGlow" + q: "RainKoi" + q for q in RAIN}, hides=["RainGlow" + q for q in RAIN] + ["RainBow" + q for q in RAIN]),
    "deco_koi_pond": dict(idle="Water_KoiPond_Idle", joints={**FISH("PondKoi", KOI), "KoiSpout": TOP, "KoiPadA": TOP, "KoiPadB": TOP}),
    "deco_frog_pond": dict(idle="Water_FrogPond_Idle", joints={"FrogKing": TOP, "FrogKingThroat": "FrogKing", "FrogB": TOP, "FrogBThighs": "FrogB", "FrogBShins": "FrogBThighs", "FrogBFeet": "FrogBShins", "FrogC": TOP, "FrogCThighs": "FrogC",
                                                              "FrogCShins": "FrogCThighs", "FrogCFeet": "FrogCShins", "FrogFly": TOP, **{n: TOP for n in FROG_PADS}}, welds={"GlassFlyWings": "FrogFly"}),
    "land_pond": dict(idle="Water_SmallPond_Idle", joints={**{n: TOP for n in DUCKS}, "DuckMumHead": "DuckMum", "PondPadA": TOP, "PondPadB": TOP}),
}


def clips():
    rain()
    koi()
    frogs()
    ducks()
