"""Joints and clips of the lanterns, lamps and fires of the Lights Crate (assets/blender/lights.py). Run decor_rig.py, not this file."""
import math

from decor_rig import LINEAR, SMOOTH, TOP, clip, turn


def moths(*names):
    return {n + q: up for n in names for q, up in (("", TOP), ("L", n), ("R", n))}


RIGS = {
    "deco_lantern_post": dict(idle="Lantern_Post_Idle", joints={"PostLantern": TOP, **moths("PostMoth")}, welds={"GlassPost": "PostLantern", "GlowPost": "PostLantern"}),
    "deco_torch": dict(idle="Torch_Idle", joints={"FlameTorchA": TOP, "FlameTorchB": TOP, "GlowTorch": TOP}),
    "deco_string_lights": dict(idle="String_Lights_Idle", joints={"StringBulbs": TOP, "StringFlags": TOP}, welds={"GlowBulbs": "StringBulbs"}),
    "deco_lamp_post": dict(idle="Lamp_Post_Idle", joints={"LampBasketL": TOP, "LampBasketR": TOP, **moths("LampMothA", "LampMothB")}),
    "deco_fire_pit": dict(idle="Fire_Pit_Idle", joints={"FireKettle": TOP, "FlameFireA": TOP, "FlameFireB": TOP, "GlowFire": TOP}),
    "deco_lantern_arch": dict(idle="Lantern_Arch_Idle", joints={"Paper" + q: TOP for q in "ABCD"}, welds={"GlowPaper" + q: "Paper" + q for q in "ABCD"}),
}


def swing(seconds, x=0.0, z=0.0, beats=2, phase=0.0, gust=0.0):
    """Hanging in a light wind: x degrees to and fro, z degrees sideways a quarter behind. gust: how much stronger halfway."""
    n = 8 * beats
    out = []
    for i in range(n + 1):
        t = i / n
        a = math.tau * (beats * t + phase)
        k = 1 + gust * math.sin(math.pi * t) ** 2
        out.append((seconds * t, (x * k * math.sin(a), 0, z * k * math.cos(a)), LINEAR))
    return out


def moth(name, seconds, rounds, side, bob, beat=0.14):
    """Round and round, up and down, now and then gliding. side: 1 if it looks to the back at rest, -1 if to the front."""
    out = {name: turn(seconds, 360 * rounds, steps=8 * rounds, wobble=lambda k: (0, bob * math.sin(math.tau * 2 * k) + 0.4 * bob * math.sin(math.tau * 5 * k), 0))}
    n = int(round(seconds / beat / 2)) * 2
    up, glide = [], range(int(n * 0.6), int(n * 0.6) + 5)
    for i in range(n + 1):
        lift = 24 if i in glide else (62 if i % 2 == 0 else -22)
        up.append((round(seconds * i / n, 3), lift))
    for q, s in (("L", -side), ("R", side)):
        out[name + q] = [(t, (0, 0, s * a), LINEAR) for t, a in up]
    return out


# Flames: (when, how far down, lean to the back, lean sideways, turn). They grow by rising out of the coals.
def lick(seconds, deep, lean, keys):
    out = [(seconds * t, (lean * a, r, lean * b, 0, -deep * d, 0), SMOOTH) for t, d, a, b, r in keys]
    return out + [(seconds, out[0][1], SMOOTH)]


LICK_A = ((0, 0.1, 0.4, 0.2, 0), (0.12, 0.7, -0.3, 0.6, 9), (0.24, 0.0, -0.8, -0.2, -6), (0.4, 0.55, 0.3, -0.9, 5), (0.52, 0.2, 0.9, 0.1, 14), (0.66, 0.9, 0.1, 0.8, 2), (0.78, 0.05, -0.6, 0.4, -9), (0.9, 0.5, -0.2, -0.5, -3))
LICK_B = ((0, 0.8, -0.5, 0.3, 4), (0.14, 0.1, 0.3, 0.9, -8), (0.3, 0.75, 0.8, -0.3, -2), (0.44, 0.0, -0.2, -0.8, 11), (0.6, 0.6, -0.9, 0.2, 5), (0.72, 0.15, 0.2, 0.6, -10), (0.86, 1.0, 0.6, -0.4, -4))
LICK_C = ((0, 0.3, 0.2, -0.6, -8), (0.18, 0.9, 0.7, 0.1, 6), (0.34, 0.15, -0.5, 0.7, 12), (0.5, 0.8, -0.7, -0.4, -4), (0.68, 0.0, 0.4, -0.8, -12), (0.84, 0.7, 0.6, 0.6, 3))


def clips():
    s = 12
    clip("Lantern_Post_Idle", {"PostLantern": swing(s, 3.5, 5, 4, gust=0.5), **moth("PostMoth", s, 3, 1, 0.22)})
    s = 3.2
    clip("Torch_Idle", {"FlameTorchA": lick(s, 0.2, 7, LICK_A), "FlameTorchB": lick(s, 0.16, 6, LICK_B), "GlowTorch": lick(s, 0.1, 4, LICK_C)})
    s = 12
    clip("String_Lights_Idle", {"StringBulbs": swing(s, 5, 0, 3, gust=0.8), "StringFlags": swing(s, 8, 0, 4, 0.2, 0.8)})
    s = 14
    clip("Lamp_Post_Idle", {"LampBasketL": swing(s, 3, 3, 4, gust=0.5), "LampBasketR": swing(s, 3, 3, 4, 0.35, 0.5), **moth("LampMothA", s, 3, 1, 0.3), **moth("LampMothB", s, 4, -1, 0.35)})
    s, rounds = 4, 3                                               # a log pops once in twelve seconds
    def again(keys):
        return [(t + s * r, p, e) for r in range(rounds) for t, p, e in keys[:-1]] + [(s * rounds, keys[-1][1], keys[-1][2])]
    clip("Fire_Pit_Idle", {"FlameFireA": again(lick(s, 0.5, 6, LICK_A)), "FlameFireB": again(lick(s, 0.45, 6, LICK_B)), "GlowFire": again(lick(s, 0.35, 5, LICK_C)),
                           "FireKettle": swing(s * rounds, 2.5, 4, 5, gust=0.6)}, markers=[(7.4, "Burst Pop")])
    s = 14
    clip("Lantern_Arch_Idle", {"PaperA": swing(s, 6, 0, 3, 0.0, 0.7), "PaperB": swing(s, 7, 0, 4, 0.3, 0.7), "PaperC": swing(s, 6, 0, 3, 0.55, 0.7), "PaperD": swing(s, 7, 0, 4, 0.8, 0.7)})
