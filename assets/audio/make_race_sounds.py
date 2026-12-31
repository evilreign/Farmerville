#!/usr/bin/env python3
"""Make the sounds of the chicken run: the tornado, the stampede and everything the runner meets.

Real recordings, all Creative Commons 0 (recordings/SOURCES.md), cut, cleaned and levelled,
except the rooster and the hooves: those are as they were recorded. Only
the notes (corn, perfect jump, close call, warning, countdown) and the low rumbles are synthesised.

Outputs (in the same folder as this script):
    race_tornado.ogg    12 s loop: a gale, its howl and a deep rumble
    race_hooves.ogg     6 s loop: a herd at full gallop (horses: there is no free recording of cattle)
    race_effects.ogg    all the short ones in one file
and src/shared/Config/RaceSounds.luau, which says where each short one is.

    pip install numpy      (and ffmpeg on PATH)
    python3 assets/audio/make_race_sounds.py
"""

import os
import subprocess

import numpy as np

from make_standoff_audio import SR, fade, fft_filter, to_ogg, write_wav
from make_animal_audio import level

HERE = os.path.dirname(os.path.abspath(__file__))
LUA = os.path.join(HERE, "..", "..", "src", "shared", "Config", "RaceSounds.luau")
GAP, SPARE = 0.35, 0.12  # as in make_animal_audio.py


def cut(name, start, end, pitch=1.0, lo=60, hi=12000, fout=0.05, fin=0.002):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "recordings", "race", name + ".mp3"), "-ac", "1",
           "-af", "atrim=%.3f:%.3f,asetpts=N/SR/TB,aresample=%d,asetrate=%d,aresample=%d" % (start, end, SR, SR * pitch, SR), "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, "f4").astype(float)
    return fade(fft_filter(x, lo=lo, hi=hi, order=2), fin, min(fout, len(x) / SR * 0.9))


def original(name, start, end, db):
    """A piece of an animal's recording as it is, only turned up or down: Alex prefers them to cleaned-up ones."""
    cmd = ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "recordings", "race", name + ".mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, "f4").astype(float)
    x = fade(x[int(start * SR): int(end * SR)], 0.005, 0.05)
    return x * min(10 ** (db / 20) / np.sqrt(np.mean(x ** 2)), 10 ** (-1 / 20) / np.abs(x).max())


def mix(seconds, *parts):
    """(when, how loud, sound) on top of each other."""
    x = np.zeros(int(seconds * SR))
    for at, gain, y in parts:
        i = int(at * SR)
        y = y[: len(x) - i]
        x[i: i + len(y)] += gain * y / np.abs(y).max()
    return x


def rumble(n, lo, hi, seed, waves):
    """Low noise that loops, swelling `waves` times."""
    x = np.random.default_rng(seed).standard_normal(n)
    x = fft_filter(x, lo=lo, hi=hi, order=3, circular=True)
    t = np.arange(n) / n
    return x / np.abs(x).max() * (0.75 + 0.25 * np.sin(2 * np.pi * waves * t + seed))


def loop(x, seconds, over):
    """The end runs into the start, without a dip or a click."""
    n, k = int(seconds * SR), int(over * SR)
    x = x[: n + k].copy()
    a = np.linspace(0, np.pi / 2, k)
    x[:k] = x[:k] * np.sin(a) + x[n: n + k] * np.cos(a)
    return x[:n]


def even(x, seconds=0.6, amount=0.7):
    """Evens out loud and quiet stretches."""
    k = int(seconds * SR)
    total = np.concatenate([[0], np.cumsum(np.pad(x ** 2, k, mode="reflect"))])
    e = np.sqrt(np.maximum(total[k + k // 2: k + k // 2 + len(x)] - total[k - k // 2: k - k // 2 + len(x)], 0) / k)
    return x * (e.mean() / (e + 1e-6)) ** amount


def note(hz, ring, bright=0.5, metal=False):
    """A plucked bar; metal: a farm triangle."""
    t = np.arange(int(min(ring * 5, 1.6) * SR)) / SR
    tones = ((1, 1, 1), (2.76, 0.6, 0.6), (5.4, 0.4, 0.35), (8.9, 0.2, 0.2)) if metal else ((1, 1, 1), (2, 0.3 * bright, 0.6), (3.93, 0.35 * bright, 0.3))
    y = sum(a * np.sin(2 * np.pi * hz * m * t) * np.exp(-t / (ring * d)) for m, a, d in tones if hz * m < 14000)
    return fade(y, 0.002, 0.05)


def thump(hz, ring=0.09):
    t = np.arange(int(0.4 * SR)) / SR
    return fade(np.sin(2 * np.pi * (hz * t + 1.6 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / ring), 0.001, 0.05)


def effects():
    knock = lambda a, p, lo=90: cut("knock", a, a + 0.32, p, lo=lo, fout=0.2)
    dirt = lambda p=1.0: cut("body_fall", 0.36, 0.95, p, lo=50, fout=0.3)
    swish = lambda a, p: cut("swishes", a - 0.22, a + 0.4, p, lo=250, fout=0.2, fin=0.05)
    return {
        # name: (how loud in dB, takes)
        "count": (-18, [mix(0.4, (0, 1, note(523, 0.09)), (0, 0.6, knock(6.38, 1.2)))]),
        "jump": (-24, [swish(2.2, 1.1), swish(5.5, 1.2), swish(7.15, 1.15)]),
        "land": (-24, [mix(0.4, (0, 1, dirt(1.25)[: int(0.3 * SR)]), (0, 0.5, thump(85, 0.05)))]),
        "corn": (-19, [mix(0.7, (0, 0.8, note(1047, 0.1)), (0.06, 1, note(1568, 0.16)))]),
        "perfect": (-17, [mix(1.1, (0, 0.8, note(1047, 0.12)), (0.07, 0.9, note(1319, 0.12)), (0.14, 1, note(1568, 0.14)), (0.21, 1, note(2093, 0.25)))]),
        "close": (-17, [mix(0.9, (0, 1, swish(3.05, 0.8)), (0.12, 0.35, note(1568, 0.12)), (0.2, 0.35, note(2093, 0.2)))]),
        "hot": (-16, [mix(1.3, (0, 1, cut("flames", 23.72, 24.75, 0.9, lo=70, fout=0.4, fin=0.03)), (0.1, 0.35, note(784, 0.2)), (0.2, 0.35, note(1175, 0.3)))]),
        "hurdle": (-14, [mix(0.7, (0, 1, knock(12.38, 0.95)), (0.07, 0.6, knock(11.93, 1.1)), (0.1, 0.5, dirt())), mix(0.7, (0, 1, knock(6.38, 0.9)), (0.09, 0.5, knock(6.83, 1.15)), (0.1, 0.5, dirt(1.1)))]),
        "bale": (-14, [mix(0.8, (0, 1, dirt(0.85)), (0, 0.7, cut("plants", 12.02, 12.6, 0.9, lo=300, fout=0.3)), (0, 0.6, thump(70)))]),
        "mud": (-15, [mix(0.6, (0, 1, cut("splat", 0, 0.38, 0.9, lo=70)), (0.02, 0.4, thump(80, 0.05))), mix(0.6, (0, 1, cut("splat", 0, 0.38, 1.05, lo=70)), (0.02, 0.4, thump(90, 0.05)))]),
        "crack": (-14, [mix(0.7, (0, 1, cut("wood_break", 3.5, 4.1, 0.8, lo=70, fout=0.4)), (0.02, 0.6, cut("wood_tear", 0, 0.5, 0.9, fout=0.3))),
                        mix(0.7, (0, 1, cut("wood_break", 0.26, 0.8, 0.75, lo=70, fout=0.4)), (0.0, 0.8, cut("wood_tear", 0, 0.6, 0.8, fout=0.3))),
                        mix(0.7, (0, 0.9, cut("wood_break", 1.7, 2.3, 0.7, lo=70, fout=0.4)), (0.01, 0.8, cut("wood_tear", 0, 0.5, 1.05, fout=0.3)))]),
        "thunder": (-10, [cut("thunder_near", 0.55, 3.9, 1.0, lo=35, fout=2.0), cut("thunder_crash", 0.82, 4.3, 0.95, lo=35, fout=2.0)]),
        "warn": (-17, [mix(1.4, *[(i * 0.13, 1 if i % 2 == 0 else 0.8, note(1245 if i % 2 == 0 else 1319, 0.22, metal=True)) for i in range(6)])]),
        "crow": (None, [original("rooster", 1.95, 4.65, -15.5)]),
        "cheer": (-17, [cut("cheer", 0.15, 3.6, 1.0, lo=150, fout=1.2, fin=0.05)]),
    }


def save(name, x, db):
    x = x - x.mean()
    x = x * 10 ** (db / 20) / np.sqrt(np.mean(x ** 2))
    x = np.tanh(x * 1.1) / 1.1
    peak = 20 * np.log10(np.abs(x).max())
    wav = write_wav(name + ".wav", x)
    print("%-14s %5.1f s  peak %.1f dB  rms %.1f dB  %d kB" % (name, len(x) / SR, peak, 20 * np.log10(np.sqrt(np.mean(x ** 2))), os.path.getsize(to_ogg(wav)) // 1000))
    os.remove(wav)


def main():
    seconds, over = 12, 3
    long = seconds + over + 0.2
    gale = loop(even(cut("gale", 2, 2 + long, 1.0, lo=50, fout=0.01)), seconds, over)
    howl = loop(even(cut("howl", 22, 22 + long * 0.86, 0.86, lo=120, hi=5000, fout=0.01)), seconds, over)
    n = len(gale)
    unit = lambda y: y / np.sqrt(np.mean(y ** 2))
    save("race_tornado", 0.8 * unit(gale) + 0.75 * unit(howl) + 0.8 * unit(rumble(n, 32, 110, 3, 5)), -16)

    herd = loop(original("gallop", 0.5, 7.75, -16), 6, 1.2)
    wav = write_wav("race_hooves.wav", herd)
    print("race_hooves    %5.1f s  peak %.1f dB  %d kB" % (len(herd) / SR, 20 * np.log10(np.abs(herd).max()), os.path.getsize(to_ogg(wav)) // 1000))
    os.remove(wav)

    gap = np.zeros(int(GAP * SR))
    whole, at = [gap], len(gap)
    lines = ["--!strict", "-- Made by assets/audio/make_race_sounds.py; change it there. Where each sound of the chicken run is in",
             "-- race_effects.ogg, in seconds: { from, to }. The file's id is RaceEffects in Shared/Chase/SoundIds.luau.", "return {"]
    for name, (db, takes) in effects().items():
        places = []
        for x in takes:
            x = x if db is None else level(x, db)
            places.append("{ %.3f, %.3f }" % (at / SR, (at + len(x)) / SR + SPARE))
            whole += [x, gap]
            at += len(x) + len(gap)
        lines.append("\t%s = { %s }," % (name, ", ".join(places)))
    lines.append("} :: { [string]: { { number } } }")
    with open(LUA, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    wav = write_wav("race_effects.wav", np.concatenate(whole))
    print("race_effects   %5.1f s  %d kB" % (at / SR, os.path.getsize(to_ogg(wav)) // 1000))
    os.remove(wav)


if __name__ == "__main__":
    main()
