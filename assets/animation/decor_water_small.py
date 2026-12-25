"""Joints and clips of the Water Crate's smaller pieces: bird bath, hand pump, wishing well, rain chain and the crate itself.
Run decor_rig.py, not this file. The models are in assets/blender/water_small.py, which takes the wings' fold from here."""
import math

from decor_rig import CRATE, LINEAR, SLOW_DOWN, SMOOTH, SPEED_UP, TOP, beats, clip

# ---------------------------------------------------------------------------
# Little matrices, in Blender's axes (front -y, up z). pose() turns them into the game's.
# ---------------------------------------------------------------------------


def mul(a, b):
    return [[sum(a[i][q] * b[q][j] for q in range(3)) for j in range(3)] for i in range(3)]


def flip(m):
    return [list(r) for r in zip(*m)]


def rot(axis, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    i, j = ((1, 2), (2, 0), (0, 1))[axis]
    m = [[float(p == q) for q in range(3)] for p in range(3)]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    return m


def pose(m, move=(0, 0, 0)):
    c = [[-1, 0, 0], [0, 0, 1], [0, 1, 0]]
    g = mul(mul(c, m), c)
    deg = lambda v: round(math.degrees(v), 2)
    return (deg(math.atan2(-g[1][2], g[2][2])), deg(math.asin(max(-1, min(1, g[0][2])))), deg(math.atan2(-g[0][1], g[0][0])),
            round(-move[0], 3), round(move[2], 3), round(move[1], 3))


# ---------------------------------------------------------------------------
# Birds. Each stands facing the front (-y) in its model, wings folded; everything else is in the clip.
# ---------------------------------------------------------------------------
BIRDS = {"A": (1.0, -0.42, 3.31), "B": (0.0, 0.1, 3.04), "C": (-1.0, 0.42, 3.31)}      # where their feet are in the model
BIRD = 0.72                                                                              # how long they are, in studs
RIM, PERCH, SHALLOW = 3.31, 1.27, 3.04
WISH = (0.3, -0.9, 1.3)                                                                  # where the coin lies in the wishing well


def fold(q):
    """What turns a spread wing (q = 1 right, -1 left) into a folded one: its tip to the back, its feathers down, hugging the body."""
    toe, lean, droop = 0.2, 0.3, -0.16
    o = [-q * math.sin(toe), math.cos(toe), droop]
    n = math.sqrt(sum(v * v for v in o))
    o = [v / n for v in o]
    u = [q * math.sin(lean), 0.0, -math.cos(lean)]
    d = sum(a * b for a, b in zip(o, u))
    u = [a - d * b for a, b in zip(u, o)]
    n = math.sqrt(sum(v * v for v in u))
    u = [v / n for v in u]
    c = [o[1] * u[2] - o[2] * u[1], o[2] * u[0] - o[0] * u[2], o[0] * u[1] - o[1] * u[0]]
    return [[q * o[i], u[i], q * c[i]] for i in range(3)]


class Bird:
    def __init__(self, which):
        self.name, self.rest = "BathBird" + which, BIRDS[which]
        self.keys = {self.name + p: [] for p in ("", "Head", "WingL", "WingR")}

    def put(self, part, t, p, ease=SMOOTH):
        self.keys[self.name + part].append((round(t, 3), p, ease))

    def body(self, t, at, yaw, pitch=0, roll=0, ease=SMOOTH):
        """pitch: nose down. yaw 0 looks to the front, 90 to +x."""
        self.put("", t, pose(mul(rot(2, yaw), mul(rot(0, pitch), rot(1, roll))), [a - b for a, b in zip(at, self.rest)]), ease)
        self.now = (at, yaw)

    def head(self, t, pitch=0, yaw=0, roll=0):
        self.put("Head", t, pose(mul(rot(2, yaw), mul(rot(0, pitch), rot(1, roll)))))

    def wings(self, t, lift=None):
        """lift: degrees above flat, or None for folded."""
        for q, side in ((-1, "L"), (1, "R")):
            m = rot(2, 0) if lift is None else mul(rot(1, -q * lift), flip(fold(q)))
            self.put("Wing" + side, t, pose(m))

    def flaps(self, t0, t1, up=62, down=-34, beat=0.11, close=True):
        self.wings(t0)
        n = max(2, round((t1 - t0 - 0.3) / beat / 2) * 2)
        for i in range(n + 1):
            self.wings(t0 + 0.1 + (t1 - t0 - 0.3) * i / n, up if i % 2 == 0 else down)
        if close:
            self.wings(t1)

    def fly(self, t0, t1, points, first=None, last=None):
        """Along a smooth line. Slows down for landing (last: the yaw it lands with), speeds up when leaving (first)."""
        n = round((t1 - t0) / 0.16)
        def at(u):
            x = min(max(u, 0), 1) * (len(points) - 1)
            i = min(int(x), len(points) - 2)
            f = x - i
            p = [points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, len(points) - 1)]]
            return [0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - 3 * c + d - a) * f ** 3) for a, b, c, d in zip(*p)]
        for i in range(n + 1):
            u = i / n
            along = 1 - (1 - u) ** 1.7 if last is not None else u ** 1.6
            here, next_, before = at(along), at(along + 0.02), at(along - 0.02)
            d = [b - a for a, b in zip(before, next_)]
            yaw = math.degrees(math.atan2(d[0], -d[1]))
            pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))) * 0.5
            if last is not None:                                   # rears up to brake
                w = max(0.0, (u - 0.55) / 0.45)
                yaw = yaw + ((last - yaw + 180) % 360 - 180) * w * w
                pitch = pitch * (1 - w) - 38 * math.sin(math.pi * min(w, 1)) ** 0.8
            if first is not None:
                w = max(0.0, 1 - u / 0.35)
                yaw = yaw + ((first - yaw + 180) % 360 - 180) * w
                pitch -= 16 * w
            self.body(t0 + (t1 - t0) * u, here, yaw, pitch, 0, LINEAR if i < n else SMOOTH)

    def hop(self, t, at, yaw, high=0.2, long=0.24):
        a, y0 = self.now
        self.body(t, a, y0, 0, 0, SMOOTH)
        self.body(t + 0.07, [a[0], a[1], a[2] - 0.03], y0, 8, 0, SLOW_DOWN)
        self.body(t + 0.07 + long / 2, [(p + q) / 2 for p, q in zip(a[:2], at[:2])] + [max(a[2], at[2]) + high], y0 + ((yaw - y0 + 180) % 360 - 180) / 2, -8, 0, SPEED_UP)
        self.body(t + 0.07 + long, at, yaw, 6, 0, SMOOTH)
        self.body(t + 0.2 + long, at, yaw)

    def drink(self, t, tip=36):
        """Bends down to the water, then lifts its beak to swallow."""
        a, y = self.now
        self.body(t, a, y)
        self.body(t + 0.3, a, y, tip)
        self.body(t + 0.62, a, y, tip)
        self.body(t + 0.95, a, y, -10)
        self.body(t + 1.4, a, y, -10)
        self.body(t + 1.65, a, y)
        for d, p in ((0, 0), (0.3, 30), (0.42, 40), (0.52, 28), (0.62, 40), (0.95, -30), (1.1, -20), (1.22, -30), (1.4, -28), (1.65, 0)):
            self.head(t + d, p)
        return t + 0.42

    def look(self, t, *yaws):
        self.head(t)
        for i, y in enumerate(yaws):                               # birds turn their heads quickly and hold them still
            self.head(t + 0.12 + i * 0.5, -4, y, y * 0.15)
            self.head(t + 0.46 + i * 0.5, -4, y, y * 0.15)
        self.head(t + 0.12 + len(yaws) * 0.5)

    def done(self, end, start):
        """Everything rests before the first key and after the last, and waits out of sight at `start`."""
        for part, keys in self.keys.items():
            if part == self.name:
                keys.insert(0, (0, keys[0][1], LINEAR))
                keys.append((end, keys[0][1], LINEAR))
            else:
                keys[:] = beats(end, *keys)
            assert all(a[0] < b[0] for a, b in zip(keys, keys[1:])), (part, [k[0] for k in keys])
        return self.keys


def on_rim(degrees, z=RIM):
    a = math.radians(degrees)
    return [PERCH * math.cos(a), PERCH * math.sin(a), z]


def inward(degrees):
    return degrees - 90                                            # the yaw of a bird on the rim that looks at the water


def birdbath():
    end = 28
    marks = []
    a, b, c = Bird("A"), Bird("B"), Bird("C")

    def visit(bird, t0, t1, far, bend, spot, yaw):
        marks.extend((t0, "Show " + p) for p in bird.keys)
        bird.fly(t0, t1, [far, bend, [spot[0] * 1.9, spot[1] * 1.9, spot[2] + 1.1], spot], last=yaw)
        bird.flaps(t0 + 0.01, t1 + 0.12)

    def leave(bird, t0, t1, bend, far):
        spot, yaw = bird.now
        out = [spot[0] * 1.7, spot[1] * 1.7, spot[2] + 1.0]
        bird.flaps(t0 - 0.06, t1 - 0.02, close=True)
        bird.fly(t0, t1, [spot, out, bend, far], first=yaw)
        marks.extend((round(t1, 3), "Hide " + p) for p in bird.keys)

    # The bluebird comes from the left and drinks; the robin's splashing makes it hop aside.
    left = 178
    visit(a, 1.2, 3.8, [-13, -4, 12], [-7, 3, 8.5], on_rim(left), inward(left))
    a.look(4.2, 35, -30)
    marks.append((a.drink(5.5), "Burst BathSipA"))
    marks.append((a.drink(7.5), "Burst BathSipA"))
    # The robin lands on the right and jumps in.
    right = 8
    visit(b, 4.6, 7.2, [13, 5, 12.5], [8, -4, 8], on_rim(right), inward(right))
    b.look(7.6, -30, 40)
    b.hop(9.3, [0.42, -0.1, SHALLOW], -70, 0.3, 0.3)
    marks.append((9.68, "Burst BathSplash"))
    t = 10.2
    for i in range(3):                                             # ducks under and showers itself, three times
        b.body(t, [0.42, -0.1, SHALLOW], -70)
        b.body(t + 0.2, [0.4, -0.1, SHALLOW - 0.05], -70, 30, 0)
        for q in range(6):
            b.body(t + 0.3 + q * 0.09, [0.42, -0.1, SHALLOW - 0.02], -70, 10, 13 if q % 2 else -13)
        b.head(t, 0)
        b.head(t + 0.2, 34)
        b.head(t + 0.4, -20)
        b.head(t + 0.8, 0)
        b.wings(t + 0.1)
        for q in range(6):
            b.wings(t + 0.22 + q * 0.09, 40 if q % 2 else -14)
        b.wings(t + 0.86)
        marks += [(round(t + 0.32, 3), "Burst BathSplash"), (round(t + 0.6, 3), "Burst BathSplash")]
        t += 1.2
    a.hop(10.5, on_rim(203), inward(203))
    a.look(11.1, -25, -45)
    b.hop(13.9, on_rim(right), inward(right), 0.34, 0.3)
    spot = on_rim(right)
    for q in range(7):                                             # shakes itself dry
        b.body(14.7 + q * 0.07, spot, inward(right), -4, (12 if q % 2 else -12) if 0 < q < 6 else 0)
    marks.append((14.85, "Burst BathShake"))
    # The canary comes to the back and sings.
    back = 97
    visit(c, 8.4, 11.0, [4, 13, 13], [-5, 8, 8.5], on_rim(back), inward(back))
    c.look(11.4, 30, -40)
    for i in range(4):
        c.head(13.2 + i * 0.5, 0)
        c.head(13.36 + i * 0.5, -26, 8 if i % 2 else -8)
        c.head(13.56 + i * 0.5, -20, 8 if i % 2 else -8)
    c.head(15.2)
    marks += [(13.4, "Burst BathSong"), (14.4, "Burst BathSong")]
    marks.append((c.drink(15.8), "Burst BathSipC"))
    # Off again, one after the other.
    a.look(13.4, 30)
    a.hop(15.3, on_rim(203), 203 + 90, 0.24)
    leave(a, 15.9, 18.1, [-8, -4, 8], [-12, -9, 13.5])
    b.look(16.2, 40, -35)
    marks.append((b.drink(17.8), "Burst BathSipB"))
    c.hop(18.5, on_rim(back), back + 60, 0.24)
    leave(c, 19.1, 21.3, [4, 7, 8.5], [10, 11, 13.5])
    b.look(19.9, -45, 30)
    b.hop(21.6, spot, right + 80, 0.24)
    leave(b, 22.2, 24.4, [7, -5, 8], [13, -7, 13])
    joints = {}
    for bird in (a, b, c):
        joints.update(bird.done(end, None))
    clip("Water_Birdbath_Idle", joints, markers=sorted(marks))


# ---------------------------------------------------------------------------
# The others
# ---------------------------------------------------------------------------

def hand_pump():
    """Four strokes, each with a gush, then it drips. The duck rides the waves."""
    end = 14
    handle, rod, marks = [], [], []
    for i in range(4):
        t = 1.6 + i * 1.05
        handle += [(t, (0, 0, 0)), (t + 0.42, (0, 0, -52)), (t + 0.5, (0, 0, -52), SPEED_UP), (t + 0.86, (0, 0, 4), SLOW_DOWN)]
        rod += [(t, (0, 0, 0)), (t + 0.42, (0, 0, 0, 0, -0.3, 0)), (t + 0.5, (0, 0, 0, 0, -0.3, 0), SPEED_UP), (t + 0.86, (0, 0, 0), SLOW_DOWN)]
        marks += [(round(t + 0.6 + q * 0.09, 3), "Burst PumpGush") for q in range(9)]
        marks += [(round(t + 0.86 + q * 0.27, 3), "Burst PumpSplash") for q in range(3)]
    duck = [(0, (0, 0, 2, 0, 0, 0)), (1.0, (2, 6, -2, 0, 0.015, 0)), (2.0, (-2, 10, 2, 0, 0, 0))]
    for i in range(9):
        s = 1 if i % 2 else -1
        duck.append((2.6 + i * 0.52, (6 * s, 10 + 9 * i, 5 * s, 0, 0.05 * s, 0)))
    duck += [(7.9, (-3, 70, 3, 0, 0.02, 0)), (9.2, (3, 50, -3, 0, 0, 0)), (10.6, (-2, 30, 2, 0, 0.015, 0)), (12.2, (2, 12, -2, 0, 0, 0)), (end, (0, 0, 2, 0, 0, 0))]
    clip("Water_Pump_Idle", {"PumpHandle": beats(end, *handle), "PumpRod": beats(end, *rod), "PumpDuck": [(k + (SMOOTH,))[:3] for k in duck]}, markers=sorted(marks))


def wishing_well():
    """The bucket goes down, fills and comes up again. Once a round a coin flies in and a wish sparkles."""
    end, deep = 20, 1.75
    crank, bucket = [(0, (0, 0, 0), SMOOTH)], [(0, (0, 0, 0), SMOOTH)]
    n = 12
    def run(t0, t1, up):
        for i in range(n + 1):
            u = i / n
            e = u * u * (3 - 2 * u)
            u = 1 - e if up else e
            crank.append((round(t0 + (t1 - t0) * i / n, 3), (-1080 * u, 0, 0), LINEAR))
            bucket.append((round(t0 + (t1 - t0) * i / n, 3), (1.4 * math.sin(i * 1.3) * (0 < i < n), 0, 0.8 * math.sin(i * 0.9) * (0 < i < n), 0, -deep * u, 0), LINEAR))
    run(1.0, 4.4, False)
    bucket += [(4.9, (3, 0, 5, 0, -deep - 0.08, 0), SMOOTH), (5.5, (0, 0, 0, 0, -deep, 0), SMOOTH)]
    crank.append((5.9, (0, 0, 0), LINEAR))
    bucket.append((5.9, (0, 0, 0, 0, -deep, 0), LINEAR))
    run(6.0, 10.2, True)
    bucket += [(10.7, (3, 0, 0), SMOOTH), (11.3, (-2, 0, 0), SMOOTH), (11.9, (1, 0, 0), SMOOTH), (12.5, (0, 0, 0), SMOOTH), (end, (0, 0, 0), SMOOTH)]
    crank.append((end, (0, 0, 0), SMOOTH))
    # The coin lies in the water in the model, where nobody sees it, and spins through the air to that place.
    toss, a, b, top = 14.2, (0.9, -5.2, 2.6), WISH, 5.2
    coin = [(0, (0, 0, 0), LINEAR), (toss - 0.1, (0, 0, 0), LINEAR)]
    m = 14
    for i in range(m + 1):
        u = i / m
        p = [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u + 4 * (top - 2) * u * (1 - u) * 0.62]
        coin.append((round(toss + 1.3 * u, 3), pose(rot(0, 85 * i), [q - r for q, r in zip(p, WISH)]), LINEAR))
    coin.append((end, (0, 0, 0), LINEAR))
    clip("Water_Well_Idle", {"WellCrank": crank, "WellBucket": bucket, "WellCoin": coin}, markers=[
        (4.5, "Burst WellDip"), (6.6, "Burst WellDrip"), (7.6, "Burst WellDrip"), (8.6, "Burst WellDrip"), (9.8, "Burst WellDrip"),
        (toss, "Show WellCoin"), (toss + 1.3, "Hide WellCoin"), (toss + 1.31, "Burst WellDip"), (toss + 1.6, "Burst WellWish"), (toss + 2.3, "Burst WellWish")])


def rain_chain():
    """The chain swings a little from its hook, its lower half always a bit behind. A tinkle of sparkles once a round."""
    end = 12
    top, low = [], []
    for i in range(17):
        t = end * i / 16
        w = math.tau * t / end
        top.append((t, (0.9 * math.sin(3 * w) + 0.4 * math.sin(2 * w), 0, 1.3 * math.sin(2 * w + 0.5)), LINEAR))
        low.append((t, (1.5 * math.sin(3 * w - 0.8), 5 * math.sin(w), 1.7 * math.sin(2 * w - 0.5)), LINEAR))
    clip("Water_RainChain_Idle", {"RainChain": top, "RainChainLow": low})


BATH = [("BathBird" + b + p) for b in BIRDS for p in ("", "Head", "WingL", "WingR")]
RIGS = {
    "crate_water": dict(CRATE, welds={"CrateGlow": "CrateBody", "WaterCrateLid": "CrateLid"}),
    "deco_birdbath": dict(idle="Water_Birdbath_Idle", hides=BATH, joints={j: TOP if len(j) == 9 else j[:9] for j in BATH}),
    "deco_hand_pump": dict(idle="Water_Pump_Idle", joints={"PumpHandle": TOP, "PumpRod": TOP, "PumpDuck": TOP}),
    "deco_wishing_well": dict(idle="Water_Well_Idle", hides=["WellCoin"], joints={"WellCrank": TOP, "WellBucket": TOP, "WellCoin": TOP}),
    "deco_rain_chain": dict(idle="Water_RainChain_Idle", joints={"RainChain": TOP, "RainChainLow": "RainChain"}),
}


def clips():
    birdbath()
    hand_pump()
    wishing_well()
    rain_chain()
