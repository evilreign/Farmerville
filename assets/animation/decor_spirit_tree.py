"""Joints and clip of the spirit tree, the Garden Crate's rare one. Run decor_rig.py, not this file."""
import math

from decor_rig import LINEAR, SLOW_DOWN, SMOOTH, TOP, beats, clip

CLIP = "Garden_Spirit_Idle"
WISPS = {}                                                         # where blender/spirit_pack.py puts them, in the game's axes
for _i in range(6):
    _a = math.tau * _i / 6 + 0.5
    WISPS["Wisp" + "ABCDEF"[_i]] = (-3.4 * math.cos(_a), 12.4 + 0.5 * (_i % 3), 3.4 * math.sin(_a))
LEAVES, STRANDS, RINGS = ["Leaves" + c for c in "ABC"], ["Blossom" + c for c in "ABCD"], ["PetalRing" + c for c in "ABC"]
RUNS = ["GlowRootTips", "GlowRoots", "GlowTrunk", "GlowBrow", "GlowBoughs"]

RIGS = {
    "deco_spirit_tree": dict(
        idle=CLIP,
        joints=dict({"SpiritLidL": TOP, "SpiritLidR": TOP}, **{n: TOP for n in LEAVES + STRANDS + RINGS + list(WISPS)}),
        welds={"Veil" + n: n for n in WISPS},
        hides=RUNS + ["SpiritPupils"] + RINGS + [v + n for n in WISPS for v in ("", "Veil")],
        # how strongly the pictures shine by themselves, asleep and awake
        shines=dict({"Body": (0.6, 3.0), "Mushrooms": (0.5, 2.0)}, **{n: (0.1, 0.8) for n in LEAVES + STRANDS}),
    ),
}


def clips():
    """Asleep, with only a glimmer in its cracks. Light climbs from the tips of the roots into the crown, the eyes open, spirits
    and petals go round it; then the light sinks back into the ground and it sleeps on."""
    s, up, down = 32, 7.0, 24.0
    joints, marks = {}, []
    light = lambda t, *names: marks.extend((round(t, 3), "Light " + n) for n in names)
    dim = lambda t, *names: marks.extend((round(t, 3), "Dim " + n) for n in names)

    for i, name in enumerate(RUNS):
        light(up + 0.55 * i, name)
        dim(down + 0.6 * (len(RUNS) - 1 - i), name)
    light(up + 1.65, "Body")
    light(up + 0.55, "Mushrooms")
    dim(down + 0.9, "Body")
    dim(down + 1.8, "Mushrooms")
    light(up + 2.4, *LEAVES, *STRANDS)
    dim(down, *LEAVES, *STRANDS)
    light(up + 2.4, "SpiritPupils")
    dim(down + 1.0, "SpiritPupils")
    marks += [(up + 0.55, "Burst SpiritRoots"), (up + 2.8, "Burst SpiritWake"), (15.0, "Burst SpiritWake"), (19.0, "Burst SpiritWake")]

    # eyelids: they lift under the brow. A drowsy peek, then wide; slow blinks
    shut, peek, wide = (0, 0, 0), (0, 0, 0, 0, 0.16, 0.05), (0, 0, 0, 0, 0.6, 0.3)
    for name, late in (("SpiritLidL", 0.0), ("SpiritLidR", 0.18)):
        keys = [(9.2 + late, shut), (9.9 + late, peek), (10.3 + late, peek), (11.2 + late, wide, SLOW_DOWN)]
        for t in (13.6, 17.2, 17.65, 21.0):
            keys += [(t, wide), (t + 0.14, (0, 0, 0, 0, 0.04, 0.02)), (t + 0.36, wide)]
        joints[name] = beats(s, *keys, (22.6, wide), (23.6, peek), (24.1, (0, 0, 0, 0, 0.26, 0.1)), (25.2, shut))

    # the crown breathes; a deep breath as the light arrives
    for i, name in enumerate(LEAVES):
        a = math.tau * (i + 0.5) / 3
        keys = []
        for k in range(1, 8):
            t, q = 4.0 * k + 0.35 * i, (-1) ** k
            strong = 1.5 if up < t < down else 0.8
            keys.append((t, (strong * q * math.sin(a), 0, strong * q * math.cos(a), 0, 0.07 * strong * (q + 1), 0)))
        joints[name] = beats(s, *keys)
    for i, name in enumerate(STRANDS):
        a = math.tau * (i + 0.5) / 4
        keys = []
        for k in range(1, 15):
            t, q = 2.1 * k + 0.3 * i, (-1) ** k
            strong = 3.4 if up + 2 < t < down else 1.7
            keys.append((t, (strong * q * math.sin(a + 0.6), 0, strong * q * math.cos(a + 0.6))))
        joints[name] = beats(s, *keys)

    # petals on a rising swirl, each ring at its own pace
    for i, name in enumerate(RINGS):
        a, b, turns = 10.2 + 0.5 * i, 22.4 + 0.4 * i, (1.5, 1.25, 1.75)[i]
        n = 24
        light(a, name)
        dim(b - 0.9, name)
        keys = [(a - 0.3, (0, 0, 0), LINEAR)]
        for k in range(1, n + 1):
            f = k / n
            keys.append((a - 0.3 + (b + 1.4 - a) * f, (0, -360 * turns * f, 0, 0, 1.6 * f + 0.25 * math.sin(math.tau * f * 2), 0), LINEAR))
        joints[name] = beats(s, *keys)

    # the spirits slip out of the crown, chase each other round the trunk and up again
    for i, (name, (x, y, z)) in enumerate(WISPS.items()):
        a, b, n = 10.3 + 0.3 * i, 23.0 + 0.2 * i, 54
        r0, a0 = math.hypot(x, z), math.atan2(z, x)

        def at(f):
            f = min(max(f, 0), 1)
            out = min(1, f / 0.18, (1 - f) / 0.18)
            out = out * out * (3 - 2 * out)
            ang = a0 - math.tau * 2 * f
            r = r0 + (6.1 + 0.6 * math.sin(math.tau * 3 * f + i) - r0) * out
            h = y + (6.2 + 2.9 * math.sin(math.tau * 1.5 * f + 1.9 * i) - y) * out
            return r * math.cos(ang), h, r * math.sin(ang)
        light(a + 0.1, name, "Veil" + name)
        dim(b - 1.6, name, "Veil" + name)
        keys, yaw = [], None
        for k in range(n + 1):
            f = k / n
            p, q = at(f - 0.006), at(f + 0.006)
            d = [v - u for u, v in zip(p, q)]
            new = math.degrees(math.atan2(-d[0], -d[2]))
            yaw = new if yaw is None else yaw + (new - yaw + 180) % 360 - 180
            c = at(f)
            pitch = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
            keys.append((a + (b - a) * f, (0.8 * pitch, yaw, 0, c[0] - x, c[1] - y, c[2] - z), LINEAR))
        joints[name] = beats(s, (a - 0.2, (0, 0, 0)), *keys, (b + 0.6, (0, 0, 0)))
    clip(CLIP, joints, markers=sorted(marks))
