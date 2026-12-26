#!/usr/bin/env python3
"""Make the shot that starts the rooster race: a real pistol outdoors, with a little more thump and an
echo off the hills. The recording is Creative Commons 0 (recordings/SOURCES.md).

Outputs (in the same folder as this script):
    race_shot.ogg    ~1.6 s, the bang is at the very start

    pip install numpy      (and ffmpeg on PATH)
    python3 assets/audio/make_race_shot.py [OUTPUT FOLDER]
"""

import os
import subprocess
import sys

import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, canyon_echo, fade, fft_filter, to_ogg, write_wav

RECORDING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings", "pistol_shot.mp3")
SECONDS = 1.6


def main():
    base.OUT = sys.argv[1] if len(sys.argv) > 1 else base.OUT
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", RECORDING, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "f4").astype(float)
    x /= np.abs(x).max()
    bang = int(np.argmax(np.abs(x) > 0.2))  # cut the silence before it, or "go" would sound late
    x = fade(x[max(0, bang - int(0.002 * SR)):], fin=0.001)
    t = np.arange(len(x)) / SR
    thump = 0.5 * np.sin(2 * np.pi * (62 * t + 3.2 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.07)
    y = fft_filter(x, lo=70, hi=11000, order=2) + thump
    echo = canyon_echo(fft_filter(x, lo=200, hi=2600, order=2), 0.21, 0.42, repeats=4, lp=2000)
    y = np.pad(y, (0, len(echo) - len(y))) + 0.3 * echo
    y = fade(np.tanh(1.3 * y)[: int(SECONDS * SR)], fout=0.5)
    y *= 10 ** (-3 / 20) / np.abs(y).max()
    wav = write_wav("race_shot.wav", y)
    print(to_ogg(wav), "%.2f s" % (len(y) / SR))
    os.remove(wav)


if __name__ == "__main__":
    main()
