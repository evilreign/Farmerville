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
        "run": [quiet(T("eleven/frog_run_91mTpF", 0.21, 1.46, low=150, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/frog_run_t7PnBv", 0.09, 1.48, low=150, clean=8, tail=0.12, air=2), 2)],
        "chase": [lambda: row([0.27], R(0, 1.12), R(1, 1.12), R(2, 1.15)), lambda: row([0.25], R(3, 1.15), R(4, 1.18)), lambda: row([0.24, 0.3], R(5, 1.15), R(2, 1.12), R(0, 1.18), R(4, 1.15))],
        "struggle": [lambda: row([0.2], R(1, 1.25), R(3, 1.3)), lambda: row([0.18], R(4, 1.3), R(0, 1.28), R(2, 1.32)), T("ribbits", 3.94, 4.55, 1.35, low=80)],
        "eat": [T("eleven/frog_eat_Vs7FfQ", 0.05, 0.17, low=150, clean=8, tail=0.4, air=2), T("eleven/frog_eat_YkiuTi", 0.07, 0.21, low=150, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/frog_drink_sU68HH", 0.11, 0.55, low=150, clean=8, tail=0.4, air=2), T("eleven/frog_drink_r71k9w", 0.07, 0.63, low=150, clean=8, tail=0.4, air=2), T("eleven/frog_drink_AQ2DjI", 0.09, 0.67, low=150, clean=8, tail=0.4, air=2)],
    },
    "Duck": {
        "idle": [T("duck_sweden", 5.05, 6.05, low=300), T("duck_farm", 5.84, 6.1, low=300), T("duck_female", 2.55, 5.72, low=300), T("duck_sweden", 3.77, 4.05, low=300), T("mallard", 13.8, 14.12, low=500)],
        "run": [quiet(T("eleven/duck_run_FQasWR", 0.15, 1.32, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/duck_run_SDowSh", 0.11, 1.58, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/duck_run_PXsy9X", 0.11, 1.22, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("mallard", 10.38, 11.23, low=500), T("mallard", 9.34, 10.63, low=500), T("mallard", 12.65, 13.50, 1.05, low=500), T("mallard", 8.34, 9.08, 1.05, low=500)],
        "struggle": [T("mallard", 12.65, 13.5, 1.12, low=500), T("mallard", 10.94, 11.75, 1.1, low=500), T("mallard", 9.87, 10.63, 1.12, low=500)],
        "eat": [M("duck_eating", 5.0, 5.5), M("duck_eating", 12.0, 12.5), M("duck_eating", 20.0, 20.5)],
        "drink": [T("eleven/duck_drink_bsk87l", 0.01, 1.58, low=200, clean=8, tail=0.4, air=2), T("eleven/duck_drink_L2du8a", 0.05, 1.48, low=200, clean=8, tail=0.4, air=2), T("eleven/duck_drink_Vd9RdF", 0.03, 1.30, low=200, clean=8, tail=0.4, air=2)],
    },
    "Chicken": {
        "idle": [T("hen", 1.26, 1.70), T("hen", 2.86, 3.22), T("hen", 4.72, 5.20), T("hen", 6.42, 7.83), T("hen", 8.0, 9.3)],
        "run": [quiet(T("eleven/chicken_run_MJkLu7", 0.05, 1.36, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/chicken_run_DjA6Jv", 0.09, 1.56, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("hen_alarm", 0.28, 0.88, 1.05), T("hen_alarm", 4.48, 5.79, 1.05), T("hen_alarm", 15.08, 16.45, 1.05), T("hen_squawk", 7.78, 8.55, 1.05, tail=0.45)],
        "struggle": [T("hen_alarm", 7.27, 8.05, 1.12), T("hen_alarm", 9.24, 9.97, 1.15), T("hen_squawk", 2.80, 3.32, 1.15, tail=0.4), T("hen_alarm", 17.57, 18.33, 1.15)],
        "eat": [T("eleven/chicken_eat_qpOpTd", 0.00, 1.16, low=200, clean=8, tail=0.4, air=2), T("eleven/chicken_eat_ZN2ojZ", 0.07, 1.48, low=200, clean=8, tail=0.4, air=2), T("eleven/chicken_eat_yZL9Nc", 0.07, 1.54, low=200, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/chicken_drink_Cc847p", 0.09, 1.66, low=200, clean=8, tail=0.4, air=2), T("eleven/chicken_drink_9IL0fL", 0.13, 1.61, low=200, clean=8, tail=0.4, air=2), T("eleven/chicken_drink_Q89u14", 0.19, 1.75, low=200, clean=8, tail=0.4, air=2)],
    },
    "Rabbit": {
        "idle": [T("rabbit", 19.97, 21.46), T("rabbit", 21.64, 22.66), quiet(T("rabbit", 36.96, 37.33), -3)],
        "run": [quiet(T("eleven/rabbit_run_9XoCe0", 0.29, 1.42, low=160, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/rabbit_run_h53WT1", 0.23, 1.48, low=160, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/rabbit_run_Qwouuq", 0.15, 1.26, low=160, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("rabbit", 32.93, 35.22), T("rabbit", 19.97, 21.46, 1.12), T("rabbit", 21.64, 22.66, 1.12)],
        "struggle": [T("rabbit", 32.93, 35.22, 1.18), T("rabbit", 19.97, 21.46, 1.22)],
        "eat": [M("rabbit_eating", 12.6, 13.2), M("rabbit_eating", 14.6, 15.2), M("rabbit_eating", 30.0, 30.6)],
        "drink": [M("rabbit_drinking", 8.0, 8.8), M("rabbit_drinking", 14.0, 14.8), M("rabbit_drinking", 20.0, 20.8)],
    },
    "Turkey": {
        "idle": [T("turkey_close", 0.13, 1.2, tail=0.12), T("turkey1", 0, 0.78), T("turkey4", 0.08, 1.99, tail=0.15), T("turkey2", 0, 0.86, tail=0.15)],
        "run": [quiet(T("eleven/turkey_run_ouPn9F", 0.13, 1.24, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/turkey_run_FlPYpa", 0.13, 1.56, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/turkey_run_znb9ep", 0.15, 1.58, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("turkey_close", 0.13, 1.2, 1.08, tail=0.12), T("turkey3", 0, 0.86, 1.08, tail=0.15), T("turkey6", 0, 0.96, 1.12, tail=0.15)],
        "struggle": [T("turkey6", 0, 0.96, 1.2, tail=0.15), T("turkey3", 0, 0.86, 1.2, tail=0.15), T("turkey1", 0, 0.78, 1.18)],
        "eat": [T("eleven/turkey_eat_SQi5av", 0.43, 1.69, low=200, clean=8, tail=0.4, air=2), T("eleven/turkey_eat_riWiuz", 0.29, 1.47, low=200, clean=8, tail=0.4, air=2), T("eleven/turkey_eat_mD40OO", 0.15, 1.63, low=200, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/turkey_drink_9J8sc5", 0.09, 1.57, low=200, clean=8, tail=0.4, air=2), T("eleven/turkey_drink_koVLAZ", 0.15, 1.67, low=200, clean=8, tail=0.4, air=2), T("eleven/turkey_drink_ZgChBu", 0.17, 1.35, low=200, clean=8, tail=0.4, air=2)],
    },
    # Zone 2
    "Sheep": {
        "idle": [T("sheep_bleat", 22.98, 24.01, 0.93), T("sheep_shetland", 2.58, 3.34), T("sheep_norway", 0.02, 1.72, tail=0.1), T("sheep_dairy", 0.02, 1.20, tail=0.12)],
        "run": [quiet(T("eleven/sheep_run_4Pn9kf", 0.17, 1.64, low=170, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/sheep_run_2KLIf6", 0.11, 1.56, low=170, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("sheep_bleat", 6.72, 7.72), T("sheep_bleat", 22.98, 24.01), T("sheep_shetland", 0.22, 1.66, 1.08), T("sheep_dairy", 0.02, 1.20, 1.12, tail=0.12)],
        "struggle": [T("sheep_shetland", 2.58, 3.34, 1.15), T("sheep_bleat", 6.72, 7.72, 1.12)],
        "eat": [T("eleven/sheep_eat_ZBUwoE", 0.21, 1.47, low=170, clean=8, tail=0.4, air=2), T("eleven/sheep_eat_EKy8yX", 0.43, 1.67, low=170, clean=8, tail=0.4, air=2), T("eleven/sheep_eat_h9MJYD", 0.21, 1.66, low=170, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/sheep_drink_H7bQOP", 0.11, 1.40, low=170, clean=8, tail=0.4, air=2), T("eleven/sheep_drink_fVj6nK", 0.11, 1.46, low=170, clean=8, tail=0.4, air=2), T("eleven/sheep_drink_2GulS1", 0.15, 1.62, low=170, clean=8, tail=0.4, air=2)],
    },
    "Goat": {
        "idle": [T("goat_farm", 39.63, 40.57), T("goat1", 0.05, 0.67), T("goat_buck", 0.12, 1.4, tail=0.1), T("goat_farm", 4.75, 5.66), T("goat_kid", 0.33, 0.75), T("goat_kid", 3.23, 3.73)],
        "run": [quiet(T("eleven/goat_run_gAZdDE", 0.09, 1.20, low=230, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/goat_run_7jSB4d", 0.25, 1.42, low=230, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/goat_run_VN5zsR", 0.37, 1.82, low=230, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("goat_close", 2.12, 2.90, 1.05), T("goat_kid", 1.44, 2.10), T("goat_buck", 0.12, 0.84, 1.1, tail=0.15), T("goat_kid", 4.95, 5.39, 1.08)],
        "struggle": [T("goat_kid", 4.95, 5.39), T("goat_kid", 6.17, 6.70), T("goat1", 0.09, 0.67, 1.25)],
        "eat": [T("eleven/goat_eat_PTf3rl", 0.23, 1.64, low=230, clean=8, tail=0.4, air=2), T("eleven/goat_eat_KTyTOc", 0.17, 1.64, low=230, clean=8, tail=0.4, air=2), T("eleven/goat_eat_CYXUgT", 0.15, 1.62, low=230, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/goat_drink_p6PpZW", 0.11, 1.50, low=230, clean=8, tail=0.4, air=2), T("eleven/goat_drink_xKv7hq", 0.01, 1.56, low=230, clean=8, tail=0.4, air=2), T("eleven/goat_drink_ymuRf8", 0.15, 1.73, low=230, clean=8, tail=0.4, air=2)],
    },
    "Pig": {
        "idle": [T("pig_drinking", 0.02, 1.46, low=90), T("pig2", 0.05, 0.66, low=90), T("pig3", 0.05, 0.27, low=90, tail=0.1), T("pig_drinking", 13.96, 16.05, low=90), T("pig_eating", 7.85, 8.45, low=90)],
        "run": [quiet(T("eleven/pig_run_DLepUV", 0.09, 1.34, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/pig_run_MhbuTG", 0.00, 1.40, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/pig_run_ptaSwE", 0.19, 1.58, low=120, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("pig_fair", 11.18, 12.5, tail=0.15), T("pig_fair", 4.98, 5.75, tail=0.15), T("pig_angry", 1.58, 1.97, low=90), T("pig_fair", 6.14, 6.87, tail=0.15)],
        "struggle": [T("pig_fair", 17.77, 18.42), T("pig_angry", 2.31, 3.18, low=90), T("pig_fair", 0.13, 2.35)],
        "eat": [M("pig_eating", 0.80, 1.35, low=90), M("pig_eating", 4.35, 5.00, low=90), M("pig_eating", 7.80, 8.70, low=90)],
        "drink": [M("pig_drinking", 6.6, 7.6, low=90), M("pig_drinking", 10.2, 11.3, low=90)],
    },
    "Llama": {
        "idle": [quiet(T("eleven/llama_idle_9iaAC3", 0.05, 1.89, low=120, clean=8, tail=0.12, air=2), -2), quiet(T("eleven/llama_idle_dovpfM", 0.07, 1.89, low=120, clean=8, tail=0.12, air=2), -2), quiet(T("eleven/llama_idle_WYBpCt", 0.13, 1.81, low=120, clean=8, tail=0.12, air=2), -2)],
        "run": [quiet(T("eleven/llama_run_INQAw9", 0.09, 1.38, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/llama_run_7Hx3ze", 0.07, 1.36, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/llama_run_79hGWH", 0.17, 1.40, low=120, clean=8, tail=0.12, air=2), 4)],
        "chase": [T("eleven/llama_chase_Ygh6wI", 0.05, 2.15, low=120, clean=8, tail=0.12, air=2), T("eleven/llama_chase_nMkoBM", 0.15, 2.35, low=120, clean=8, tail=0.12, air=2), T("eleven/llama_chase_DTYhyn", 0.17, 2.07, low=120, clean=8, tail=0.12, air=2)],
        "struggle": [T("eleven/llama_rope_2QpgzM", 0.05, 1.37, low=120, clean=8, tail=0.12, air=2), T("eleven/llama_rope_DB9xv9", 0.11, 1.77, low=120, clean=8, tail=0.12, air=2), T("eleven/llama_rope_9guAw3", 0.23, 1.41, low=120, clean=8, tail=0.12, air=2)],
        "eat": [T("eleven/llama_eat_UrKbfa", 0.07, 1.28, low=120, clean=8, tail=0.4, air=2), T("eleven/llama_eat_L4sAEo", 0.05, 1.18, low=120, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/llama_drink_qLeCnb", 0.15, 1.44, low=120, clean=8, tail=0.4, air=2), T("eleven/llama_drink_UiHv0W", 0.13, 1.70, low=120, clean=8, tail=0.4, air=2), T("eleven/llama_drink_BeITqM", 0.03, 1.39, low=120, clean=8, tail=0.4, air=2)],
    },
    "Donkey": {
        "idle": [T("donkey_happy", 0.1, 2.66, tail=0.15), T("donkey3", 3.05, 5.34), T("donkey_meadow", 0.0, 1.52, tail=0.1)],
        "run": [quiet(T("eleven/donkey_run_BA9oMR", 0.07, 1.24, low=110, clean=8, tail=0.12, air=2), 5), quiet(T("eleven/donkey_run_Wo1iuJ", 0.09, 1.34, low=110, clean=8, tail=0.12, air=2), 5), quiet(T("eleven/donkey_run_kyOY4u", 0.09, 1.34, low=110, clean=8, tail=0.12, air=2), 5)],
        "chase": [T("donkey_happy", 0.1, 2.66, 1.06, tail=0.15), T("donkey2", 0.32, 3.6, tail=0.15), T("donkey_tree", 0.02, 1.3), T("donkey3", 3.05, 5.34, 1.08)],
        "struggle": [T("donkey_happy", 0.1, 2.66, 1.14, tail=0.15), T("donkey_tree", 2.5, 4.25, 1.05), T("donkey2", 0.32, 1.45, 1.1, tail=0.1)],
        "eat": [M("horse_eating", 13.2, 14.1, 1.08), M("horse_eating", 18.9, 19.8, 1.08), M("horse_eating", 21.3, 22.2, 1.08)],
        "drink": [T("eleven/horse_drink_tpFWkO", 0.01, 1.52, 1.08, low=80, clean=8, tail=0.4, air=2), T("eleven/horse_drink_q1VpBN", 0.15, 1.48, 1.08, low=80, clean=8, tail=0.4, air=2)],
    },
    "Emu": {
        "idle": [T("emu", 0.06, 0.38, low=60, clean=24, tail=0.05), lambda: row([0.62], T("emu", 0.06, 0.38, 0.95, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 0.9, low=60, clean=24, tail=0.05)), quiet(T("eleven/emu_idle_QmeU34", 0.05, 2.33, low=60, clean=8, tail=0.12, air=2), -2)],
        "run": [quiet(T("eleven/emu_run_zv7CXV", 0.00, 1.22, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/emu_run_Fr2tkL", 0.00, 1.20, low=120, clean=8, tail=0.12, air=2), 4), quiet(T("eleven/emu_run_QbyYZe", 0.05, 1.28, low=120, clean=8, tail=0.12, air=2), 4)],
        "chase": [lambda: row([0.42], T("emu", 0.06, 0.38, 1.1, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.15, low=60, clean=24, tail=0.05)), T("eleven/emu_chase_UWuV85", 0.11, 1.89, low=60, clean=8, tail=0.12, air=2), T("eleven/emu_chase_VNeaib", 0.05, 1.89, low=60, clean=8, tail=0.12, air=2)],
        "struggle": [lambda: row([0.36], T("emu", 0.06, 0.38, 1.12, low=60, clean=24, tail=0.05), T("emu", 0.06, 0.38, 1.2, low=60, clean=24, tail=0.05)), T("eleven/emu_rope_q7BPeQ", 0.11, 1.87, low=60, clean=8, tail=0.12, air=2), T("eleven/emu_rope_SbGUb8", 0.09, 1.79, low=60, clean=8, tail=0.12, air=2)],
        "eat": [T("eleven/emu_eat_E22EZv", 0.09, 1.28, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_eat_HPJoDo", 0.17, 1.61, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_eat_XNPsFO", 0.09, 1.38, low=60, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/emu_drink_0gtGOa", 0.01, 1.11, low=60, clean=8, tail=0.4, air=2), T("eleven/emu_drink_KJZGqf", 0.01, 1.33, low=60, clean=8, tail=0.4, air=2)],
    },
    "Cow": {
        "idle": [T("cow_france", 0.22, 2.30, low=80), T("../cow_moos", 0.75, 1.92, low=80, tail=0.36), T("../cow_moos", 3.60, 4.78, low=80, tail=0.36), T("../cow_moos", 6.10, 7.48, low=80, tail=0.36), T("cow_field", 3.30, 4.86, low=120)],
        "run": [quiet(T("bull_running", 0.95, 2.14, 1.05, low=70, tail=0.05), 4), quiet(T("bull_running", 2.17, 3.34, 1.05, low=70, tail=0.05), 4), quiet(T("bull_running", 3.36, 4.55, 1.05, low=70, tail=0.05), 4)],
        "chase": [T("cow_calf", 0.50, 2.28, low=90), T("cow_close", 0.90, 2.74, 1.05, low=90), T("cow_field", 7.15, 9.26, 1.05, low=120), T("cow_calf", 3.16, 4.36, low=90)],
        "struggle": [T("cow_calf", 4.56, 5.19, low=90), T("cow_close", 1.30, 2.74, 1.1, low=90), T("../cow_moos", 10.00, 11.02, 1.14, low=90, tail=0.36)],
        "eat": [M("cow_eating", 3.6, 4.5), M("cow_eating", 8.2, 9.1), M("cow_eating", 12.3, 13.2)],
        "drink": [T("eleven/buffalo_drink_wp8wom", 0.03, 1.48, 1.12, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_drink_I7ARkB", 0.05, 1.62, 1.12, low=70, clean=8, tail=0.4, air=2)],
    },
    "Horse": {
        "idle": [quiet(T("horse_nicker", 0.3, 1.18, low=70), -3), T("pony_neigh", 0.17, 1.19), quiet(T("horse_nicker", 1.55, 2.55, low=70), -3), T("horse_whinny1", 10.77, 12.38)],
        "run": [quiet(T("horse_gallop", 0.60, 1.57, low=60, tail=0.05), 6), quiet(T("horse_gallop", 1.10, 2.04, low=60, tail=0.05), 6), quiet(T("horse_gallop", 0.60, 2.04, low=60, tail=0.05), 6)],
        "chase": [T("horse_neigh", 5.05, 7.0), T("horse_whinny4", 1.3, 3.21), T("horse_barn", 3.36, 5.32), T("horse_whinny2", 0.11, 1.82, tail=0.12)],
        "struggle": [T("horse_short", 0.14, 1.25, tail=0.12), T("horse_barn", 5.48, 6.75), T("horse_whinny2", 0.11, 1.82, 1.1, tail=0.12), T("pony_neigh", 0.17, 1.19, 1.12)],
        "eat": [M("horse_eating", 13.2, 14.1), M("horse_eating", 18.9, 19.8), M("horse_eating", 21.3, 22.2)],
        "drink": [T("eleven/horse_drink_tpFWkO", 0.01, 1.52, low=80, clean=8, tail=0.4, air=2), T("eleven/horse_drink_GpH93f", 0.00, 1.44, low=80, clean=8, tail=0.4, air=2), T("eleven/horse_drink_q1VpBN", 0.15, 1.48, low=80, clean=8, tail=0.4, air=2)],
    },
    "Ostrich": {
        "idle": [T("eleven/ostrich_idle_sbcJDp", 0.39, 1.57, low=80, clean=8, tail=0.12, air=2), T("eleven/ostrich_idle_18Zsbp", 0.25, 1.75, low=80, clean=8, tail=0.12, air=2), T("eleven/ostrich_idle_aBwthf", 0.23, 1.67, low=80, clean=8, tail=0.12, air=2)],
        "run": [quiet(T("eleven/ostrich_run_zUUJ9d", 0.25, 1.62, low=150, clean=8, tail=0.12, air=2), 5), quiet(T("eleven/ostrich_run_garv36", 0.00, 1.36, low=150, clean=8, tail=0.12, air=2), 5), quiet(T("eleven/ostrich_run_ZBeciQ", 0.01, 1.20, low=150, clean=8, tail=0.12, air=2), 5)],
        "chase": [T("ostrich", 0.04, 0.4, tail=0.04), T("eleven/ostrich_chase_qfsAgr", 0.07, 1.77, low=80, clean=8, tail=0.12, air=2), T("eleven/ostrich_chase_arOcMr", 0.05, 1.79, low=80, clean=8, tail=0.12, air=2)],
        "struggle": [T("eleven/ostrich_rope_gOcySs", 0.07, 1.93, low=80, clean=8, tail=0.12, air=2), T("eleven/ostrich_rope_9HBZ9F", 0.07, 1.75, low=80, clean=8, tail=0.12, air=2), T("eleven/ostrich_rope_aX7j5S", 0.09, 1.89, low=80, clean=8, tail=0.12, air=2)],
        "eat": [T("eleven/ostrich_eat_7ewi8h", 0.15, 1.58, low=80, clean=8, tail=0.4, air=2), T("eleven/ostrich_eat_kemjyn", 0.19, 1.66, low=80, clean=8, tail=0.4, air=2), T("eleven/ostrich_eat_ewaWGt", 0.09, 1.56, low=80, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/ostrich_drink_FLOhLh", 0.00, 0.89, low=80, clean=8, tail=0.4, air=2), T("eleven/ostrich_drink_qzVVlg", 0.11, 1.25, low=80, clean=8, tail=0.4, air=2)],
    },
    "Buffalo": {
        "idle": [quiet(T("buffalo_water", 0.99, 1.25, 0.85, low=80), -4), T("buffalo_milking", 0.74, 1.98, 0.82, low=80), quiet(T("buffalo_water", 0.24, 0.62, low=80), -4), T("bison", 20.45, 21.85, low=60), T("bison", 23.05, 24.75, low=60)],
        "run": [quiet(T("bull_running", 0.95, 2.14, 0.8, low=35, tail=0.05, bass=10), 9), quiet(T("bull_running", 2.17, 3.34, 0.8, low=35, tail=0.05, bass=10), 9), quiet(T("bull_running", 3.36, 4.55, 0.8, low=35, tail=0.05, bass=10), 9)],
        "chase": [T("bison", 6.10, 7.35, low=60), T("buffalo_milking", 0.74, 1.98, 0.95, low=80), T("bison", 9.62, 10.80, low=60), T("bison", 26.15, 27.95, 1.05, low=60)],
        "struggle": [T("bison", 9.62, 10.80, 1.12, low=60), T("bison", 6.10, 7.35, 1.12, low=60), T("buffalo_water", 0.24, 0.62, 0.9, low=80)],
        "eat": [T("eleven/buffalo_eat_g5iQEY", 0.09, 1.55, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_eat_eSX8k3", 0.09, 1.34, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_eat_aOm5Bl", 0.11, 1.24, low=70, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/buffalo_drink_wp8wom", 0.03, 1.48, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_drink_I7ARkB", 0.05, 1.62, low=70, clean=8, tail=0.4, air=2), T("eleven/buffalo_drink_BjHJjC", 0.03, 1.54, low=70, clean=8, tail=0.4, air=2)],
    },
    "TreeFrog": {
        "idle": [T("treefrog_gray", 0.96, 1.41, low=700, tail=0.15), T("treefrog_highland", 2.17, 2.7, low=1200, clean=20, tail=0.15), T("treefrog_gray", 2.8, 3.23, low=700, tail=0.15), T("treefrog_highland", 14.41, 15.03, low=1200, clean=20, tail=0.15), T("treefrog_trill", 1.55, 3.54, low=900, clean=20, tail=0.15)],
        "run": [quiet(T("eleven/treefrog_run_JdvnVD", 0.15, 1.60, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/treefrog_run_i39uO3", 0.25, 1.70, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/treefrog_run_bhh7Oe", 0.25, 1.72, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("treefrog_highland", 27.7, 28.46, 1.12, low=1200, clean=20, tail=0.15), T("treefrog_gray", 0.96, 1.41, 1.15, low=700, tail=0.15), T("treefrog_highland", 10.88, 11.51, 1.18, low=1200, clean=20, tail=0.15)],
        "struggle": [T("treefrog_highland", 2.17, 2.7, 1.3, low=1200, clean=20, tail=0.15), T("treefrog_gray", 2.8, 3.23, 1.25, low=700, tail=0.15), T("treefrog_highland", 14.41, 15.03, 1.3, low=1200, clean=20, tail=0.15)],
        "eat": [T("eleven/treefrog_eat_1czFbp", 0.17, 1.60, low=200, clean=8, tail=0.4, air=2), T("eleven/treefrog_eat_bJxwJg", 0.01, 1.47, low=200, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/frog_drink_r71k9w", 0.07, 0.63, 1.2, low=150, clean=8, tail=0.4, air=2), T("eleven/frog_drink_AQ2DjI", 0.09, 0.67, 1.2, low=150, clean=8, tail=0.4, air=2)],
    },
    "Toucan": {
        "idle": [T("toucan_close", 2.77, 3.52, low=600), T("toucan_chestnut", 5.22, 6.1, low=700), T("toucan_close", 17.0, 18.33, low=600), T("toucan_chestnut", 7.87, 8.68, low=700)],
        "run": [T("duck_wings", 0.55, 1.45, 1.12, low=350, tail=0.12), T("duck_wings", 0.85, 1.75, 1.12, low=350, tail=0.12), quiet(T("eleven/toucan_run_OKx7h5", 0.41, 1.91, low=120, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("toucan_close", 8.73, 11.18, 1.05, low=600), T("toucan_close", 13.9, 15.65, 1.08, low=600), T("toucan_close", 0.4, 1.72, 1.1, low=600), lambda: row([0.4], T("toucan_chestnut", 12.84, 13.07, 1.08, low=700), T("toucan_chestnut", 8.46, 8.68, 1.1, low=700), T("toucan_chestnut", 12.84, 13.07, 1.12, low=700))],
        "struggle": [T("toucan_close", 26.3, 27.65, 1.15, low=600), T("toucan_close", 19.92, 20.66, 1.15, low=600)],
        "eat": [T("eleven/toucan_eat_yLok5v", 0.30, 1.08, low=200, clean=8, tail=0.12, air=2), T("eleven/toucan_eat_yLok5v", 1.20, 1.90, low=200, clean=8, tail=0.12, air=2)],
        "drink": [T("eleven/toucan_drink_KGBHZp", 0.01, 0.69, low=120, clean=8, tail=0.4, air=2), T("eleven/toucan_drink_2VfjbN", 0.09, 0.95, low=120, clean=8, tail=0.4, air=2), T("eleven/toucan_drink_eJFaOI", 0.01, 1.01, low=120, clean=8, tail=0.4, air=2)],
    },
    "Koala": {
        "idle": [T("koala2", 11.95, 14.4, low=70), T("koala1", 3.6, 4.95, low=80, high=2300), T("koala2", 26.9, 29.92, low=70), T("koala_grunts", 1.12, 2.78, low=80, tail=0.12)],
        "run": [quiet(T("eleven/koala_run_n6V6fx", 0.03, 1.24, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/koala_run_I3EL3A", 0.27, 1.66, low=200, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/koala_run_ecykkg", 0.13, 1.50, low=200, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("koala2", 2.14, 4.1, low=120), T("koala2", 4.1, 6.22, low=120), T("koala1", 7.8, 10.4, 1.05, low=80, high=2300)],
        "struggle": [T("koala2", 2.9, 4.1, 1.1, low=120), T("koala2", 4.9, 6.22, 1.08, low=120)],
        "eat": [T("eleven/koala_eat_T4Weas", 0.13, 1.40, low=120, clean=8, tail=0.4, air=2), T("eleven/koala_eat_yTbb5I", 0.15, 1.52, low=120, clean=8, tail=0.4, air=2), T("eleven/koala_eat_xxnbPR", 0.07, 1.22, low=120, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/koala_drink_Qt3Sew", 0.07, 1.32, low=120, clean=8, tail=0.4, air=2), T("eleven/koala_drink_Pjjq4A", 0.07, 1.34, low=120, clean=8, tail=0.4, air=2), T("eleven/koala_drink_oaOvuO", 0.11, 1.48, low=120, clean=8, tail=0.4, air=2)],
    },
    # No recording of a sloth was found that a game may use, so all of it is made with ElevenLabs.
    "Sloth": {
        "idle": [quiet(T("eleven/sloth_idle_EJ2YLt", 0.09, 1.65, low=120, clean=8, tail=0.12, air=2), -3), quiet(T("eleven/sloth_idle_C4femw", 0.11, 0.87, low=120, clean=8, tail=0.12, air=2), -3), quiet(T("eleven/sloth_idle_U133PQ", 0.17, 1.59, low=120, clean=8, tail=0.12, air=2), -3)],
        "run": [quiet(T("eleven/sloth_run_ySKklL", 0.27, 1.63, low=120, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/sloth_run_MpT2G6", 0.21, 1.49, low=120, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/sloth_run_fEDg2S", 0.13, 1.36, low=120, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("eleven/sloth_chase_p0aQlB", 0.15, 1.49, low=120, clean=8, tail=0.12, air=2), T("eleven/sloth_chase_poGbTc", 0.31, 1.57, low=120, clean=8, tail=0.12, air=2), T("eleven/sloth_chase_bMgzCz", 0.17, 1.67, low=120, clean=8, tail=0.12, air=2)],
        "struggle": [T("eleven/sloth_rope_hdbXRr", 0.19, 1.73, low=120, clean=8, tail=0.12, air=2), T("eleven/sloth_rope_fXrteS", 0.37, 1.57, low=120, clean=8, tail=0.12, air=2), T("eleven/sloth_rope_FsJf7h", 0.17, 1.55, low=120, clean=8, tail=0.12, air=2)],
        "eat": [T("eleven/sloth_eat_6HqJeC", 0.13, 1.56, low=120, clean=8, tail=0.4, air=2), T("eleven/sloth_eat_bdyU9r", 0.15, 1.32, low=120, clean=8, tail=0.4, air=2), T("eleven/sloth_eat_2Oog3U", 0.09, 1.52, low=120, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/sloth_drink_oswbDy", 0.09, 1.19, low=120, clean=8, tail=0.4, air=2), T("eleven/sloth_drink_lTsPlI", 0.09, 1.65, low=120, clean=8, tail=0.4, air=2)],
    },
    # Only the moments where one lemur calls alone.
    "Lemur": {
        "idle": [T("lemur_group", 1.1, 1.62, low=300, tail=0.12), T("lemur_group", 5.3, 6.1, low=300, tail=0.3), T("lemur_group", 6.8, 7.3, low=300, tail=0.15)],
        "run": [quiet(T("eleven/lemur_run_UJmEjE", 0.11, 1.58, low=120, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/lemur_run_tYziuq", 0.09, 1.26, low=120, clean=8, tail=0.12, air=2), 2), quiet(T("eleven/lemur_run_TCxShh", 0.09, 1.42, low=120, clean=8, tail=0.12, air=2), 2)],
        "chase": [T("lemur_group", 6.8, 7.3, 1.06, low=300, tail=0.15), T("lemur_group", 1.1, 1.62, 1.06, low=300, tail=0.12), T("lemur_group", 2.36, 2.95, 1.04, low=300, tail=0.2)],
        "struggle": [T("lemur_group", 6.8, 7.3, 1.1, low=300, tail=0.15), T("lemur_group", 5.3, 6.1, 1.1, low=300, tail=0.3)],
        "eat": [T("eleven/lemur_eat_X1iFu8", 0.15, 1.58, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_eat_c41O93", 0.29, 1.67, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_eat_a0foy4", 0.15, 1.62, low=120, clean=8, tail=0.4, air=2)],
        "drink": [T("eleven/lemur_drink_ryoXGI", 0.05, 1.60, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_drink_FiFSrs", 0.01, 1.56, low=120, clean=8, tail=0.4, air=2), T("eleven/lemur_drink_xjCXrA", 0.09, 1.64, low=120, clean=8, tail=0.4, air=2)],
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
