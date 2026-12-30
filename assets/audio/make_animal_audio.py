"""The animals' voices: one file per species with all its sounds in it, cut from real recordings
(recordings/animals, listed in recordings/SOURCES.md), and where each one is in it for the game
(src/shared/Config/AnimalVoices.luau). Needs numpy and ffmpeg.

    python assets/audio/make_animal_audio.py Sheep Goat     only these; without names: those that have no file yet

An uploaded species is best left alone: even the same sounds come out as a slightly different file,
and the upload script would send it again.

To add a species: its recordings, a block in ANIMALS, a line in SoundIds.luau (id 0), run this,
then tools/upload_clips_and_sounds.ps1.

A take is (recording, from, to, pitch, options). pitch below 1 is lower and slower. "low" cuts
what is below that many Hz, "high" what is above, "clean" is how much hiss to take out (dB).
"to" is where the call itself is over; it then dies away over "tail" more seconds. The script
says so when a take is still loud there, which would sound cut off.
"""
import os
import re
import subprocess
import sys

import numpy as np

from make_standoff_audio import SR, fade, fft_filter, to_ogg, write_wav

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "src", "shared", "Config", "AnimalVoices.luau")
KINDS = ("idle", "run", "chase", "struggle", "eat", "drink")
GAP = 0.35  # seconds of silence between two takes, so that none is heard in the next
SPARE = 0.12  # of those, how much still belongs to the take: a player that starts late cuts nothing off
LOUD = {"idle": -17, "run": -30, "chase": -15, "struggle": -15, "eat": -22, "drink": -22}  # dB, of the loud part


def cut(name, start, end, pitch=1.0, low=150, high=None, clean=18, tail=0.22, air=4, bass=0):
    """That part of a recording. The hiss is measured over the whole recording, so it is cut last."""
    chain = "highpass=f=%d" % low + (",afftdn=nr=%d:nf=-40:tn=1" % clean if clean else "")
    if air:  # crisper: the high tones up, after the hiss is out
        chain += ",treble=g=%.1f:f=3200:w=0.7" % air
    if bass:
        chain += ",bass=g=%.1f:f=110:w=0.7" % bass
    chain += ",apad=pad_dur=1,atrim=%.3f:%.3f,asetpts=N/SR/TB,aresample=%d,asetrate=%d,aresample=%d" % (start, end + tail, SR, SR * pitch, SR)
    cmd = ["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "recordings", "animals", name + ".mp3"),
           "-af", chain, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, "f4").astype(float)
    if high:
        x = fft_filter(x, hi=high)
    n = int(tail / pitch * SR)
    if n:
        rms = lambda y: np.sqrt(np.mean(y ** 2)) + 1e-9
        loud = max(rms(x[k: k + 960]) for k in range(0, len(x) - 960, 480))
        left = 20 * np.log10(rms(x[-n:][n // 4: n // 2]) / loud)
        there = np.nonzero(np.abs(x) > 1e-7)[0][-1]  # where the recording itself is over, if that is sooner
        if there < len(x) - n // 2:
            left = max(left, 20 * np.log10(rms(x[max(0, there - 960): there]) / loud))
        if left > -13 and tail < 0.5:
            print("  %s %.2f-%.2f may sound cut off: still %.0f dB after its end" % (name, start, end, left))
        x = x.copy()
        x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    return fade(x, 0.005)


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


def rustle(r, seconds, pitch):
    """One small foot in dry grass: a moment of an animal's scurrying, without anything low in it."""
    at = r.uniform(6.35, 6.75) if r.random() < 0.5 else r.uniform(8.1, 9.4)
    y = cut("scurry", at, at + seconds, pitch, low=1400, high=6500, clean=0, tail=0)
    return y * np.interp(np.arange(len(y)) / len(y), [0, 0.12, 0.4, 1], [0, 1, 0.45, 0])


def feet(every, steps, seconds, pitch, seed, flaps=0.0, claws=0.0, hop=0.0):
    """Light feet, `every` seconds. Birds: `claws` ticking and `flaps` of the wings under them.
    `hop`: the back feet come down that much after the front ones."""
    r = np.random.default_rng(seed)
    parts = []
    for i in range(steps):
        at = 0.01 + i * every + r.uniform(0, every * 0.1)
        parts.append((at, r.uniform(0.6, 1), rustle(r, seconds, pitch * r.uniform(0.93, 1.07))))
        if hop:
            parts.append((at + hop, 0.55, rustle(r, seconds * 1.2, pitch * 0.9)))
        if claws:
            parts.append((at, claws, cut("pigeon_feet", 5.925, 5.985, pitch * r.uniform(0.9, 1.1), low=900, high=3500, clean=0, tail=0)))
    if flaps:
        at = r.uniform(0.1, 0.5)
        parts.append((0.01, flaps, fade(cut("wings", at, at + min(every * steps, 1.2), 1.1, low=500, high=4000, clean=0, tail=0), 0.05, 0.15)))
    return fade(lay(every * steps + 0.15, *parts), 0.004, 0.1)


def hooves(every, steps, pitch, seed, second=0.07):
    """Small hooves in tall grass, without the thump under them. They come in pairs, `second` apart."""
    r = np.random.default_rng(seed)
    parts = []
    for i in range(steps):
        at = 0.01 + i * every + r.uniform(0, every * 0.08)
        for late, loud in ((0, 1), (second, 0.7)):
            a, b = ((3.54, 3.63), (3.68, 3.78), (7.11, 7.20), (7.82, 7.91))[r.integers(4)]
            y = cut("hooves_grass", a, b, pitch * r.uniform(0.94, 1.06), low=350, high=4500, clean=0, tail=0)
            y = y * np.interp(np.arange(len(y)) / len(y), [0, 0.1, 0.45, 1], [0, 1, 0.5, 0])
            parts.append((at + late, loud * r.uniform(0.7, 1), y))
            parts.append((at + late, 0.35 * loud, rustle(r, 0.09, 0.9)))
    return fade(lay(every * steps + 0.15, *parts), 0.004, 0.1)


def row(gaps, *takes):
    """Calls one after another, each `gaps` seconds after the one before."""
    parts, at = [], 0
    for i, take in enumerate(takes):
        parts.append((at, 1 if i % 2 == 0 else 0.85, take()))
        at += gaps[i % len(gaps)]
    end = max(a + len(y) / SR for a, _, y in parts)
    return lay(end, *parts)


def T(*a, **k):
    return lambda: cut(*a, **k)


def M(*a, **k):
    """Eating and drinking go on and on in the recordings, so those fade out slowly."""
    return lambda: cut(*a, tail=0.5, **k)


def quiet(make, db=-9):
    """Breathing and the like: softer than the animal's calls. Above 0: louder, such as heavy hooves."""
    def made():
        return make()
    made.db = db
    return made


def deep(*a, **k):
    """Very deep calls: rounded off hard, so that their overtones can be heard on a phone too."""
    def made():
        x = cut(*a, **k)
        n = int(SR * 0.02)
        x = np.tanh(x * 2.5 / np.abs(x).max())
        return x * np.interp(np.arange(len(x)), [0, n, len(x) - 3 * n, len(x)], [0, 1, 1, 0])
    return made


# One close Pacific tree frog, the "ribbit" of films; and the cries of toads that are picked up.
def R(i, pitch=1.0):
    at = (13.20, 15.99, 18.23, 24.68, 28.28, 30.54)[i]
    return T("treefrog", at - 0.01, at + 0.2, pitch, low=1000, high=5200, clean=20, tail=0.15)


def C(i, pitch=1.0):
    at = (1.65, 3.77, 5.66, 8.98, 10.40)[i]
    return T("toad", at, at + 0.12, pitch, low=700, clean=20, tail=0.12)


ANIMALS = {
    "Frog": {
        "idle": [T("ribbits", 0.76, 1.33, low=80), T("ribbits", 3.94, 4.55, low=80), T("ribbits", 6.87, 7.45, low=80), R(0), lambda: row([0.42], R(1), R(2))],
        "run": [lambda: feet(0.5, 2, 0.10, 0.85, 1, hop=0.05), lambda: feet(0.5, 2, 0.09, 0.95, 2, hop=0.05), lambda: feet(0.48, 2, 0.11, 0.8, 3, hop=0.05)],
        "chase": [lambda: row([0.27], R(0, 1.12), R(1, 1.12), R(2, 1.15)), lambda: row([0.25], R(3, 1.15), R(4, 1.18)), lambda: row([0.24, 0.3], R(5, 1.15), R(2, 1.12), R(0, 1.18), R(4, 1.15))],
        "struggle": [lambda: row([0.2, 0.26], C(1), C(2), C(3)), lambda: row([0.18], C(4, 1.05), C(1, 1.08)), lambda: row([0.21, 0.17], C(2), C(4), C(0), C(1, 1.06))],
        "eat": [M("rabbit_eating", 24.0, 24.35, 0.7, high=3500), M("rabbit_eating", 30.2, 30.6, 0.7, high=3500)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 0.9), M("rabbit_drinking", 14.0, 14.6, 0.9)],
    },
    "Duck": {
        "idle": [T("duck_farm", 0.32, 1.22, low=300), T("duck_farm", 1.50, 1.84, low=300), T("duck_farm", 2.22, 2.54, low=300), T("duck_sea", 2.70, 3.02, low=500), T("duck_sea", 21.32, 21.55, low=500), T("duck_sea", 23.04, 23.30, low=500)],
        "run": [lambda: feet(0.15, 6, 0.06, 0.9, 4, 0.12, 0.25), lambda: feet(0.15, 6, 0.06, 1.0, 5, 0.12, 0.25), lambda: feet(0.14, 7, 0.06, 0.95, 6, 0.3, 0.2)],
        "chase": [T("mallard", 10.38, 11.23, low=500), T("mallard", 9.34, 10.63, low=500), T("mallard", 12.65, 13.50, 1.05, low=500), T("mallard", 8.34, 9.08, 1.05, low=500)],
        "struggle": [T("mallard", 10.94, 11.23, 1.1, low=500), T("mallard", 10.94, 11.75, 1.1, low=500), T("mallard", 9.87, 10.63, 1.15, low=500)],
        "eat": [M("duck_eating", 5.0, 5.5), M("duck_eating", 12.0, 12.5), M("duck_eating", 20.0, 20.5)],
        "drink": [M("rabbit_drinking", 8.0, 8.5, 1.2), M("rabbit_drinking", 20.0, 20.5, 1.2)],
    },
    "Chicken": {
        "idle": [T("hen", 1.26, 1.70), T("hen", 2.86, 3.22), T("hen", 4.72, 5.20), T("hen", 6.42, 7.83), T("hen", 8.0, 9.3)],
        "run": [lambda: feet(0.13, 7, 0.05, 1.1, 7, 0.12, 0.3), lambda: feet(0.13, 7, 0.05, 1.2, 8, 0.12, 0.3), lambda: feet(0.12, 8, 0.05, 1.15, 9, 0.35, 0.25)],
        "chase": [T("hen_alarm", 0.28, 0.88, 1.05), T("hen_alarm", 4.48, 5.79, 1.05), T("hen_alarm", 15.08, 16.45, 1.05), T("hen_squawk", 7.78, 8.55, 1.05, tail=0.45)],
        "struggle": [T("hen_alarm", 7.27, 8.05, 1.12), T("hen_alarm", 9.24, 9.97, 1.15), T("hen_squawk", 2.80, 3.32, 1.15, tail=0.4), T("hen_alarm", 17.57, 18.33, 1.15)],
        "eat": [M("duck_eating", 5.0, 5.4, 1.2), M("duck_eating", 12.0, 12.4, 1.2), M("duck_eating", 16.0, 16.4, 1.2)],
        "drink": [M("rabbit_drinking", 8.0, 8.4, 1.3), M("rabbit_drinking", 20.0, 20.4, 1.3)],
    },
    "Rabbit": {
        "idle": [T("rabbit", 20.42, 21.35), T("rabbit", 22.58, 23.01), T("rabbit", 22.12, 22.72)],
        "run": [lambda: feet(0.3, 3, 0.08, 0.95, 10, hop=0.07), lambda: feet(0.3, 3, 0.08, 1.05, 11, hop=0.07), lambda: feet(0.28, 4, 0.07, 1.0, 12, hop=0.06)],
        "chase": [T("rabbit", 22.58, 23.01, 1.35), T("rabbit", 22.12, 22.72, 1.3), T("rabbit", 20.42, 21.35, 1.3)],
        "struggle": [T("rabbit", 34.08, 34.82, 1.2), T("rabbit", 20.42, 21.35, 1.5), T("rabbit", 22.58, 23.01, 1.5)],
        "eat": [M("rabbit_eating", 12.6, 13.2), M("rabbit_eating", 14.6, 15.2), M("rabbit_eating", 30.0, 30.6)],
        "drink": [M("rabbit_drinking", 8.0, 8.8), M("rabbit_drinking", 14.0, 14.8), M("rabbit_drinking", 20.0, 20.8)],
    },
    "Turkey": {
        "idle": [T("turkey1", 0, 0.78), T("turkey2", 0, 0.86, tail=0.15), T("turkey4", 0.08, 1.99, tail=0.15), T("turkey5", 0, 0.58, tail=0.15)],
        "run": [lambda: feet(0.19, 5, 0.08, 0.8, 13, 0.15, 0.2), lambda: feet(0.19, 5, 0.08, 0.88, 14, 0.15, 0.2), lambda: feet(0.18, 6, 0.08, 0.8, 15, 0.4, 0.2)],
        "chase": [T("turkey3", 0, 0.86, 1.12, tail=0.15), T("turkey6", 0, 0.96, 1.12, tail=0.15), T("turkey_field", 0.14, 1.04, 1.05)],
        "struggle": [T("turkey_field", 0.14, 1.04, 0.95), T("turkey3", 0, 0.86, 1.22, tail=0.15), T("turkey1", 0, 0.78, 1.22)],
        "eat": [M("duck_eating", 5.0, 5.6, 0.85), M("duck_eating", 12.0, 12.6, 0.85), M("duck_eating", 20.0, 20.6, 0.85)],
        "drink": [M("rabbit_drinking", 8.0, 8.7), M("rabbit_drinking", 20.0, 20.7)],
    },
    # Zone 2
    "Sheep": {
        "idle": [T("sheep_bleat", 22.98, 24.01, 0.93), T("sheep_shetland", 2.58, 3.34), T("sheep_norway", 0.02, 1.72, tail=0.1), T("sheep_dairy", 0.02, 1.20, tail=0.12)],
        "run": [lambda: hooves(0.27, 4, 1.35, 21), lambda: hooves(0.27, 4, 1.45, 22), lambda: hooves(0.25, 4, 1.4, 23)],
        "chase": [T("sheep_bleat", 6.72, 7.72), T("sheep_bleat", 22.98, 24.01), T("sheep_shetland", 0.22, 1.66, 1.08), T("sheep_dairy", 0.02, 1.20, 1.12, tail=0.12)],
        "struggle": [T("sheep_shetland", 2.58, 3.34, 1.15), T("sheep_bleat", 6.72, 7.72, 1.12)],
        "eat": [M("rabbit_eating", 12.6, 13.2, 0.8), M("rabbit_eating", 14.6, 15.2, 0.8), M("rabbit_eating", 30.0, 30.6, 0.8)],
        "drink": [M("rabbit_drinking", 8.0, 8.7, 0.8), M("rabbit_drinking", 20.0, 20.7, 0.8)],
    },
    "Goat": {
        "idle": [T("goat1", 0.09, 0.67), T("goat_buck", 0.12, 0.84, tail=0.15), T("goat_mini", 0.48, 0.93), T("goat_kid", 0.33, 0.75), T("goat_kid", 3.32, 3.63)],
        "run": [lambda: hooves(0.25, 4, 1.5, 24, 0.06), lambda: hooves(0.25, 4, 1.6, 25, 0.06), lambda: hooves(0.23, 5, 1.55, 26, 0.06)],
        "chase": [T("goat_kid", 1.44, 2.10), T("goat_buck", 0.12, 0.84, 1.1, tail=0.15), T("goat1", 0.09, 0.67, 1.12), T("goat_kid", 4.95, 5.39, 1.08)],
        "struggle": [T("goat_kid", 4.95, 5.39), T("goat_kid", 6.17, 6.70), T("goat1", 0.09, 0.67, 1.25)],
        "eat": [M("rabbit_eating", 14.6, 15.1, 0.88), M("rabbit_eating", 30.0, 30.5, 0.88), M("rabbit_eating", 12.6, 13.1, 0.88)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 0.88), M("rabbit_drinking", 14.0, 14.6, 0.88)],
    },
    "Pig": {
        "idle": [T("pig1", 0.07, 0.78, low=90), T("pig2", 0.05, 0.66, low=90), T("pig3", 0.05, 0.27, low=90, tail=0.1), T("pig_angry", 3.39, 3.73, low=90), T("pig_angry", 4.82, 5.25, low=90)],
        "run": [lambda: hooves(0.24, 4, 1.25, 27), lambda: hooves(0.24, 4, 1.35, 28), lambda: hooves(0.22, 5, 1.3, 29)],
        "chase": [T("pig_fair", 11.18, 12.20, tail=0.15), T("piglet", 0.01, 1.28, tail=0.15), T("pig_angry", 1.58, 1.97, low=90), T("pigs_bad_time", 2.84, 3.60)],
        "struggle": [T("pig_fair", 17.77, 18.42), T("pig_angry", 2.31, 3.18, low=90), T("pig_fair", 0.13, 2.35)],
        "eat": [M("pig_squeal", 0.92, 1.15, low=90), M("pig_squeal", 2.05, 2.3, low=90), M("rabbit_eating", 12.6, 13.2, 0.7)],
        "drink": [M("rabbit_drinking", 8.0, 8.7, 0.72), M("rabbit_drinking", 20.0, 20.7, 0.72)],
    },
    "Llama": {
        "idle": [T("alpaca_moan", 0.02, 0.42, tail=0.13), T("alpaca_moan", 0.02, 0.42, 0.86, tail=0.13), T("camel", 1.70, 3.56, 1.35, low=200, clean=20), T("camel", 10.70, 11.26, 1.35, low=200, clean=20, tail=0.35)],
        "run": [lambda: hooves(0.32, 3, 1.1, 30, 0.09), lambda: hooves(0.32, 3, 1.18, 31, 0.09), lambda: hooves(0.3, 4, 1.12, 32, 0.09)],
        "chase": [T("alpaca_farm", 1.61, 2.47, low=250, clean=20), T("alpaca_farm", 4.28, 4.57, low=250, clean=20), T("alpaca_farm", 13.68, 14.12, low=250, clean=20)],
        "struggle": [T("alpaca_farm", 5.44, 5.90, low=250, clean=20), T("alpaca_farm", 1.61, 2.47, 1.12, low=250, clean=20), T("alpaca_farm", 0.24, 0.50, 1.15, low=250, clean=20)],
        "eat": [M("rabbit_eating", 12.6, 13.2, 0.7), M("rabbit_eating", 30.0, 30.6, 0.7), M("rabbit_eating", 14.6, 15.2, 0.72)],
        "drink": [M("rabbit_drinking", 8.0, 8.7, 0.72), M("rabbit_drinking", 14.0, 14.7, 0.72)],
    },
    "Donkey": {
        "idle": [T("donkey1", 0.10, 1.42), quiet(T("donkey_breath", 2.55, 3.10, low=400)), quiet(T("donkey_breath", 6.52, 7.88, low=400)), T("donkey4", 0.52, 1.46, tail=0.12), T("donkey1", 5.52, 7.22)],
        "run": [lambda: hooves(0.33, 3, 0.95, 33, 0.09), lambda: hooves(0.33, 3, 1.02, 34, 0.09), lambda: hooves(0.3, 4, 0.98, 35, 0.09)],
        "chase": [T("donkey2", 0.33, 1.45, tail=0.1), T("donkey2", 4.15, 5.00, tail=0.1), T("donkey2", 5.60, 6.30, tail=0.1), T("donkey3", 3.38, 4.27, tail=0.1)],
        "struggle": [T("donkey3", 3.98, 4.84, tail=0.12), T("donkey3", 2.20, 2.78, tail=0.2), T("donkey_meadow", 0.74, 1.50, tail=0.1)],
        "eat": [M("rabbit_eating", 12.6, 13.2, 0.62), M("rabbit_eating", 14.6, 15.2, 0.62), M("rabbit_eating", 30.0, 30.6, 0.62)],
        "drink": [M("rabbit_drinking", 8.0, 8.8, 0.65), M("rabbit_drinking", 20.0, 20.8, 0.65)],
    },
    "Emu": {
        "idle": [T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), lambda: row([0.62], T("emu", 0.06, 0.38, 0.95, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 0.9, low=60, clean=24, tail=0.05))],
        "run": [lambda: hooves(0.24, 4, 1.2, 36, 0.12), lambda: hooves(0.24, 4, 1.3, 37, 0.12), lambda: hooves(0.22, 5, 1.25, 38, 0.11)],
        "chase": [lambda: row([0.42], T("emu", 0.06, 0.38, 1.1, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.15, low=60, clean=24, tail=0.05)), T("emu", 0.06, 0.38, 1.1, low=60, clean=24, tail=0.05)],
        "struggle": [lambda: row([0.36], T("emu", 0.06, 0.38, 1.12, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.2, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.15, low=60, clean=24, tail=0.05)), T("emu", 0.06, 0.38, 1.18, low=60, clean=24, tail=0.05)],
        "eat": [M("rabbit_eating", 14.6, 15.1, 0.8), M("rabbit_eating", 30.0, 30.5, 0.8), M("rabbit_eating", 12.6, 13.1, 0.8)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 0.8), M("rabbit_drinking", 14.0, 14.6, 0.8)],
    },
    "Cow": {
        "idle": [T("cow_france", 0.22, 2.30, low=80), T("../cow_moos", 0.75, 1.92, low=80, tail=0.36), T("../cow_moos", 3.60, 4.78, low=80, tail=0.36), T("../cow_moos", 6.10, 7.48, low=80, tail=0.36), T("cow_field", 3.30, 4.86, low=120)],
        "run": [quiet(T("bull_running", 0.95, 2.14, 1.05, low=70, tail=0.05), 4), quiet(T("bull_running", 2.17, 3.34, 1.05, low=70, tail=0.05), 4), quiet(T("bull_running", 3.36, 4.55, 1.05, low=70, tail=0.05), 4)],
        "chase": [T("cow_calf", 0.50, 2.28, low=90), T("cow_close", 0.90, 2.74, 1.05, low=90), T("cow_field", 7.15, 9.26, 1.05, low=120), T("cow_calf", 3.16, 4.36, low=90)],
        "struggle": [T("cow_calf", 4.56, 5.19, low=90), T("cow_close", 1.30, 2.74, 1.1, low=90), T("../cow_moos", 10.00, 11.02, 1.14, low=90, tail=0.36)],
        "eat": [M("cow_eating", 3.6, 4.5), M("cow_eating", 8.2, 9.1), M("cow_eating", 12.3, 13.2)],
        "drink": [M("rabbit_drinking", 8.0, 8.8, 0.62), M("rabbit_drinking", 20.0, 20.8, 0.62)],
    },
    "Horse": {
        "idle": [T("horse_whinny1", 10.77, 12.38), quiet(T("horse_eating", 0.10, 0.78, low=80), -6), quiet(T("horse_snort2", 4.34, 4.78), -6), quiet(T("horse_eating", 28.68, 29.50, low=80), -6), T("horse_whinny3", 0.40, 1.48)],
        "run": [quiet(T("horse_gallop", 0.60, 1.57, low=60, tail=0.05), 6), quiet(T("horse_gallop", 1.10, 2.04, low=60, tail=0.05), 6), quiet(T("horse_gallop", 0.60, 2.04, low=60, tail=0.05), 6)],
        "chase": [T("horse_whinny2", 0.11, 1.82, tail=0.12), T("horse_whinny4", 1.34, 3.17), T("pony_neigh", 0.24, 1.16, 0.88), T("horse_whinny3", 0.40, 1.48, 1.1)],
        "struggle": [T("horse_agitated", 7.03, 7.72), T("horse_scared", 0.72, 1.88), T("horse_snort2", 6.18, 6.78), T("horse_scared", 6.38, 7.18)],
        "eat": [M("horse_eating", 13.2, 14.1), M("horse_eating", 18.9, 19.8), M("horse_eating", 21.3, 22.2)],
        "drink": [M("rabbit_drinking", 8.0, 8.8, 0.65), M("rabbit_drinking", 14.0, 14.8, 0.65)],
    },
    "Ostrich": {
        "idle": [quiet(T("hen", 6.42, 7.83, 0.62, low=80), -4), deep("rhea", 0.01, 1.12, low=50, tail=0.05), deep("rhea", 0.01, 1.12, 1.18, low=50, tail=0.05), quiet(T("hen", 1.26, 1.70, 0.62, low=80), -4)],
        "run": [lambda: hooves(0.28, 4, 1.05, 45, 0.14), lambda: hooves(0.28, 4, 1.13, 46, 0.14), lambda: hooves(0.26, 4, 1.08, 47, 0.13)],
        "chase": [T("goose_hiss2", 0.40, 1.42, 0.78, low=250, clean=0, tail=0.1, air=0), deep("rhea", 0.01, 1.12, 1.4, low=50, tail=0.05), T("ostrich", 0.04, 0.40, tail=0.04)],
        "struggle": [T("goose_hiss1", 0.05, 0.76, 0.75, low=250, clean=0, tail=0.06, air=0), lambda: row([0.45], T("ostrich", 0.04, 0.40, 1.05, tail=0.04), T("ostrich", 0.04, 0.40, 0.95, tail=0.04))],
        "eat": [M("rabbit_eating", 30.0, 30.5, 0.72), M("rabbit_eating", 14.6, 15.1, 0.72), M("rabbit_eating", 12.6, 13.1, 0.72)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 0.72), M("rabbit_drinking", 20.0, 20.6, 0.72)],
    },
    "Buffalo": {
        "idle": [quiet(T("buffalo_water", 0.99, 1.25, 0.85, low=80), -4), T("buffalo_milking", 0.74, 1.98, 0.82, low=80), quiet(T("buffalo_water", 0.24, 0.62, low=80), -4), T("bison", 20.45, 21.85, low=60), T("bison", 23.05, 24.75, low=60)],
        "run": [quiet(T("bull_running", 0.95, 2.14, 0.8, low=35, tail=0.05, bass=10), 9), quiet(T("bull_running", 2.17, 3.34, 0.8, low=35, tail=0.05, bass=10), 9), quiet(T("bull_running", 3.36, 4.55, 0.8, low=35, tail=0.05, bass=10), 9)],
        "chase": [T("bison", 6.10, 7.35, low=60), T("buffalo_milking", 0.74, 1.98, 0.95, low=80), T("bison", 9.62, 10.80, low=60), T("bison", 26.15, 27.95, 1.05, low=60)],
        "struggle": [T("bison", 9.62, 10.80, 1.12, low=60), T("bison", 6.10, 7.35, 1.12, low=60), T("buffalo_water", 0.24, 0.62, 0.9, low=80)],
        "eat": [M("cow_eating", 3.6, 4.5, 0.85), M("cow_eating", 8.2, 9.1, 0.85), M("cow_eating", 12.3, 13.2, 0.85)],
        "drink": [M("rabbit_drinking", 8.0, 8.8, 0.58), M("rabbit_drinking", 20.0, 20.8, 0.58)],
    },
    "TreeFrog": {
        "idle": [T("treefrog_backyard", 1.90, 2.20, low=1000, clean=20, tail=0.15), T("treefrog_highland", 2.17, 2.70, low=1200, clean=20, tail=0.15), T("treefrog_backyard", 4.38, 5.22, low=1000, clean=20, tail=0.15), T("treefrog_highland", 14.41, 15.03, low=1200, clean=20, tail=0.15), T("treefrog_trill", 1.55, 3.54, low=900, clean=20, tail=0.15)],
        "run": [lambda: feet(0.5, 2, 0.08, 1.1, 51, hop=0.04), lambda: feet(0.5, 2, 0.08, 1.2, 52, hop=0.04), lambda: feet(0.46, 2, 0.08, 1.15, 53, hop=0.04)],
        "chase": [T("treefrog_highland", 27.70, 28.46, 1.12, low=1200, clean=20, tail=0.15), lambda: row([0.42], T("treefrog_backyard", 3.11, 3.40, 1.15, low=1000, clean=20, tail=0.12), T("treefrog_backyard", 3.73, 4.01, 1.18, low=1000, clean=20, tail=0.12)), T("treefrog_highland", 10.88, 11.51, 1.18, low=1200, clean=20, tail=0.15)],
        "struggle": [T("treefrog_highland", 2.17, 2.70, 1.3, low=1200, clean=20, tail=0.15), lambda: row([0.3], T("treefrog_backyard", 5.56, 5.85, 1.3, low=1000, clean=20, tail=0.1), T("treefrog_backyard", 6.18, 6.47, 1.35, low=1000, clean=20, tail=0.1), T("treefrog_backyard", 1.90, 2.20, 1.32, low=1000, clean=20, tail=0.1)), T("treefrog_highland", 14.41, 15.03, 1.3, low=1200, clean=20, tail=0.15)],
        "eat": [M("rabbit_eating", 24.0, 24.35, 0.85, high=4000), M("rabbit_eating", 30.2, 30.6, 0.85, high=4000)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 1.05), M("rabbit_drinking", 14.0, 14.6, 1.05)],
    },
    "Toucan": {
        "idle": [T("toucan_keelbill", 0.15, 0.38, low=400), lambda: row([0.55], T("toucan_keelbill", 0.76, 0.99, low=400), T("toucan_keelbill", 1.38, 1.60, low=400)), T("toucan_close", 2.77, 3.52, low=600), T("toucan_chestnut", 5.22, 6.10, low=700), T("toucan_close", 5.64, 5.88, low=600), T("toucan_close", 17.0, 18.33, low=600)],
        "run": [lambda: feet(0.16, 6, 0.06, 1.0, 54, 0.3, 0.25), lambda: feet(0.16, 6, 0.06, 1.1, 55, 0.3, 0.25), lambda: feet(0.15, 7, 0.06, 1.05, 56, 0.4, 0.2)],
        "chase": [T("toucan_close", 8.73, 11.18, 1.05, low=600), T("toucan_close", 13.9, 15.65, 1.08, low=600), T("toucan_close", 0.4, 1.72, 1.1, low=600), lambda: row([0.4], T("toucan_chestnut", 12.84, 13.07, 1.08, low=700), T("toucan_chestnut", 8.46, 8.68, 1.1, low=700), T("toucan_chestnut", 12.84, 13.07, 1.12, low=700))],
        "struggle": [lambda: row([0.3], T("toucan_keelbill", 0.15, 0.38, 1.15, low=400), T("toucan_keelbill", 0.76, 0.99, 1.2, low=400), T("toucan_keelbill", 1.38, 1.60, 1.15, low=400)), T("toucan_close", 26.3, 27.65, 1.2, low=600), T("toucan_close", 19.92, 20.66, 1.18, low=600)],
        "eat": [M("rabbit_eating", 14.6, 15.1, 0.95), M("rabbit_eating", 30.0, 30.5, 0.95), M("rabbit_eating", 12.6, 13.1, 0.95)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 1.0), M("rabbit_drinking", 14.0, 14.6, 1.0)],
    },
    # The one koala that needs no credit is far away and in wind, so a bison, higher, stands in for the loud bellows.
    "Koala": {
        "idle": [T("koala", 0.40, 2.75, low=850, high=3500, clean=24), T("koala", 3.80, 6.45, low=850, high=3500, clean=24), T("bison", 20.45, 21.85, 1.3, low=100), T("bison", 23.05, 24.75, 1.3, low=100)],
        "run": [lambda: feet(0.3, 3, 0.09, 0.8, 57, claws=0.1), lambda: feet(0.3, 3, 0.09, 0.87, 58, claws=0.1), lambda: feet(0.27, 4, 0.09, 0.83, 59, claws=0.1)],
        "chase": [T("bison", 6.10, 7.35, 1.4, low=120), T("bison", 9.62, 10.80, 1.4, low=120), T("bison", 26.15, 27.95, 1.4, low=120)],
        "struggle": [T("bison", 9.62, 10.80, 1.5, low=120), T("bison", 6.10, 7.35, 1.5, low=120)],
        "eat": [M("rabbit_eating", 12.6, 13.2, 0.85), M("rabbit_eating", 14.6, 15.2, 0.85), M("rabbit_eating", 30.0, 30.6, 0.85)],
        "drink": [M("rabbit_drinking", 8.0, 8.7, 0.85), M("rabbit_drinking", 20.0, 20.7, 0.85)],
    },
    # No free recording of a sloth was found: a goat kid's cry, higher, and slow leaves stand in.
    "Sloth": {
        "idle": [lambda: feet(0.75, 2, 0.16, 0.7, 60), quiet(T("goat_kid", 0.33, 0.75, 1.5, low=700, high=4500), -7), lambda: feet(0.9, 2, 0.18, 0.65, 61)],
        "run": [lambda: feet(0.55, 2, 0.12, 0.7, 62), lambda: feet(0.55, 2, 0.12, 0.76, 63), lambda: feet(0.5, 2, 0.12, 0.73, 64)],
        "chase": [T("goat_kid", 1.44, 2.10, 1.45, low=700, high=5000), T("goat_kid", 0.33, 0.75, 1.55, low=700, high=5000)],
        "struggle": [T("goat_kid", 6.17, 6.70, 1.5, low=700, high=5000), T("goat_kid", 1.44, 2.10, 1.6, low=700, high=5000)],
        "eat": [M("rabbit_eating", 12.6, 13.2, 0.75), M("rabbit_eating", 14.6, 15.2, 0.75), M("rabbit_eating", 30.0, 30.6, 0.75)],
        "drink": [M("rabbit_drinking", 8.0, 8.7, 0.8), M("rabbit_drinking", 20.0, 20.7, 0.8)],
    },
    # Only the moments where one lemur calls alone.
    "Lemur": {
        "idle": [T("lemur_group", 1.10, 1.58, low=300, tail=0.12), T("lemur_group", 2.36, 2.95, low=300, tail=0.2), T("lemur_group", 5.30, 6.10, low=300, tail=0.3), T("lemur_group", 6.80, 7.30, low=300, tail=0.15)],
        "run": [lambda: feet(0.18, 5, 0.07, 1.0, 65, hop=0.05), lambda: feet(0.18, 5, 0.07, 1.08, 66, hop=0.05), lambda: feet(0.17, 6, 0.07, 1.04, 67, hop=0.05)],
        "chase": [T("lemur_group", 5.30, 6.10, 1.08, low=300, tail=0.3), T("lemur_group", 6.80, 7.30, 1.1, low=300, tail=0.15), T("lemur_group", 2.36, 2.95, 1.12, low=300, tail=0.2)],
        "struggle": [T("lemur_group", 6.80, 7.30, 1.2, low=300, tail=0.15), T("lemur_group", 2.36, 2.95, 1.2, low=300, tail=0.2), T("lemur_group", 1.10, 1.58, 1.2, low=300, tail=0.12)],
        "eat": [M("rabbit_eating", 14.6, 15.1, 0.92), M("rabbit_eating", 12.6, 13.1, 0.92), M("rabbit_eating", 30.0, 30.5, 0.92)],
        "drink": [M("rabbit_drinking", 8.0, 8.6, 0.95), M("rabbit_drinking", 14.0, 14.6, 0.95)],
    },
}


def main():
    have = {}
    if os.path.exists(OUT):
        have = {m[2]: m[1] for m in re.finditer(r"^(\t(\w+) = \{\n.*?^\t\},)$", open(OUT).read(), re.S | re.M)}
    make_these = sys.argv[1:] or [s for s in ANIMALS if s not in have]
    lines = ["--!strict",
             "-- Made by assets/audio/make_animal_audio.py; change it there. Where each sound of an animal is",
             "-- in its file, in seconds: { from, to }. The files' ids are in Shared/Chase/SoundIds.luau, by species.",
             "return {"]
    for species, kinds in ANIMALS.items():
        if species not in make_these:
            if species in have:
                lines.append(have[species])
            continue
        gap = np.zeros(int(GAP * SR))
        whole, at = [gap], len(gap)
        lines.append("\t%s = {" % species)
        for kind in KINDS:
            places = []
            for make in kinds[kind]:
                x = level(make(), LOUD[kind] + getattr(make, "db", 0))
                places.append("{ %.3f, %.3f }" % (at / SR, (at + len(x)) / SR + SPARE))
                whole += [x, gap]
                at += len(x) + len(gap)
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
