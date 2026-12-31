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
        wav = write_wav("animal_%s.wav" % species.lower(), np.concatenate(whole))
        if to_ogg(wav):
            os.remove(wav)
        print("%-8s %.1f s" % (species, at / SR))
    lines.append("} :: { [string]: { [string]: { { number } } } }")
    with open(OUT, "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
