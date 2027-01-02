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

store(...) takes are Pro Sound Effects recordings of the real animal in Roblox's store.
Takes from "eleven/" are not the real animal: they were made with ElevenLabs (see SOURCES.md).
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
# While a raw() take is made: no filters, no hiss taken out, nothing made crisper.
untouched = False
LOUD = {"idle": -17, "run": -30, "chase": -15, "struggle": -15, "eat": -22, "drink": -22}  # dB, of the loud part


def cut(name, start, end, pitch=1.0, low=150, high=None, clean=18, tail=0.22, air=4, bass=0):
    """That part of a recording. The hiss is measured over the whole recording, so it is cut last."""
    if untouched:
        high, clean, air, bass = None, 0, 0, 0
    chain = "anull" if untouched else "highpass=f=%d" % low + (",afftdn=nr=%d:nf=-40:tn=1" % clean if clean else "")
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
    if untouched:  # turned down where its peaks would not fit
        return x * min(1, top / np.abs(x).max())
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


def store(sound, start, end, volume):
    """A recording from Roblox's own store, by its id there: free to use, but it can't be downloaded,
    so it isn't in the animal's file. The game plays that part of it straight from the store, and
    fades its end. volume makes it as loud as the others of its kind, by what
    tools/measure_store_sounds.luau measured in Studio."""
    return (sound, start, end, volume)


def steps(x):
    """When each step in a running take begins, in seconds: where it gets much louder at once."""
    hop = SR // 200
    e = 20 * np.log10(np.sqrt(np.convolve(x ** 2, np.ones(2 * hop) / (2 * hop), "same")[::hop]) + 1e-6)
    top, found = np.percentile(e, 97), []
    for i in range(2, len(e) - 3):
        if e[i + 2] - e[max(0, i - 4): i + 1].min() > 9 and e[i: i + 8].max() > top - 16:
            if not found or i * hop / SR - found[-1] > 0.07:
                found.append(i * hop / SR)
    return found


def loop(x):
    """A running take cut from just before its first step to just before a later one, so that it goes
    round without a break in the rhythm. The game loops it, faster or slower with the animal."""
    at = steps(x)
    if len(at) < 3:
        return x
    gaps = np.diff(at)
    late = [i for i in range(2, len(at)) if at[i] - at[0] >= 0.6 * (at[-1] - at[0])]
    last = min(late, key=lambda i: abs(gaps[i - 1] - np.median(gaps)) - 0.05 * at[i])
    early = 0.02
    return fade(x[max(0, int((at[0] - early) * SR)): int((at[last] - early) * SR)], 0.006, 0.006)


def raw(make):
    """As it was recorded: only cut to length, at its pitch and as loud as the others. Alex picked
    for each sound by ear whether it is this or the cleaned one."""
    def made():
        return make()
    made.db = getattr(make, "db", 0)
    made.untouched = True
    return made


def deep(*a, **k):
    """Very deep calls: rounded off hard, so that their overtones can be heard on a phone too."""
    def made():
        x = cut(*a, **k)
        n = int(SR * 0.02)
        if untouched:
            return x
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
        "idle": [T("ribbits", 0.76, 1.33, low=80), raw(T("ribbits", 3.94, 4.55, low=80)), raw(T("ribbits", 6.87, 7.45, low=80)), R(0), lambda: row([0.42], R(1), R(2))],
        "run": [quiet(T("eleven/frog_run_t7PnBv", 0.09, 1.48, low=150, clean=8, tail=0.12, air=2), 2)],
        "chase": [lambda: row([0.27], R(0, 1.12), R(1, 1.12), R(2, 1.15)), lambda: row([0.25], R(3, 1.15), R(4, 1.18)), lambda: row([0.24, 0.3], R(5, 1.15), R(2, 1.12), R(0, 1.18), R(4, 1.15))],
        "struggle": [lambda: row([0.2], R(1, 1.25), R(3, 1.3)), lambda: row([0.18], R(4, 1.3), R(0, 1.28), R(2, 1.32)), raw(T("ribbits", 3.94, 4.55, 1.35, low=80))],
        "eat": [T("eleven/frog_eat_Vs7FfQ", 0.05, 0.17, low=150, clean=8, tail=0.4, air=2), T("eleven/frog_eat_YkiuTi", 0.07, 0.21, low=150, clean=8, tail=0.4, air=2)],
        "drink": [raw(T("eleven/frog_drink_sU68HH", 0.11, 0.55, low=150, clean=8, tail=0.4, air=2)), raw(T("eleven/frog_drink_r71k9w", 0.07, 0.63, low=150, clean=8, tail=0.4, air=2)), raw(T("eleven/frog_drink_AQ2DjI", 0.09, 0.67, low=150, clean=8, tail=0.4, air=2))],
    },
    "Duck": {
        "idle": [T("duck_sweden", 5.05, 6.05, low=300), raw(T("duck_farm", 5.84, 6.1, low=300)), T("duck_female", 2.55, 5.78, low=300), T("duck_sweden", 3.77, 4.05, low=300), T("mallard", 13.8, 14.32, low=500)],
        "run": [raw(quiet(T("eleven/duck_run_FQasWR", 0.15, 1.32, low=200, clean=8, tail=0.12, air=2), 2)), raw(quiet(T("eleven/duck_run_SDowSh", 0.11, 1.58, low=200, clean=8, tail=0.12, air=2), 2))],
        "chase": [T("mallard", 10.38, 11.23, low=500), T("mallard", 9.34, 10.72, low=500), T("mallard", 12.65, 13.50, 1.05, low=500), T("mallard", 8.34, 9.23, 1.05, low=500)],
        "struggle": [T("mallard", 12.65, 13.5, 1.12, low=500), T("mallard", 10.94, 11.80, 1.1, low=500), T("mallard", 9.87, 10.71, 1.12, low=500)],
        "eat": [M("duck_eating", 5.0, 5.5), M("duck_eating", 12.0, 12.5), M("duck_eating", 20.0, 20.5)],
        "drink": [T("eleven/duck_drink_bsk87l", 0.01, 1.94, low=200, clean=8, tail=0.4, air=2), T("eleven/duck_drink_L2du8a", 0.05, 1.85, low=200, clean=8, tail=0.4, air=2), T("eleven/duck_drink_Vd9RdF", 0.03, 1.30, low=200, clean=8, tail=0.5, air=2)],
    },
    "Chicken": {
        "idle": [T("hen_calls", 0.07, 1.47), T("hen_calls", 4.40, 5.80), T("eleven/chicken_idle_VrhSXc", 0.07, 2.32, low=150, clean=8, tail=0.15, air=2), T("eleven/chicken_idle_yYwTUx", 0.29, 2.59, low=150, clean=8, tail=0.15, air=2), T("eleven/chicken_idle_MoBr0P", 0.19, 2.55, low=150, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/chicken_run_DjA6Jv", 0.09, 1.56, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("hen_alarm", 0.28, 0.88, 1.05), T("hen_squawk", 7.78, 8.71, 1.05, tail=0.45), T("eleven/chicken_chase_jBVIC5", 0.09, 2.86, low=150, clean=8, tail=0.15, air=2), T("eleven/chicken_chase_ack2Dr", 0.15, 2.44, low=150, clean=8, tail=0.15, air=2)],
        "struggle": [raw(T("hen_alarm", 7.27, 8.05, 1.12)), raw(T("hen_alarm", 9.24, 9.97, 1.15)), T("hen_squawk", 2.80, 3.45, 1.15, tail=0.4), T("hen_alarm", 17.57, 18.33, 1.15)],
        "eat": [T("eleven/chicken_eat_qpOpTd", 0.00, 1.16, low=200, clean=8, tail=0.5, air=2), T("eleven/chicken_eat_ZN2ojZ", 0.07, 1.62, low=200, clean=8, tail=0.4, air=2), raw(T("eleven/chicken_eat_yZL9Nc", 0.07, 1.89, low=200, clean=8, tail=0.4, air=2))],
        "drink": [raw(T("eleven/chicken_drink_Cc847p", 0.09, 1.66, low=200, clean=8, tail=0.4, air=2)), raw(T("eleven/chicken_drink_9IL0fL", 0.13, 1.61, low=200, clean=8, tail=0.4, air=2)), raw(T("eleven/chicken_drink_Q89u14", 0.19, 1.75, low=200, clean=8, tail=0.4, air=2))],
    },
    "Rabbit": {
        "idle": [T("rabbit", 19.97, 21.46), T("rabbit", 21.64, 22.66), T("rabbit", 32.85, 35.27), T("rabbit", 35.40, 37.35), T("rabbit", 19.97, 21.46, 0.92)],
        "run": [quiet(T("eleven/rabbit_run_9XoCe0", 0.29, 1.42, low=160, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/rabbit_run_h53WT1", 0.23, 1.48, low=160, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("rabbit", 21.64, 22.66, 1.12), T("rabbit", 20.72, 21.37, 1.15), T("eleven/rabbit_chase_AdljEn", 0.47, 0.73, low=200, clean=8, tail=0.15, air=2)],
        "struggle": [T("rabbit", 19.97, 21.46, 1.22), T("eleven/rabbit_rope_KRyuDc", 0.21, 2.28, low=200, clean=8, tail=0.3, air=2), T("eleven/rabbit_rope_EsE93L", 0.39, 0.87, low=200, clean=8, tail=0.3, air=2)],
        "eat": [raw(M("rabbit_eating", 12.6, 13.2)), M("rabbit_eating", 14.6, 15.2), M("rabbit_eating", 30.0, 30.6)],
        "drink": [M("rabbit_drinking", 14.0, 14.8), M("rabbit_drinking", 20.0, 20.8), T("rabbit_drinking", 35.30, 37.39, tail=0.4), T("rabbit_drinking", 22.80, 23.90, tail=0.4)],
    },
    "Turkey": {
        "idle": [T("turkey_close", 0.13, 1.2, tail=0.12), raw(T("turkey2", 0, 0.86, tail=0.15)), T("eleven/turkey_idle_DLB1Ei", 0.33, 1.73, low=150, clean=8, tail=0.15, air=2), T("eleven/turkey_idle_EbLKi8", 0.47, 1.97, low=150, clean=8, tail=0.15, air=2), T("eleven/turkey_idle_Mi1pPe", 0.59, 2.09, low=150, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/turkey_run_FlPYpa", 0.13, 1.56, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/turkey_run_znb9ep", 0.15, 1.58, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("turkey_close", 0.13, 1.2, 1.08, tail=0.12), T("turkey_call", 0.11, 1.06), T("eleven/turkey_chase_XanmnM", 0.39, 1.57, low=150, clean=8, tail=0.15, air=2), T("eleven/turkey_chase_Yk0aL0", 0.33, 1.51, 1.08, low=150, clean=8, tail=0.15, air=2)],
        "struggle": [T("turkey_call", 0.06, 1.11, 1.06), T("eleven/turkey_chase_XanmnM", 0.39, 1.57, 0.94, low=150, clean=8, tail=0.15, air=2), T("eleven/turkey_rope_NFQ4Ld", 0.17, 1.89, low=150, clean=8, tail=0.3, air=2)],
        "eat": [raw(T("eleven/turkey_eat_5hQWkV", 0.00, 1.68, low=200, clean=8, tail=0.4, air=2)), raw(T("eleven/turkey_eat_dYVxhQ", 0.33, 1.92, low=200, clean=8, tail=0.4, air=2)), raw(T("eleven/turkey_eat_UKCrEu", 0.27, 2.58, low=200, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/turkey_drink_bMm8nR", 0.03, 0.93, low=150, clean=8, tail=0.4, air=2), T("eleven/turkey_drink_SLYRQ6", 0.11, 1.19, low=150, clean=8, tail=0.4, air=2), T("eleven/turkey_drink_NLjU1L", 0.07, 0.99, low=150, clean=8, tail=0.4, air=2)],
    },
    # Zone 2
    "Sheep": {
        "idle": [T("sheep_shetland", 2.58, 3.34), T("sheep_norway", 0.02, 1.72, tail=0.1), T("sheep_field", 1.31, 2.49), T("sheep_field", 5.99, 7.09), T("sheep_field", 12.87, 13.95)],
        "run": [quiet(T("eleven/sheep_run_4Pn9kf", 0.17, 1.64, low=170, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/sheep_run_2KLIf6", 0.11, 1.56, low=170, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("sheep_bleat", 6.72, 7.72), T("sheep_bleat", 22.98, 24.01), T("sheep_field", 21.55, 22.79, 1.08)],
        "struggle": [T("sheep_shetland", 2.58, 3.34, 1.15), T("sheep_bleat", 6.72, 7.72, 1.12), T("sheep_field", 21.55, 22.79, 1.15), T("sheep_field", 1.31, 2.49, 1.12)],
        "eat": [raw(T("eleven/sheep_eat_ZBUwoE", 0.21, 1.47, low=170, clean=8, tail=0.4, air=2)), raw(T("eleven/sheep_eat_EKy8yX", 0.43, 1.67, low=170, clean=8, tail=0.4, air=2)), raw(T("eleven/sheep_eat_h9MJYD", 0.21, 1.66, low=170, clean=8, tail=0.4, air=2))],
        "drink": [raw(T("eleven/sheep_drink_H7bQOP", 0.11, 1.89, low=170, clean=8, tail=0.4, air=2)), raw(T("eleven/sheep_drink_fVj6nK", 0.11, 1.74, low=170, clean=8, tail=0.4, air=2)), raw(T("eleven/sheep_drink_2GulS1", 0.15, 1.62, low=170, clean=8, tail=0.4, air=2))],
    },
    "Goat": {
        "idle": [T("goat1", 0.05, 0.67), T("goat_buck", 0.12, 1.4, tail=0.5), T("goat_kid", 0.33, 0.75), raw(T("goat_kid", 3.23, 3.73)), T("goat_meeh", 3.19, 4.31), T("goat_meeh", 5.75, 6.72), T("goat_meeh", 60.00, 61.50)],
        "run": [raw(quiet(T("eleven/goat_run_7jSB4d", 0.25, 1.42, low=230, clean=8, tail=0.12, air=2), 4)), quiet(T("eleven/goat_run_VN5zsR", 0.37, 1.82, low=230, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("goat_kid", 1.44, 2.10), T("goat_buck", 0.12, 0.84, 1.1, tail=0.15), T("goat_meeh", 1.15, 2.59, 1.05), raw(T("goat_meeh", 14.37, 15.89, 1.05))],
        "struggle": [T("goat1", 0.09, 0.67, 1.25), T("goat_meeh", 13.15, 13.81, 1.12), T("goat_meeh", 62.50, 63.55, 1.12)],
        "eat": [T("eleven/goat_eat_KTyTOc", 0.17, 1.78, low=230, clean=8, tail=0.4, air=2), T("eleven/goat_eat_QZKAcr", 0.45, 2.46, low=200, clean=20, tail=0.15, air=2)],
        "drink": [raw(T("eleven/goat_drink_p6PpZW", 0.11, 1.50, low=230, clean=8, tail=0.5, air=2)), raw(T("eleven/goat_drink_xKv7hq", 0.01, 1.56, low=230, clean=8, tail=0.4, air=2)), raw(T("eleven/goat_drink_ymuRf8", 0.15, 1.73, low=230, clean=8, tail=0.4, air=2))],
    },
    "Pig": {
        "idle": [T("pig2", 0.05, 0.77, low=90), T("pig3", 0.05, 0.31, low=90, tail=0.1), T("pig_eating2", 22.65, 23.60, low=90), T("pig_eating2", 13.73, 14.93, low=90), T("eleven/pig_idle_i54iEH", 0.17, 2.39, low=90, clean=8, tail=0.15, air=2), T("eleven/pig_idle_Ateuaw", 0.07, 2.46, low=90, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/pig_run_MhbuTG", 0.00, 1.40, low=120, clean=8, tail=0.12, air=2), 4), raw(quiet(T("eleven/pig_run_ptaSwE", 0.19, 1.58, low=120, clean=8, tail=0.12, air=2), 4))],
        "chase": [T("boar", 6.07, 7.39, low=90), raw(T("pig_scream", 0.03, 1.83)), T("boar", 7.49, 8.35, 1.08, low=90)],
        "struggle": [T("boar", 10.69, 12.23, low=90), T("eleven/pig_rope_ws2did", 0.15, 2.66, low=90, clean=8, tail=0.3, air=2), T("eleven/pig_rope_hMCHpL", 0.13, 2.16, low=90, clean=8, tail=0.3, air=2)],
        "eat": [quiet(T("piglet_eating", 6.55, 7.67, low=90, tail=0.5), 0), raw(T("eleven/pig_eat_VdXloO", 0.11, 2.43, low=120, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/pig_drink_GTbCkQ", 0.11, 2.48, low=80, clean=8, tail=0.15, air=2), T("eleven/pig_drink_p9dMKw", 0.21, 2.71, low=80, clean=8, tail=0.15, air=2)],
    },
    "Llama": {
        "idle": [quiet(T("eleven/llama_idle_VeOCoh", 0.07, 2.81, 1.4, low=200, clean=8, tail=0.15, air=2), -2), quiet(T("eleven/llama_idle_YNxQ9k", 0.13, 2.73, 1.5, low=200, clean=8, tail=0.15, air=2), -2), quiet(T("eleven/llama_idle_TncTjp", 0.03, 2.73, 1.5, low=200, clean=8, tail=0.15, air=2), -2), T("eleven/llama_idle_DyBlht", 0.21, 2.23, low=200, clean=8, tail=0.15, air=2), T("eleven/llama_idle_JBZBOf", 0.31, 2.49, low=200, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/llama_run_n6ipjG", 0.11, 2.04, low=80, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/llama_run_lUBSkv", 0.27, 2.72, low=80, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/llama_chase_97GZMy", 0.00, 2.59, low=200, clean=8, tail=0.15, air=2), T("eleven/llama_chase_4iFlbY", 0.01, 2.84, 0.88, low=200, clean=8, tail=0.15, air=2), T("eleven/llama_chase_Ywdvzm", 0.05, 2.53, 0.8, low=200, clean=8, tail=0.15, air=2)],
        "struggle": [quiet(T("eleven/llama_rope_WdeFHt", 0.93, 2.35, 0.9, low=200, clean=8, tail=0.15, air=2), -3), quiet(T("eleven/llama_rope_Q4cqUh", 0.57, 2.62, 0.8, low=200, clean=8, tail=0.15, air=2), -3), T("eleven/llama_rope_LstWaz", 0.09, 1.79, low=150, clean=8, tail=0.3, air=2)],
        "eat": [T("eleven/llama_eat_PawuVA", 0.31, 1.88, low=120, clean=8, tail=0.15, air=2), T("eleven/llama_eat_jd8Wok", 0.33, 1.44, low=120, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/llama_drink_b7ZtT3", 1.48, 2.58, low=100, clean=8, tail=0.15, air=2), T("eleven/llama_drink_BLjbwj", 2.12, 2.92, low=100, clean=8, tail=0.15, air=2), T("eleven/llama_drink_ovGHlh", 1.54, 2.34, low=100, clean=8, tail=0.15, air=2), T("eleven/llama_drink_rdR9Uv", 0.30, 2.12, low=80, clean=8, tail=0.15, air=2)],
    },
    "Donkey": {
        "idle": [T("donkey3", 3.05, 5.34), T("donkey_call", 0.70, 3.63), raw(T("donkey_loud", 16.00, 18.75)), raw(T("eleven/donkey_idle_Vp42p2", 0.15, 2.85, low=90, clean=8, tail=0.15, air=2)), T("eleven/donkey_idle_GezskM", 0.23, 2.39, low=90, clean=8, tail=0.15, air=2), T("eleven/donkey_idle_mAxsLi", 0.11, 2.83, low=90, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/donkey_run_BA9oMR", 0.07, 1.24, low=110, clean=8, tail=0.12, air=2), 5)],
        "chase": [T("donkey3", 3.05, 5.34, 1.08), T("donkey_call", 7.39, 9.83), raw(T("donkey_loud", 5.85, 8.67))],
        "struggle": [T("donkey_tree", 2.5, 4.25, 1.05), T("donkey2", 0.32, 1.45, 1.1, tail=0.1), raw(T("donkey_loud", 14.61, 15.91, 1.05))],
        "eat": [M("horse_eating", 18.9, 19.8, 1.08), T("donkey_munching", 0.00, 1.20, tail=0.4), T("eleven/donkey_eat_1eWcEo", 0.11, 1.88, low=120, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/donkey_drink_LrUVwY", 0.09, 1.50, low=110, clean=8, tail=0.5, air=2), T("eleven/donkey_drink_LrUVwY", 0.09, 1.50, 0.9, low=110, clean=8, tail=0.5, air=2), T("eleven/donkey_drink_8s9D5J", 1.76, 2.86, low=80, clean=8, tail=0.15, air=2)],
    },
    "Emu": {
        "idle": [T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), raw(lambda: row([0.62], T("emu", 0.06, 0.38, 0.95, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 0.9, low=60, clean=24, tail=0.05))), lambda: row([0.8], T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05)), lambda: row([0.7, 0.75], T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05)), lambda: row([1.3], T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05)), lambda: row([0.5, 1.1], T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05)), lambda: row([1.0, 0.5], T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05))],
        "run": [quiet(T("eleven/emu_run_Fr2tkL", 0.00, 1.20, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/emu_run_QbyYZe", 0.05, 1.28, low=120, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/emu_chase_QmnGM5", 0.00, 2.29, low=100, clean=8, tail=0.15, air=2), lambda: row([0.34, 0.68], T("emu", 0.06, 0.38, 1.0, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.04, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.0, low=60, clean=24, tail=0.05)), lambda: row([0.5], T("emu", 0.06, 0.38, 0.95, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.0, low=60, clean=24, tail=0.05))],
        "struggle": [lambda: row([0.36], T("emu", 0.06, 0.38, 1.12, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.2, low=60, clean=24, tail=0.05)), T("eleven/emu_rope_mODpry", 0.05, 2.78, low=100, clean=8, tail=0.15, air=2), T("eleven/emu_rope_OMb1yv", 0.15, 2.52, low=70, clean=8, tail=0.3, air=2)],
        "eat": [T("eleven/emu_eat_E22EZv", 0.09, 1.28, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_eat_HPJoDo", 0.17, 1.68, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_eat_XNPsFO", 0.09, 1.38, low=60, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/emu_drink_0gtGOa", 0.01, 1.11, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_drink_Jm4gy0", 0.02, 0.94, low=60, clean=8, tail=0.15, air=2), raw(T("eleven/emu_drink_PBNbNh", 1.58, 2.69, low=60, clean=8, tail=0.15, air=2)), T("eleven/emu_drink_NkauOi", 1.92, 2.96, low=60, clean=8, tail=0.15, air=2)],
    },
    "Cow": {
        "idle": [T("cow_france", 0.22, 2.30, low=80), T("../cow_moos", 0.75, 2.31, low=80, tail=0.36), T("../cow_moos", 3.60, 5.17, low=80, tail=0.36), raw(T("../cow_moos", 6.10, 7.87, low=80, tail=0.36)), T("cow_calf", 7.79, 8.53, low=90), T("cow_pair", 0.43, 2.17, low=70), T("eleven/cow_idle_HY2fUr", 0.57, 2.21, low=70, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("bull_running", 0.95, 2.14, 1.05, low=70, tail=0.05), 4), raw(quiet(T("bull_running", 2.17, 3.34, 1.05, low=70, tail=0.05), 4))],
        "chase": [raw(T("cow_close", 0.90, 2.74, 1.05, low=90)), T("eleven/cow_chase_bX6Bnm", 0.35, 2.13, low=80, clean=8, tail=0.15, air=2), T("eleven/cow_chase_CvZOve", 1.01, 2.71, low=80, clean=8, tail=0.15, air=2)],
        "struggle": [T("../cow_moos", 10.00, 11.40, 1.14, low=90, tail=0.36), raw(T("eleven/cow_rope_4UUrN5", 0.63, 2.15, low=70, clean=8, tail=0.3, air=2)), T("eleven/cow_rope_snFU2A", 0.59, 2.25, low=70, clean=8, tail=0.3, air=2)],
        "eat": [M("cow_eating", 3.6, 4.5), M("cow_eating", 8.2, 9.1), raw(M("cow_eating", 12.3, 13.2))],
        "drink": [raw(T("eleven/cow_drink_LEOywG", 0.21, 2.50, low=80, clean=8, tail=0.4, air=2)), T("eleven/cow_drink_1yVTO9", 0.96, 2.83, low=70, clean=8, tail=0.15, air=2), T("eleven/cow_drink_cjo9X8", 0.02, 0.96, low=70, clean=8, tail=0.15, air=2), T("eleven/cow_drink_IZZp9F", 1.08, 2.82, low=70, clean=8, tail=0.15, air=2)],
    },
    "Horse": {
        "idle": [T("pony_neigh", 0.17, 1.19), quiet(T("horse_snorts", 0.13, 0.73, low=70), -3), T("horse_snort_close", 0.20, 0.73, low=70), T("eleven/horse_idle_JZ896p", 0.29, 1.69, low=70, clean=8, tail=0.15, air=2), T("eleven/horse_idle_r4txTc", 0.25, 2.21, low=70, clean=8, tail=0.15, air=2), T("eleven/horse_idle_ZAgVpx", 0.25, 1.75, low=70, clean=8, tail=0.6, air=2)],
        "run": [quiet(T("eleven/horse_run_BVGzIz", 0.03, 2.42, 1.0, low=50, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("horse_whinny4", 1.3, 3.21), T("horse_barn", 3.36, 5.32), T("horse_whinny2", 0.11, 1.82, tail=0.12)],
        "struggle": [T("horse_short", 0.14, 1.25, tail=0.12), T("horse_barn", 5.48, 6.75), T("pony_neigh", 0.17, 1.19, 1.12)],
        "eat": [raw(M("horse_eating", 13.2, 14.1)), raw(M("horse_eating", 18.9, 19.8)), raw(M("horse_eating", 21.3, 22.2))],
        "drink": [T("eleven/horse_drink_CTWEDA", 0.62, 1.54, low=80, clean=8, tail=0.15, air=2), T("eleven/horse_drink_Bkzql9", 0.96, 1.96, low=70, clean=8, tail=0.15, air=2), raw(T("eleven/horse_drink_GGxu1l", 0.92, 2.76, low=70, clean=8, tail=0.15, air=2))],
    },
    "Ostrich": {
        "idle": [T("eleven/ostrich_idle_sbcJDp", 0.39, 1.57, 0.62, low=60, clean=8, tail=0.15, air=2), T("eleven/ostrich_idle_18Zsbp", 0.25, 1.75, 0.62, low=60, clean=8, tail=0.15, air=2), T("eleven/ostrich_idle_aBwthf", 0.23, 1.67, 0.62, low=60, clean=8, tail=0.15, air=2), T("eleven/ostrich_idle_rgCEwp", 0.15, 1.27, low=45, clean=8, tail=0.15, air=2), T("eleven/ostrich_idle_DxKNH2", 0.15, 0.75, low=45, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/ostrich_run_zUUJ9d", 0.25, 1.62, low=150, clean=8, tail=0.12, air=2), 5), quiet(T("eleven/ostrich_run_garv36", 0.00, 1.36, low=150, clean=8, tail=0.12, air=2), 5)],
        "chase": [T("ostrich", 0.04, 0.4, tail=0.04), raw(T("eleven/ostrich_chase_KhSHsG", 0.01, 2.86, low=80, clean=8, tail=0.15, air=2)), lambda: row([0.5], T("ostrich", 0.04, 0.4, tail=0.04), T("ostrich", 0.04, 0.4, tail=0.04))],
        "struggle": [T("eleven/ostrich_rope_aX7j5S", 0.09, 1.89, low=80, clean=8, tail=0.15, air=2), T("eleven/ostrich_rope_POmoXU", 0.09, 1.93, low=80, clean=8, tail=0.15, air=2), T("eleven/ostrich_struggle_UAMrhf", 0.09, 2.51, low=80, clean=8, tail=0.15, air=2), T("eleven/ostrich_struggle_yWlrXl", 0.11, 2.81, low=80, clean=8, tail=0.15, air=2)],
        "eat": [T("eleven/ostrich_eat_vv68l4", 0.15, 1.98, low=80, clean=8, tail=0.4, air=2), T("eleven/ostrich_eat_aGsBeE", 0.01, 1.30, low=80, clean=8, tail=0.4, air=2), raw(T("eleven/ostrich_eat_Q8LtO9", 0.00, 1.63, low=80, clean=8, tail=0.4, air=2))],
        "drink": [T("eleven/ostrich_drink_ZDNkxZ", 0.46, 2.02, low=60, clean=8, tail=0.15, air=2), T("eleven/ostrich_drink_y559jO", 1.88, 2.70, low=60, clean=8, tail=0.15, air=2)],
    },
    "Buffalo": {
        "idle": [quiet(T("buffalo_water", 0.99, 1.25, 0.85, low=80), -4), T("buffalo_milking", 0.74, 1.98, 0.82, low=80), quiet(T("buffalo_water", 0.24, 0.79, low=80), -4), raw(T("bison", 20.45, 21.85, low=60)), raw(T("bison", 23.05, 24.97, low=60))],
        "run": [quiet(T("bull_running", 0.95, 2.14, 0.8, low=35, tail=0.05, bass=10), 9), raw(quiet(T("bull_running", 2.17, 3.34, 0.8, low=35, tail=0.05, bass=10), 9))],
        "chase": [raw(T("bison", 6.10, 7.35, low=60)), T("buffalo_milking", 0.74, 1.98, 0.95, low=80), raw(T("bison", 9.62, 10.80, low=60)), raw(T("bison", 26.15, 27.95, 1.05, low=60))],
        "struggle": [T("bison", 9.62, 10.80, 1.12, low=60), T("bison", 6.10, 7.35, 1.12, low=60), T("buffalo_water", 0.24, 0.79, 0.9, low=80)],
        "eat": [T("eleven/buffalo_eat_g5iQEY", 0.09, 1.55, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_eat_eSX8k3", 0.09, 1.34, low=70, clean=8, tail=0.4, air=2), raw(T("eleven/buffalo_eat_aOm5Bl", 0.11, 1.24, low=70, clean=8, tail=0.4, air=2))],
        "drink": [T("eleven/buffalo_drink_iP9lRZ", 0.16, 1.28, low=60, clean=8, tail=0.15, air=2), T("eleven/buffalo_drink_j3ZJG4", 1.42, 2.82, low=70, clean=8, tail=0.15, air=2)],
    },
    "TreeFrog": {
        "idle": [T("treefrog_gray", 0.96, 1.41, low=700, tail=0.15), T("treefrog_highland", 2.17, 2.75, low=1200, clean=20, tail=0.15), T("treefrog_gray", 2.8, 3.23, low=700, tail=0.15), T("treefrog_highland", 14.41, 15.03, low=1200, clean=20, tail=0.15), T("treefrog_trill", 1.55, 3.54, low=900, clean=20, tail=0.5)],
        "run": [quiet(T("eleven/treefrog_run_i39uO3", 0.25, 1.70, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/treefrog_run_bhh7Oe", 0.25, 1.72, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("treefrog_gray", 0.96, 1.41, 1.15, low=700, tail=0.15), T("treefrog_highland", 10.88, 11.57, 1.18, low=1200, clean=20, tail=0.15), T("treefrog_europe", 12.91, 13.35, 1.1, low=700)],
        "struggle": [T("treefrog_highland", 2.17, 2.75, 1.3, low=1200, clean=20, tail=0.15), T("treefrog_gray", 2.8, 3.23, 1.25, low=700, tail=0.15), T("treefrog_highland", 14.41, 15.03, 1.3, low=1200, clean=20, tail=0.15)],
        "eat": [T("eleven/treefrog_eat_1czFbp", 0.17, 1.60, low=200, clean=8, tail=0.5, air=2), T("eleven/treefrog_eat_1czFbp", 0.17, 1.60, 1.15, low=200, clean=8, tail=0.5, air=2)],
        "drink": [T("eleven/treefrog_drink_SfWzt6", 1.92, 2.96, low=150, clean=8, tail=0.15, air=2), T("eleven/treefrog_drink_Dno3b6", 0.25, 2.55, low=80, clean=8, tail=0.15, air=2), T("eleven/treefrog_drink_pZ29Fg", 0.23, 2.53, low=80, clean=8, tail=0.15, air=2)],
    },
    "Toucan": {
        "idle": [T("toucan_close", 2.77, 3.52, low=600), T("toucan_close", 17.0, 18.33, low=600), T("toucan_chestnut", 7.87, 8.68, low=700), T("toucan_close2", 14.19, 15.15, low=600), T("toucan_close2", 21.39, 22.41, low=600)],
        "run": [quiet(T("eleven/toucan_run_uefvAo", 0.07, 2.89, 1.2, low=150, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("toucan_close", 8.73, 11.18, 1.05, low=600), T("toucan_close", 13.9, 15.65, 1.08, low=600), T("toucan_close", 0.4, 1.72, 1.1, low=600), lambda: row([0.4], T("toucan_chestnut", 12.84, 13.07, 1.08, low=700), T("toucan_chestnut", 8.46, 8.68, 1.1, low=700), T("toucan_chestnut", 12.84, 13.07, 1.12, low=700))],
        "struggle": [T("toucan_close", 26.3, 27.65, 1.15, low=600), T("toucan_close", 19.92, 20.66, 1.15, low=600), T("toucan_close2", 27.04, 28.53, 1.12, low=600)],
        "eat": [T("eleven/toucan_eat_CXgRqY", 0.31, 2.64, low=120, clean=8, tail=0.15, air=2), T("eleven/toucan_eat_pmQezl", 0.07, 1.50, low=120, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/toucan_drink_Cd6jGi", 1.20, 2.22, low=100, clean=8, tail=0.15, air=2), T("eleven/toucan_drink_6NXbzg", 0.38, 1.34, low=100, clean=8, tail=0.15, air=2)],
    },
    "Sloth": {
        "idle": [raw(quiet(T("eleven/sloth_idle_5zsvmA", 0.31, 0.89, low=300, clean=8, tail=0.15, air=2), -4)), quiet(T("eleven/sloth_idle_6SmlxM", 0.37, 0.97, low=300, clean=8, tail=0.15, air=2), -4), T("sloth_whistle_1", 0.10, 1.3, low=300, clean=0, tail=0.3, air=0), T("sloth_whistle_2", 0.10, 1.12, low=300, clean=0, tail=0.3, air=0), T("sloth_whistle_4", 0.10, 1.06, low=300, clean=0, tail=0.3, air=0)],
        "run": [raw(quiet(T("eleven/sloth_run_fEDg2S", 0.13, 1.36, low=120, clean=8, tail=0.12, air=2), 2))],
        "chase": [T("eleven/sloth_chase_q4EevQ", 0.13, 1.51, 0.75, low=300, clean=8, tail=0.15, air=2), raw(T("eleven/sloth_chase_scK5Rh", 0.11, 1.80, 0.75, low=300, clean=8, tail=0.15, air=2)), T("eleven/sloth_chase_GAloL7", 0.39, 1.99, low=300, clean=8, tail=0.15, air=2)],
        "struggle": [T("eleven/sloth_rope_q4EevQ", 0.13, 1.51, 0.7, low=300, clean=8, tail=0.15, air=2), T("eleven/sloth_rope_scK5Rh", 0.11, 1.80, 0.68, low=300, clean=8, tail=0.15, air=2), T("sloth_rope_1", 0.10, 1.62, low=300, clean=0, tail=0.3, air=0)],
        "eat": [T("eleven/sloth_eat_6HqJeC", 0.13, 1.56, low=120, clean=8, tail=0.4, air=2), T("eleven/sloth_eat_2Oog3U", 0.09, 1.52, low=120, clean=8, tail=0.4, air=2), raw(T("eleven/sloth_eat_1zSiI7", 0.27, 1.67, low=120, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/sloth_drink_lTsPlI", 0.09, 1.65, low=120, clean=8, tail=0.4, air=2), raw(T("eleven/sloth_drink_b0Icxx", 0.84, 1.76, low=100, clean=8, tail=0.15, air=2)), T("eleven/sloth_drink_CD6xM5", 1.72, 2.78, low=100, clean=8, tail=0.15, air=2)],
    },
    "Lemur": {
        "idle": [T("lemur_group", 1.1, 2.16, low=300, tail=0.12), T("lemur_group", 5.3, 6.10, low=300, tail=0.45), T("lemur_group", 6.8, 7.30, low=300, tail=0.45), T("eleven/lemur_idle_e3JCbr", 0.25, 2.61, low=120, clean=8, tail=0.15, air=2), T("eleven/lemur_idle_0P6QoL", 0.65, 1.69, low=120, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/lemur_run_UJmEjE", 0.11, 1.58, low=120, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/lemur_run_TCxShh", 0.09, 1.42, low=120, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("lemur_group", 6.8, 7.30, 1.06, low=300, tail=0.45), T("lemur_group", 1.1, 2.16, 1.06, low=300, tail=0.12), T("lemur_group", 2.36, 3.43, 1.04, low=300, tail=0.2)],
        "struggle": [T("lemur_group", 6.8, 7.30, 1.1, low=300, tail=0.45), T("lemur_group", 2.36, 3.43, 1.1, low=300, clean=24), T("lemur_group", 1.10, 2.16, 1.12, low=300, clean=24)],
        "eat": [T("eleven/lemur_eat_X1iFu8", 0.15, 1.58, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_eat_c41O93", 0.29, 1.67, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_eat_a0foy4", 0.15, 1.62, low=120, clean=8, tail=0.4, air=2)],
        "drink": [raw(T("eleven/lemur_drink_xjCXrA", 0.09, 1.64, low=120, clean=8, tail=0.4, air=2)), raw(T("eleven/lemur_drink_rTy59Y", 0.18, 2.88, low=150, clean=8, tail=0.15, air=2)), T("eleven/lemur_drink_LNt2dA", 0.48, 1.47, low=150, clean=8, tail=0.15, air=2)],
    },
    "Koala": {
        "idle": [T("koala_grunts", 1.12, 2.78, low=80, tail=0.5), T("koala_zoo", 15.80, 18.36, low=110, clean=14, tail=0.14, air=2), T("koala_zoo", 18.42, 20.56, low=110, clean=14, tail=0.14, air=2), T("koala_zoo", 14.20, 16.46, low=110, clean=14, tail=0.14, air=2), T("koala_zoo", 12.53, 14.15, low=110, clean=14, tail=0.14, air=2)],
        "run": [raw(quiet(T("eleven/koala_run_n6V6fx", 0.03, 1.24, low=200, clean=8, tail=0.12, air=2), 2)), raw(quiet(T("eleven/koala_run_ecykkg", 0.13, 1.50, low=200, clean=8, tail=0.12, air=2), 2))],
        "chase": [raw(T("koala1", 7.8, 10.40, 1.05, low=80, high=2300, tail=0.5)), T("eleven/koala_chase_5aZV09", 0.17, 2.63, low=60, clean=8, tail=0.15, air=2), T("eleven/koala_chase_iN3yLu", 0.13, 2.13, low=100, clean=8, tail=0.15, air=2)],
        "struggle": [T("eleven/koala_rope_eBaupy", 0.07, 2.57, low=60, clean=8, tail=0.3, air=2), T("eleven/koala_rope_m3rJid", 0.41, 2.67, low=60, clean=8, tail=0.3, air=2), T("eleven/koala_rope_CH2g7R", 0.27, 2.65, low=60, clean=8, tail=0.3, air=2)],
        "eat": [raw(T("eleven/koala_eat_yTbb5I", 0.15, 1.52, low=120, clean=8, tail=0.4, air=2)), T("eleven/koala_eat_xxnbPR", 0.07, 1.65, low=120, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/koala_drink_Qt3Sew", 0.07, 1.78, low=120, clean=8, tail=0.4, air=2), T("eleven/koala_drink_1koDdB", 0.74, 2.85, low=120, clean=8, tail=0.15, air=2)],
    },
    "Iguana": {
        "idle": [T("eleven/iguana_idle_EgTeqG", 0.25, 2.45, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_idle_Lr2uwo", 0.13, 2.17, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_idle_9ew0XB", 0.47, 0.85, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_idle_ySmjME", 0.53, 2.55, low=100, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/iguana_run_JLrUHo", 0.11, 1.42, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/iguana_chase_wfvNCi", 0.07, 2.51, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_chase_Suza9O", 0.57, 0.87, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/iguana_chase_udNDn2", 0.45, 1.79, low=100, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/iguana_rope_baI2Sg", 0.17, 2.51, low=100, clean=8, tail=0.3, air=2), raw(T("eleven/iguana_rope_dkno8N", 0.13, 1.31, low=100, clean=8, tail=0.3, air=2)), T("eleven/iguana_rope_XFDyEr", 0.35, 1.07, low=100, clean=8, tail=0.3, air=2)],
        "eat": [T("eleven/iguana_eat_UWLOu3", 0.47, 2.49, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_eat_U5BUEC", 0.19, 2.27, low=100, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/iguana_drink_PIEowR", 0.51, 2.63, low=100, clean=8, tail=0.15, air=2), T("eleven/iguana_drink_FRUDKD", 0.17, 2.40, low=100, clean=8, tail=0.15, air=2)],
    },
    "Armadillo": {
        "idle": [T("eleven/armadillo_idle_qm7GAC", 0.17, 2.23, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_idle_twqtCA", 0.37, 1.91, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_idle_WkgKrQ", 0.47, 2.19, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_idle_aEJH1C", 0.73, 1.65, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_idle_EaGQMm", 0.11, 1.99, low=120, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/armadillo_run_rXmxc0", 0.41, 1.52, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/armadillo_chase_HmC6mt", 0.39, 2.53, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_chase_Ojmev1", 0.25, 1.15, low=120, clean=8, tail=0.15, air=2), T("eleven/armadillo_chase_WOkarR", 0.07, 2.57, low=120, clean=8, tail=0.15, air=2)],
        "struggle": [T("eleven/armadillo_rope_hvSKD0", 0.23, 2.15, low=120, clean=8, tail=0.3, air=2), raw(T("eleven/armadillo_rope_JLv9tT", 0.15, 2.63, low=120, clean=8, tail=0.3, air=2)), T("eleven/armadillo_rope_8HLyaX", 0.07, 2.73, low=120, clean=8, tail=0.3, air=2)],
        "eat": [T("eleven/armadillo_eat_6Ofn6b", 0.19, 2.00, low=100, clean=8, tail=0.15, air=2), T("eleven/armadillo_eat_5bSR3A", 0.13, 2.49, low=100, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/armadillo_drink_gF0dVJ", 0.19, 2.47, low=100, clean=8, tail=0.15, air=2), T("eleven/armadillo_drink_3EaGCW", 0.25, 2.73, low=100, clean=8, tail=0.15, air=2)],
    },
    "Warthog": {
        "idle": [T("eleven/warthog_idle_WYHG9o", 0.03, 2.49, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_idle_33qfji", 0.35, 2.69, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_idle_owrkUI", 0.15, 2.45, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_idle_KTo101", 0.21, 2.23, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_idle_1ZzmrQ", 0.23, 2.61, low=50, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/warthog_run_XqNumx", 0.17, 1.40, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/warthog_chase_TkIgOW", 0.01, 2.81, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_chase_EswAG1", 0.13, 2.63, low=50, clean=8, tail=0.15, air=2), T("eleven/warthog_chase_fzZqVx", 0.09, 2.73, low=50, clean=8, tail=0.15, air=2), raw(T("eleven/warthog_chase_OVB14D", 0.25, 1.97, low=50, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/warthog_rope_LF6ALI", 0.41, 2.75, low=50, clean=8, tail=0.3, air=2), T("eleven/warthog_rope_h2V5v3", 0.13, 2.07, low=50, clean=8, tail=0.3, air=2), T("eleven/warthog_rope_2SvFVg", 0.49, 2.49, low=50, clean=8, tail=0.3, air=2)],
        "eat": [T("eleven/warthog_eat_B04RTl", 0.13, 2.49, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/warthog_eat_x6pBaW", 0.11, 2.05, low=100, clean=8, tail=0.15, air=2))],
        "drink": [raw(T("eleven/warthog_drink_Skl49r", 0.35, 2.65, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/warthog_drink_X6nYlf", 0.19, 2.27, low=100, clean=8, tail=0.15, air=2))],
    },
    "Baboon": {
        "idle": [T("eleven/baboon_idle_16JmlB", 0.31, 1.83, low=70, clean=8, tail=0.15, air=2), T("eleven/baboon_idle_tLxNW6", 0.13, 2.21, low=70, clean=8, tail=0.15, air=2), T("eleven/baboon_idle_BNjXlL", 0.01, 2.73, low=70, clean=8, tail=0.15, air=2), T("eleven/baboon_idle_LfoK11", 0.23, 1.25, low=70, clean=8, tail=0.15, air=2), store(9113227674, 0.3, 9.1, 0.94)],
        "run": [quiet(T("eleven/baboon_run_BknqE1", 0.29, 1.83, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("baboon_scream", 0.50, 1.62, low=100, clean=6, tail=0.2), raw(T("eleven/baboon_chase_bclK4y", 0.03, 2.39, low=70, clean=8, tail=0.15, air=2)), raw(T("eleven/baboon_chase_hUhYxg", 0.00, 2.61, low=70, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/baboon_rope_6BCf6b", 0.85, 2.71, low=70, clean=8, tail=0.3, air=2), T("eleven/baboon_rope_uohYof", 0.11, 2.65, low=70, clean=8, tail=0.3, air=2), quiet(T("eleven/baboon_rope_4AXRmE", 0.25, 1.27, low=70, clean=8, tail=0.3, air=2), -10)],
        "eat": [T("eleven/baboon_eat_GwZLt8", 0.21, 2.57, low=100, clean=8, tail=0.15, air=2), T("eleven/baboon_eat_Mu6tCa", 0.00, 2.03, low=100, clean=8, tail=0.15, air=2)],
        "drink": [raw(T("eleven/baboon_drink_Vd4MvW", 0.15, 2.75, low=100, clean=8, tail=0.15, air=2)), T("eleven/baboon_drink_P0ZAeh", 0.11, 2.62, low=100, clean=8, tail=0.15, air=2)],
    },
    "Vulture": {
        "idle": [T("eleven/vulture_idle_L9Icxv", 1.71, 2.07, low=150, clean=8, tail=0.15, air=2), T("eleven/vulture_idle_hQT5wX", 0.99, 1.83, low=150, clean=8, tail=0.15, air=2), T("eleven/vulture_idle_OEppxf", 0.17, 0.61, low=150, clean=8, tail=0.15, air=2), raw(T("eleven/vulture_idle_trzrAB", 1.29, 1.51, low=150, clean=8, tail=0.08, air=2)), T("eleven/vulture_idle_ffA1tK", 0.21, 0.68, low=150, clean=8, tail=0.12, air=2), raw(T("eleven/vulture_idle_0eaGAX", 1.15, 1.55, low=150, clean=8, tail=0.15, air=2))],
        "run": [quiet(T("eleven/vulture_run_6gaBZW", 0.25, 1.70, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [raw(T("eleven/vulture_chase_tu1sXj", 0.37, 1.85, low=150, clean=8, tail=0.15, air=2)), raw(T("eleven/vulture_chase_dQ61Be", 0.45, 1.87, low=150, clean=8, tail=0.15, air=2)), raw(T("eleven/vulture_chase_ceyXE6", 0.21, 1.87, low=150, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/vulture_rope_ViPrXB", 0.19, 2.67, low=150, clean=8, tail=0.30, air=2), T("eleven/vulture_rope_CPyxLD", 0.27, 2.55, low=150, clean=8, tail=0.12, air=2), T("eleven/vulture_rope_ymUJFN", 2.47, 2.85, low=150, clean=8, tail=0.15, air=2)],
        "eat": [T("eleven/vulture_eat_7NeZuN", 0.07, 2.31, low=100, clean=8, tail=0.15, air=2), T("eleven/vulture_eat_2uIIBr", 0.09, 1.93, low=100, clean=8, tail=0.12, air=2)],
        "drink": [T("eleven/vulture_drink_ylnWFe", 0.15, 1.88, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/vulture_drink_mfEO3W", 0.13, 2.69, low=100, clean=8, tail=0.15, air=2))],
    },
    "Tiger": {
        "idle": [store(9120033251, 1.1, 2.85, 1.61), store(9120034840, 1.4, 2.15, 1.49), store(9120034993, 0.1, 1.95, 3.39), store(9120033274, 0.1, 1.95, 3.53), store(9120036918, 0.1, 3.45, 2.88), store(9120048117, 0.15, 1.1, 0.98), store(9120048860, 0.1, 3.5, 0.93), store(9120051242, 0.15, 2.25, 3.14)],
        "run": [quiet(T("eleven/tiger_run_RNtWLJ", 0.79, 2.25, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [store(9120038999, 0, 1.38, 0.28), store(9120047949, 0.1, 2.2, 0.27), store(9120050430, 0.05, 3.3, 0.8)],
        "struggle": [store(9120038611, 0, 3.55, 0.55), store(9120050240, 0.05, 2.1, 2.28), store(9120049293, 0.1, 2.25, 0.49), store(9120049062, 0.05, 5.8, 0.36), store(9120048329, 0.1, 5.1, 0.55), store(9120048536, 0.15, 1.75, 0.79)],
        "eat": [T("eleven/tiger_eat_kfZ7PH", 0.31, 2.37, low=100, clean=8, tail=0.15, air=2), T("eleven/tiger_eat_qF0iqn", 0.15, 2.16, low=100, clean=8, tail=0.15, air=2)],
        "drink": [raw(T("eleven/tiger_drink_fomeXG", 0.09, 2.54, low=100, clean=8, tail=0.15, air=2)), T("eleven/tiger_drink_aWg5Dq", 0.21, 2.57, low=100, clean=8, tail=0.15, air=2)],
    },
    "Flamingo": {
        "idle": [T("eleven/flamingo_idle_MPFZrt", 0.97, 1.75, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_idle_4lMxRy", 0.25, 0.81, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_idle_Q3rfB8", 0.27, 0.91, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/flamingo_idle_dnRIxX", 0.07, 0.78, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/flamingo_idle_eyJDJq", 0.53, 0.99, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/flamingo_idle_Sl85yu", 0.73, 1.17, low=100, clean=8, tail=0.15, air=2))],
        "run": [quiet(T("eleven/flamingo_run_9Bm24X", 0.19, 1.42, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/flamingo_chase_WTUCb1", 0.13, 2.51, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_chase_M6ynEs", 0.11, 2.55, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/flamingo_chase_7uosaP", 0.05, 2.91, low=100, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/flamingo_rope_tHAmpg", 0.45, 1.45, low=100, clean=8, tail=0.30, air=2), T("eleven/flamingo_rope_srbEce", 0.31, 2.67, low=100, clean=8, tail=0.30, air=2), T("eleven/flamingo_rope_SjpRHE", 0.27, 2.55, low=100, clean=8, tail=0.30, air=2)],
        "eat": [T("eleven/flamingo_eat_j9HLlj", 0.09, 2.20, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_eat_iY6db7", 0.13, 2.24, low=100, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/flamingo_drink_enr5TU", 0.45, 2.83, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_drink_ZWcpDv", 0.19, 2.57, low=100, clean=8, tail=0.15, air=2), T("eleven/flamingo_drink_FhhaoA", 0.13, 2.69, low=100, clean=8, tail=0.15, air=2)],
    },
    "Macaque": {
        "idle": [T("eleven/macaque_idle_4APfGa", 0.09, 2.93, low=120, clean=8, tail=0.15, air=2), T("eleven/macaque_idle_PcgH3v", 0.07, 2.53, low=120, clean=8, tail=0.15, air=2), T("eleven/macaque_idle_c3gWVM", 0.15, 2.59, low=120, clean=8, tail=0.15, air=2), store(9116954143, 0.23, 0.55, 2.01), store(9116958996, 0.48, 0.76, 1.15), store(9116956495, 0.04, 0.33, 6.45)],
        "run": [quiet(T("eleven/macaque_run_7dHKO8", 0.37, 1.92, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/macaque_chase_Vq9UfF", 0.29, 2.35, low=120, clean=8, tail=0.15, air=2), T("vervet_screech", 0.08, 1.46, low=300, clean=0, tail=0.08, air=0), store(9116957935, 0.45, 0.95, 2.58)],
        "struggle": [T("vervet_screech", 2.77, 4.57, low=300, clean=0, tail=0.08, air=0), store(9116957842, 0.2, 0.65, 1.54), store(9116956171, 0, 0.4, 3.17)],
        "eat": [raw(T("eleven/macaque_eat_budq40", 0.33, 1.91, low=100, clean=8, tail=0.15, air=2)), T("eleven/macaque_eat_EPM8M9", 0.41, 2.27, low=100, clean=8, tail=0.15, air=2)],
        "drink": [raw(T("eleven/macaque_drink_K4bcKO", 0.17, 2.71, low=100, clean=8, tail=0.15, air=2)), T("eleven/macaque_drink_df6bgb", 0.35, 1.75, low=100, clean=8, tail=0.15, air=2)],
    },
    "Gorilla": {
        "idle": [T("eleven/gorilla_idle_SURLC3", 0.09, 2.50, low=45, clean=8, tail=0.15, air=2), T("eleven/gorilla_idle_cpgZpf", 0.00, 2.58, low=45, clean=8, tail=0.15, air=2), T("eleven/gorilla_idle_AKIOMj", 0.16, 2.50, low=45, clean=8, tail=0.15, air=2), T("eleven/gorilla_idle_3VdK5G", 0.10, 1.97, low=45, clean=8, tail=0.15, air=2), T("eleven/gorilla_idle_eiSbyD", 0.10, 1.50, low=45, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/gorilla_run_JuU0kV", 0.86, 2.00, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/gorilla_chase_2g4chN", 0.32, 2.45, low=45, clean=8, tail=0.15, air=2), raw(T("eleven/gorilla_chase_acIY7f", 0.00, 1.40, low=45, clean=8, tail=0.15, air=2)), T("monster_grunt_growl_003", 0.01, 2.18, low=45, clean=0, tail=0.1, air=0)],
        "struggle": [T("eleven/gorilla_rope_Q4JLWE", 0.08, 2.78, low=45, clean=8, tail=0.30, air=2), raw(T("eleven/gorilla_rope_kEkVCy", 0.17, 2.75, low=45, clean=8, tail=0.30, air=2)), T("monster_grunt_pant", 0.03, 2.42, low=45, clean=0, tail=0.1, air=0), T("monster_grunt_growl_001", 0.01, 1.1, low=45, clean=0, tail=0.06, air=0)],
        "eat": [raw(T("eleven/gorilla_eat_qh0hXI", 0.13, 2.02, low=100, clean=8, tail=0.15, air=2)), T("eleven/gorilla_eat_ZgeatA", 0.05, 0.95, low=100, clean=8, tail=0.15, air=2)],
        "drink": [raw(T("eleven/gorilla_drink_fojmP4", 0.06, 1.66, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/gorilla_drink_AyQ2mM", 0.59, 2.59, low=100, clean=8, tail=0.15, air=2))],
    },
    "Meerkat": {
        "idle": [raw(T("eleven/meerkat_idle_2zUzaN", 0.01, 2.37, low=250, clean=8, tail=0.15, air=2)), T("eleven/meerkat_idle_HuzE85", 0.55, 2.27, low=250, clean=8, tail=0.15, air=2), T("eleven/meerkat_idle_wLAFiB", 0.57, 1.71, low=250, clean=8, tail=0.15, air=2), raw(T("eleven/meerkat_idle_LDFKDg", 0.09, 0.69, low=250, clean=8, tail=0.15, air=2)), T("eleven/meerkat_idle_njW9xD", 0.01, 1.83, low=250, clean=8, tail=0.15, air=2)],
        "run": [quiet(T("eleven/meerkat_run_A9H7Nq", 0.23, 1.54, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/meerkat_chase_AD6yHB", 0.57, 2.05, low=250, clean=8, tail=0.15, air=2), T("eleven/meerkat_chase_MHZNTq", 0.00, 2.33, low=250, clean=8, tail=0.15, air=2), raw(T("eleven/meerkat_chase_pY8bvo", 0.09, 2.09, low=250, clean=8, tail=0.15, air=2))],
        "struggle": [raw(T("eleven/meerkat_rope_TagzCH", 0.47, 0.75, low=250, clean=8, tail=0.3, air=2)), T("eleven/meerkat_rope_mEPjKs", 0.49, 2.33, low=250, clean=8, tail=0.3, air=2), raw(T("eleven/meerkat_rope_ive0pG", 0.19, 2.69, low=250, clean=8, tail=0.3, air=2))],
        "eat": [T("eleven/meerkat_eat_RmEmbM", 0.19, 2.49, low=100, clean=8, tail=0.15, air=2), T("eleven/meerkat_eat_kfMlpG", 0.11, 2.06, low=100, clean=8, tail=0.15, air=2)],
        "drink": [T("eleven/meerkat_drink_UKirLe", 0.25, 2.31, low=100, clean=8, tail=0.15, air=2), T("eleven/meerkat_drink_WSwW5b", 0.00, 2.20, low=100, clean=8, tail=0.15, air=2)],
    },
    "KomodoDragon": {
        "idle": [raw(T("eleven/komododragon_idle_pAziBq", 0.03, 2.53, low=70, clean=8, tail=0.15, air=2)), raw(T("eleven/komododragon_idle_84woT4", 0.03, 2.89, low=70, clean=8, tail=0.15, air=2)), T("eleven/komododragon_idle_gaMZWL", 0.45, 1.01, low=70, clean=8, tail=0.15, air=2), T("eleven/komododragon_idle_RMifcf", 0.07, 2.59, low=70, clean=8, tail=0.15, air=2), raw(T("eleven/komododragon_idle_t1uAkh", 0.12, 2.85, low=70, clean=8, tail=0.1, air=2))],
        "run": [quiet(T("eleven/komododragon_run_KnqGiQ", 0.05, 2.90, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [raw(T("eleven/komododragon_chase_eboQ4g", 0.11, 0.79, low=70, clean=8, tail=0.15, air=2)), T("eleven/komododragon_chase_ChNYBr", 0.15, 1.09, low=70, clean=8, tail=0.15, air=2), store(9119302388, 0.7, 1.65, 1.28)],
        "struggle": [T("eleven/komododragon_rope_RquYuy", 0.11, 2.71, low=70, clean=8, tail=0.3, air=2), store(9119302835, 0.74, 2.45, 1.44), store(9119302136, 0.88, 2.5, 1.2)],
        "eat": [raw(T("eleven/komododragon_eat_INzLGY", 0.09, 2.40, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/komododragon_eat_P4YbS0", 0.25, 2.04, low=100, clean=8, tail=0.15, air=2))],
        "drink": [raw(T("eleven/komododragon_drink_pvwHcg", 0.17, 2.47, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/komododragon_drink_0YkpAA", 0.01, 2.45, low=100, clean=8, tail=0.15, air=2))],
    },
    "Jaguar": {
        "idle": [raw(T("eleven/jaguar_idle_bMOkIX", 0.07, 2.30, low=45, clean=8, tail=0.25, air=2)), T("eleven/jaguar_idle_ptqZIc", 0.08, 2.00, low=45, clean=8, tail=0.3, air=2), raw(T("eleven/jaguar_idle_z8dCOH", 0.21, 1.79, low=45, clean=8, tail=0.15, air=2)), raw(T("eleven/jaguar_idle_v1S0Fy", 0.03, 1.95, low=45, clean=8, tail=0.15, air=2)), raw(T("eleven/jaguar_idle_YSPUqt", 0.22, 1.40, low=45, clean=8, tail=0.4, air=2))],
        "run": [quiet(T("eleven/jaguar_run_vUbpKq", 0.00, 1.20, low=100, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/jaguar_run_vUbpKq", 0.00, 1.20, 0.96, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [raw(T("eleven/jaguar_chase_LAc8J6", 0.00, 2.31, low=45, clean=8, tail=0.15, air=2)), T("eleven/jaguar_chase_FnEkm4", 0.07, 2.63, low=45, clean=8, tail=0.15, air=2), T("eleven/jaguar_chase_kNXQB2", 0.07, 2.73, low=45, clean=8, tail=0.15, air=2)],
        "struggle": [T("eleven/jaguar_rope_MqpNT7", 0.11, 2.81, low=45, clean=8, tail=0.3, air=2), raw(T("eleven/jaguar_rope_NbLTaB", 0.01, 1.79, low=45, clean=8, tail=0.3, air=2)), raw(T("eleven/jaguar_rope_MyeaKP", 0.11, 1.67, low=45, clean=8, tail=0.3, air=2))],
        "eat": [raw(T("eleven/jaguar_eat_FNd27c", 0.09, 1.53, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/jaguar_eat_qH2ieq", 0.19, 2.21, low=100, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/jaguar_drink_aHgjQt", 0.05, 2.66, low=100, clean=8, tail=0.15, air=2)],
    },
    "Crocodile": {
        "idle": [T("alligator_hiss_002", 0.00, 1.46, low=120, clean=0, tail=0.05, air=0), raw(T("eleven/crocodile_idle_JbGE6i", 0.00, 1.63, low=45, clean=8, tail=0.15, air=2)), raw(T("eleven/crocodile_idle_gl08a5", 0.05, 1.95, low=45, clean=8, tail=0.15, air=2)), raw(T("eleven/crocodile_idle_LQuQk6", 0.03, 2.15, low=45, clean=8, tail=0.15, air=2))],
        "run": [quiet(T("eleven/crocodile_run_GBYLYO", 0.31, 2.11, low=40, clean=8, tail=0.12, air=2), 4)],
        "chase": [store(9114808824, 0.6, 2.0, 3.14), store(9114809008, 2.4, 4.4, 2.86), T("alligator_hiss_003", 0.00, 1.92, low=120, clean=0, tail=0.05, air=0)],
        "struggle": [store(9114808927, 1.8, 3.4, 2.28), store(9114809031, 2.6, 5.05, 2.6), T("alligator_growl", 0.00, 3.8, low=35, clean=0, tail=0.05, air=0)],
        "eat": [raw(T("eleven/crocodile_eat_Jqp4GN", 0.25, 2.63, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/crocodile_eat_lBGLz4", 0.23, 2.28, low=100, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/crocodile_drink_lP5man", 0.05, 2.04, low=100, clean=8, tail=0.15, air=2), raw(T("eleven/crocodile_drink_GRUNNB", 0.55, 2.87, low=100, clean=8, tail=0.15, air=2))],
    },
    "Hippo": {
        "idle": [T("eleven/hippo_idle_huLOoq", 0.37, 2.05, low=45, clean=8, tail=0.15, air=2), raw(T("eleven/hippo_idle_wQ3rZO", 0.25, 2.43, low=45, clean=8, tail=0.15, air=2)), raw(T("hippo_river", 6.54, 9.48, low=60, clean=8, tail=0.3)), raw(T("hippo_river", 21.46, 23.88, low=60, clean=8, tail=0.3)), T("hippopotamus_grunt_001", 0.00, 0.63, low=45, clean=0, tail=0.05, air=0)],
        "run": [quiet(T("eleven/hippo_run_Zhrun1", 0.03, 1.48, low=28, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/hippo_run_Zhrun1", 0.03, 1.48, 0.96, low=28, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/hippo_chase_7L0aSz", 0.07, 1.61, low=45, clean=8, tail=0.15, air=2), T("hippopotamus_grunt_002", 0.00, 0.7, low=45, clean=0, tail=0.05, air=0), T("eleven/hippo_chase_980rio", 0.23, 1.85, low=45, clean=8, tail=0.15, air=2)],
        "struggle": [raw(T("eleven/hippo_rope_IApl10", 0.49, 1.7, low=45, clean=8, tail=0.3, air=2)), T("eleven/hippo_rope_7iTDrm", 0.17, 2.27, low=45, clean=8, tail=0.3, air=2), raw(T("eleven/hippo_rope_rzCWpr", 0.61, 1.8, low=45, clean=8, tail=0.12, air=2))],
        "eat": [raw(T("eleven/hippo_eat_wtxQbI", 0.17, 2.27, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/hippo_eat_ZHsQxq", 0.15, 2.31, low=100, clean=8, tail=0.15, air=2))],
        "drink": [raw(T("eleven/hippo_drink_B5AhBe", 0.31, 2.73, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/hippo_drink_cRr9Hq", 0.09, 2.53, low=100, clean=8, tail=0.15, air=2))],
    },
    "GiantTortoise": {
        "idle": [T("eleven/gianttortoise_idle_JLuaMU", 0.19, 2.77, low=50, clean=8, tail=0.15, air=2), raw(T("eleven/gianttortoise_chase_kGF7XK", 0.11, 2.41, low=50, clean=8, tail=0.15, air=2)), raw(T("eleven/gianttortoise_chase_VVw14z", 0.43, 2.51, low=50, clean=8, tail=0.15, air=2)), raw(T("eleven/gianttortoise_idle_rJDwNf", 0.09, 1.47, low=50, clean=8, tail=0.15, air=2)), raw(T("eleven/gianttortoise_idle_mzZEJN", 0.13, 1.91, low=50, clean=8, tail=0.15, air=2))],
        "run": [quiet(T("eleven/gianttortoise_run_2fxPgN", 0.07, 1.60, low=100, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/gianttortoise_idle_lujgWC", 0.17, 2.35, low=50, clean=8, tail=0.15, air=2), T("eleven/gianttortoise_chase_e4MPHb", 0.17, 2.39, low=50, clean=8, tail=0.15, air=2), raw(T("eleven/gianttortoise_chase_qesCOV", 0.07, 2.03, low=50, clean=8, tail=0.15, air=2))],
        "struggle": [T("eleven/gianttortoise_idle_WIAymo", 0.17, 2.19, low=50, clean=8, tail=0.15, air=2), T("eleven/gianttortoise_idle_q7yW6P", 0.09, 2.67, low=50, clean=8, tail=0.15, air=2), raw(T("eleven/gianttortoise_rope_PEHnbD", 0.61, 2.11, low=50, clean=8, tail=0.3, air=2)), raw(T("eleven/gianttortoise_rope_5Y4OQI", 0.19, 2.87, low=50, clean=8, tail=0.3, air=2))],
        "eat": [raw(T("eleven/gianttortoise_eat_Vug4UD", 0.25, 2.61, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/gianttortoise_eat_fKSMoA", 0.27, 2.06, low=100, clean=8, tail=0.15, air=2))],
        "drink": [raw(T("eleven/gianttortoise_drink_EUhNb8", 0.01, 2.28, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/gianttortoise_drink_r2NUbW", 0.07, 2.55, low=100, clean=8, tail=0.15, air=2))],
    },
    "Anaconda": {  # no running sound: Alex doesn't want one for now
        "idle": [store(9119302978, 2.85, 5.95, 0.92), store(9119303369, 5.05, 6.9, 1.25), store(9119303232, 2.4, 4.75, 4.99), store(9119303378, 2.6, 5.0, 1.06), store(9119303167, 2.8, 5.2, 1.07), store(9119303478, 4.1, 6.3, 1.1), store(9119303156, 3.8, 5.9, 1.39)],
        "run": [],
        "chase": [store(9119300074, 0.42, 1.5, 1.4), store(9119300283, 0.15, 1.35, 2.25), store(9119302862, 2.87, 4.5, 0.84)],
        "struggle": [store(9119300024, 0, 1.2, 1.5), store(9119299892, 0, 1.1, 1.47), store(9119300025, 0.18, 0.8, 0.73)],
        "eat": [raw(T("eleven/anaconda_eat_ZaeatC", 0.13, 1.71, low=100, clean=8, tail=0.15, air=2)), raw(T("eleven/anaconda_eat_ZaeatA", 0.07, 1.83, low=100, clean=8, tail=0.15, air=2))],
        "drink": [T("eleven/anaconda_drink_TYYdDm", 0.11, 2.39, low=100, clean=8, tail=0.15, air=2), T("eleven/anaconda_drink_ZadrinkC", 0.00, 2.11, low=100, clean=8, tail=0.15, air=2)],
    },
    "Lion": {  # eating, drinking and running are still to be picked
        "idle": [store(9113971433, 0.04, 1.3, 1.66), store(9113971531, 0, 1.5, 1.94), store(9113971975, 0.05, 2.04, 2.82), store(9113972148, 0.03, 1.5, 1.95), store(9116309699, 0.02, 2.25, 0.81), store(9116309937, 0.1, 3.2, 0.57), store(9116310137, 0.9, 2.57, 0.98), store(9116310339, 0.15, 1.65, 0.48), store(9116296343, 0.38, 1.52, 3.29)],
        "run": [],
        "chase": [store(9116287624, 0.05, 2.05, 4.03), store(9116287926, 0.08, 2.1, 3.84), store(9116288334, 0.08, 2.1, 3.71), store(9116288098, 0.07, 1.1, 4.67), store(9116291139, 0.8, 1.52, 1.26), store(9116292118, 0, 1.48, 2.79)],
        "struggle": [store(9116303194, 0.1, 2.0, 1.16), store(9116303533, 0.33, 2.25, 0.99), store(9116303929, 0.73, 2.68, 0.69), store(9116293484, 0.13, 3.58, 1.34), store(9116293638, 0.28, 3.52, 1.02), store(9116293858, 0.38, 3.65, 1.18)],
        "eat": [],
        "drink": [],
    },
    "Elephant": {  # eating, drinking and running are still to be picked
        "idle": [store(9114298269, 0.03, 1.4, 3.88), store(9114298423, 1.78, 2.38, 1.28), store(9114299403, 0.03, 1.68, 0.67), store(9114299417, 0.92, 1.67, 0.79), store(9113173992, 0.1, 1.36, 0.48), store(9113174525, 0.52, 1.85, 2.47), store(9113174757, 0.33, 1.58, 0.43)],
        "run": [],
        "chase": [store(9114300941, 0.73, 1.32, 1.35), store(9114300941, 0.08, 0.38, 1.22), store(9114300941, 1.47, 1.82, 3.69)],
        "struggle": [store(9113172303, 0.84, 2.05, 1.36), store(9113172407, 0.14, 2.0, 0.57), store(9113172410, 0.68, 1.92, 1.84), store(9113172728, 0.38, 2.05, 0.73)],
        "eat": [],
        "drink": [],
    },
    "DireWolf": {  # eating, drinking and running are still to be picked
        "idle": [store(9120791804, 0.03, 0.62, 0.73), store(9120792224, 0.9, 1.56, 1.71), store(9120792954, 0.07, 0.53, 1.03), store(9120790529, 0.18, 2.62, 0.39), store(9120790553, 1.04, 4.37, 0.29)],
        "run": [],
        "chase": [store(9120790555, 0.05, 1.78, 1.44), store(9120790837, 0.08, 2.53, 3.13), store(9120790847, 0.15, 1.9, 1.65), store(9120791326, 0, 1.72, 3.3)],
        "struggle": [store(9120788137, 0.08, 2.26, 1.39), store(9120788992, 0.05, 2.82, 1.16), store(9120788662, 1.93, 4.2, 1.74), store(9120789029, 0.05, 2.22, 1.78)],
        "eat": [],
        "drink": [],
    },
}


def main():
    global untouched
    have = {}
    if os.path.exists(OUT):
        have = {m[2]: m[1] for m in re.finditer(r"^(\t(\w+) = \{\n.*?^\t\},)$", open(OUT).read(), re.S | re.M)}
    make_these = sys.argv[1:] or [s for s in ANIMALS if s not in have]
    lines = ["--!strict",
             "-- Made by assets/audio/make_animal_audio.py; change it there. Where each sound of an animal is",
             "-- in its file, in seconds: { from, to }. The files' ids are in Shared/Chase/SoundIds.luau, by species.",
             "-- With four it is in a recording in Roblox's store instead: { from, to, its id there, volume }.",
             "-- The ones for running go round and round: one place is a loop.",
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
                if isinstance(make, tuple):
                    places.append("{ %.3f, %.3f, %d, %.2f }" % (make[1], make[2], make[0], make[3]))
                    continue
                untouched = getattr(make, "untouched", False)
                x = make()
                if kind == "run":
                    x = loop(x)
                x = level(x, LOUD[kind] + getattr(make, "db", 0))
                places.append("{ %.3f, %.3f }" % (at / SR, (at + len(x)) / SR + (0 if kind == "run" else SPARE)))
                whole += [x, gap]
                at += len(x) + len(gap)
            lines.append("\t\t%s = { %s }," % (kind, ", ".join(places)))
        lines.append("\t},")
        if len(whole) == 1:
            print("%-8s only from the store: no file" % species)
            continue
        wav = write_wav("animal_%s.wav" % species.lower(), np.concatenate(whole))
        if to_ogg(wav):
            os.remove(wav)
        print("%-8s %.1f s" % (species, at / SR))
    lines.append("} :: { [string]: { [string]: { { number } } } }")
    with open(OUT, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
