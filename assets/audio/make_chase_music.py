#!/usr/bin/env python3
"""Cut the two tunes of the wild animal chase and the jingle of a catch (Alex asked for them, 2027-01-02).

The takes in recordings/chase/ were made with ElevenLabs Music from Alex's paid plan (see
recordings/SOURCES.md). This evens out their loudness, cuts off the silence in front, and makes
the tunes loop on the beat.

Outputs (in the same folder as this script):
    chase_music.ogg     bluegrass, loops without a seam; 150 beats a minute, so a bar is 1.6 s
    chase_music2.ogg    spaghetti western, the same speed and length
    catch_jingle.ogg    the jingle

    pip install numpy      (and ffmpeg on PATH)
    python3 assets/audio/make_chase_music.py [OUTPUT FOLDER]
"""

import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TAKES = os.path.join(HERE, "recordings", "chase")
SR = 44100
BAR = 1.6  # seconds
TUNES = {"bluegrass": (0.0, 24), "spaghetti": (0.8, 24)}  # where the tune starts in the take, and its bars
JOIN = 0.03  # seconds the end of the loop runs on into its start
TUNE_LUFS, JINGLE_LUFS, PEAK = -16, -14, -2.0


def load(name):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(TAKES, name + ".mp3"), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "f4").reshape(-1, 2).astype(float)


def ffmpeg(x, *to):
    return subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", *to],
                          input=x.astype("f4").tobytes(), capture_output=True, check=True).stderr.decode()


def level(x, lufs):
    """As loud as asked, unless a peak is in the way."""
    now = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", ffmpeg(x, "-af", "ebur128", "-f", "null", "-"))[-1])
    gain = min(10 ** ((lufs - now) / 20), 10 ** (PEAK / 20) / np.abs(x).max())
    return x * gain


def tune(name):
    start, bars = TUNES[name]
    x, a, n, j = load("chase_" + name), int(start * SR), round(bars * BAR * SR), int(JOIN * SR)
    out = x[a:a + n].copy()
    up = np.sin(np.linspace(0, np.pi / 2, j))[:, None]
    out[:j] = out[:j] * up + x[a + n:a + n + j] * up[::-1]
    return level(out, TUNE_LUFS)


def jingle(name):
    x = load("jingle_" + name)
    loud = np.abs(x).max(axis=1)
    x = x[max(0, np.argmax(loud > 0.02) - int(0.004 * SR)):]
    last = len(x) - np.argmax(np.abs(x).max(axis=1)[::-1] > 0.004)
    x = x[:last].copy()
    x[:88] *= np.linspace(0, 1, 88)[:, None]
    fade = int(0.4 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
    return level(x, JINGLE_LUFS)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else HERE
    for file, x in (("chase_music", tune("bluegrass")), ("chase_music2", tune("spaghetti")), ("catch_jingle", jingle("trumpet1"))):
        ffmpeg(x, "-c:a", "libvorbis", "-q:a", "5", os.path.join(out, file + ".ogg"))
        print(file, "%.3f s" % (len(x) / SR))


if __name__ == "__main__":
    main()
