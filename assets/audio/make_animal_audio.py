"""The animals' voices: one file per species with all its sounds in it, cut from real recordings
(recordings/animals, listed in recordings/SOURCES.md), and where each one is in it for the game
(src/shared/Config/AnimalVoices.luau). Needs numpy and ffmpeg.

    python assets/audio/make_animal_audio.py [folder for separate listening copies]

To add a species: its recordings, a block in ANIMALS, a line in SoundIds.luau (id 0), run this,
then tools/upload_clips_and_sounds.ps1.

A take is (recording, from, to, pitch, options). pitch below 1 is lower and slower. "low" cuts
what is below that many Hz, "high" what is above, "clean" is how much hiss to take out (dB).
"""
import os
import subprocess
import sys

import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, fade, fft_filter, to_ogg, write_wav

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "src", "shared", "Config", "AnimalVoices.luau")
KINDS = ("idle", "run", "chase", "struggle", "eat", "drink")
GAP = 0.2  # seconds of silence between two takes, so that none is heard in the next
LOUD = {"idle": -17, "run": -21, "chase": -15, "struggle": -15, "eat": -22, "drink": -22}  # dB, of the loud part


def cut(name, start, end, pitch=1.0, low=150, high=None, clean=12):
    """That part of a recording. The hiss is measured over the whole recording, so it is cut last."""
    chain = "highpass=f=%d" % low + (",afftdn=nr=%d:nf=-40:tn=1" % clean if clean else "")
    chain += ",atrim=%.3f:%.3f,asetpts=N/SR/TB,aresample=%d,asetrate=%d,aresample=%d" % (start, end, SR, SR * pitch, SR)
    cmd = ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "recordings", "animals", name + ".mp3"),
           "-af", chain, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, "f4").astype(float)
    if high:
        x = fft_filter(x, hi=high)
    return fade(x, 0.006, min(0.06, len(x) / SR / 4))


def level(x, db):
    """As loud as the others of its kind, by its loud part; peaks above -1 dB are rounded off."""
    n = int(SR * 0.02)
    e = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
    x = x * 10 ** (db / 20) / np.sqrt(np.mean(e[e > e.max() * 0.35] ** 2))
    top = 10 ** (-1 / 20)
    soft = 0.6
    over = np.abs(x) > soft
    x[over] = np.sign(x[over]) * (soft + (top - soft) * np.tanh((np.abs(x[over]) - soft) / (top - soft)))
    return x


def lay(seconds, *parts):
    """(when, how loud, sound) on top of each other."""
    x = np.zeros(int(seconds * SR))
    for at, gain, y in parts:
        i = int(at * SR)
        y = y[: len(x) - i]
        x[i: i + len(y)] += gain * y / np.abs(y).max()
    return x


def feet(every, steps, pitch, seed, flaps=0.0, hop=False):
    """Feet in the grass, `every` seconds, with wing beats under them for the birds."""
    r = np.random.default_rng(seed)
    parts = []
    for i in range(steps):
        y = cut("grass%d" % r.integers(5), 0, 0.3, pitch * r.uniform(0.92, 1.08), low=120, clean=0)
        parts.append((i * every + r.uniform(0, every * 0.12), r.uniform(0.7, 1), y))
        if hop:  # the back feet land just after the front ones
            parts.append((i * every + 0.07, 0.6, cut("grass%d" % r.integers(5), 0, 0.3, pitch * 0.85, low=90, clean=0)))
    if flaps:
        length = every * steps
        at = r.uniform(0.1, 0.6)
        parts.append((0, flaps, cut("wings", at, min(at + length, 1.6), 1, low=200, clean=0)))
    return fade(lay(every * steps + 0.12, *parts), 0.004, 0.1)


def T(*a, **k):
    return lambda: cut(*a, **k)


ANIMALS = {
    "Frog": {
        "idle": [T("frog", 2.30, 2.93), T("frog", 4.10, 4.38), T("frog", 11.34, 12.10), T("frog", 18.43, 19.18), T("frog", 25.94, 26.36)],
        "run": [lambda: feet(0.42, 2, 0.85, 1, hop=True), lambda: feet(0.42, 2, 0.95, 2, hop=True), lambda: feet(0.45, 2, 0.8, 3, hop=True)],
        "chase": [T("frog", 6.88, 7.63, 1.25), T("frog", 12.69, 13.51, 1.3), T("frog", 25.94, 26.69, 1.35)],
        "struggle": [T("frog", 2.30, 3.36, 0.82), T("frog", 6.88, 7.63, 0.78), T("frog", 22.15, 23.0, 0.8)],
        "eat": [T("rabbit_eating", 24.0, 24.35, 0.7, high=3500), T("rabbit_eating", 30.2, 30.6, 0.7, high=3500)],
        "drink": [T("rabbit_drinking", 8.0, 8.7, 0.9), T("rabbit_drinking", 14.0, 14.7, 0.9)],
    },
    "Duck": {
        "idle": [T("duck_farm", 0.32, 1.24, low=300), T("duck_farm", 1.50, 2.54, low=300), T("duck_sea", 2.70, 3.74, low=500), T("duck_sea", 21.32, 22.36, low=500), T("duck_sea", 23.04, 23.32, low=500)],
        "run": [lambda: feet(0.15, 6, 1.35, 4, 0.35), lambda: feet(0.15, 6, 1.45, 5, 0.35), lambda: feet(0.14, 7, 1.3, 6, 0.5)],
        "chase": [T("duck_call", 2.56, 3.34, 1.08), T("duck_call", 3.32, 4.28, 1.08), T("duck_farm", 0.32, 1.24, 1.2, low=300)],
        "struggle": [T("duck_call", 4.26, 5.16), T("duck_call", 4.86, 5.80), T("duck_call", 4.26, 5.80, 1.1)],
        "eat": [T("duck_eating", 5.0, 5.6), T("duck_eating", 12.0, 12.6), T("duck_eating", 20.0, 20.6)],
        "drink": [T("rabbit_drinking", 8.0, 8.6, 1.2), T("rabbit_drinking", 20.0, 20.6, 1.2)],
    },
    "Chicken": {
        "idle": [T("hen", 1.26, 1.70), T("hen", 2.86, 3.22), T("hen", 4.72, 5.20), T("hen", 6.42, 7.82), T("hen", 14.28, 14.88), T("hen", 8.0, 9.3)],
        "run": [lambda: feet(0.14, 7, 1.5, 7, 0.4), lambda: feet(0.14, 7, 1.6, 8, 0.4), lambda: feet(0.13, 7, 1.5, 9, 0.6)],
        "chase": [T("hen_alarm", 0.30, 0.90, 1.08), T("hen_alarm", 4.50, 5.80, 1.08), T("hen_alarm", 15.10, 16.45, 1.08), T("hen_alarm", 19.82, 20.60, 1.08)],
        "struggle": [T("hen_alarm", 7.28, 8.05, 1.15), T("hen_alarm", 9.25, 9.97, 1.2), T("hen_alarm", 17.58, 18.33, 1.18)],
        "eat": [T("duck_eating", 5.0, 5.5, 1.2), T("duck_eating", 12.0, 12.5, 1.2), T("duck_eating", 16.0, 16.5, 1.2)],
        "drink": [T("rabbit_drinking", 8.0, 8.5, 1.3), T("rabbit_drinking", 20.0, 20.5, 1.3)],
    },
    "Rabbit": {
        "idle": [T("rabbit", 20.42, 21.36), T("rabbit", 22.58, 23.02), T("rabbit", 21.95, 22.72)],
        "run": [lambda: feet(0.27, 4, 1.1, 10, hop=True), lambda: feet(0.27, 4, 1.2, 11, hop=True), lambda: feet(0.25, 4, 1.15, 12, hop=True)],
        "chase": [T("rabbit", 22.58, 23.02, 1.5), T("rabbit", 21.95, 22.72, 1.45), T("rabbit", 20.42, 21.36, 1.4)],
        "struggle": [T("rabbit", 34.08, 34.82, 1.25), T("rabbit", 20.42, 21.12, 1.7), T("rabbit", 22.58, 23.02, 1.7)],
        "eat": [T("rabbit_eating", 12.6, 13.3), T("rabbit_eating", 14.6, 15.3), T("rabbit_eating", 30.0, 30.7)],
        "drink": [T("rabbit_drinking", 8.0, 8.9), T("rabbit_drinking", 14.0, 14.9), T("rabbit_drinking", 20.0, 20.9)],
    },
    "Turkey": {
        "idle": [T("turkey1", 0, 0.9), T("turkey2", 0, 0.94), T("turkey4", 0.08, 2.06), T("turkey5", 0, 0.67)],
        "run": [lambda: feet(0.2, 5, 0.95, 13, 0.5), lambda: feet(0.2, 5, 1.0, 14, 0.5), lambda: feet(0.19, 5, 0.9, 15, 0.7)],
        "chase": [T("turkey3", 0, 0.98, 1.12), T("turkey6", 0, 1.02, 1.12), T("turkey_field", 0.22, 1.2, 1.05)],
        "struggle": [T("turkey_field", 0.22, 1.2, 0.95), T("turkey3", 0, 0.98, 1.25), T("turkey1", 0, 0.9, 1.25)],
        "eat": [T("duck_eating", 5.0, 5.7, 0.85), T("duck_eating", 12.0, 12.7, 0.85), T("duck_eating", 20.0, 20.7, 0.85)],
        "drink": [T("rabbit_drinking", 8.0, 8.8), T("rabbit_drinking", 20.0, 20.8)],
    },
}


def main():
    separate = sys.argv[1] if len(sys.argv) > 1 else None
    lines = ["--!strict",
             "-- Made by assets/audio/make_animal_audio.py; change it there. Where each sound of an animal is",
             "-- in its file, in seconds: { from, to }. The files' ids are in Shared/Chase/SoundIds.luau, by species.",
             "return {"]
    for species, kinds in ANIMALS.items():
        gap = np.zeros(int(GAP * SR))
        whole, at = [gap], len(gap)
        lines.append("\t%s = {" % species)
        for kind in KINDS:
            places = []
            for i, make in enumerate(kinds[kind]):
                x = level(make(), LOUD[kind])
                places.append("{ %.3f, %.3f }" % (at / SR, (at + len(x)) / SR))
                whole += [x, gap]
                at += len(x) + len(gap)
                if separate:
                    os.makedirs(separate, exist_ok=True)
                    base.OUT, keep = separate, base.OUT
                    write_wav("%s_%s_%d.wav" % (species, kind, i + 1), x)
                    base.OUT = keep
            lines.append("\t\t%s = { %s }," % (kind, ", ".join(places)))
        lines.append("\t},")
        wav = write_wav("animal_%s.wav" % species.lower(), np.concatenate(whole))
        if to_ogg(wav):
            os.remove(wav)
        print("%-8s %.1f s" % (species, at / SR))
    lines.append("} :: { [string]: { [string]: { { number } } } }")
    with open(OUT, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
