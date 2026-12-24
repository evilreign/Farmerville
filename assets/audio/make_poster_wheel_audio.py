#!/usr/bin/env python3
"""Generate the prize wheel's sounds, original like the standoff's (whose helpers it uses).

One file, so there is only one to upload: poster_wheel.wav / .ogg. The game plays parts of it
(REGIONS in src/client/UI/PrizeWheel.luau), so keep these times in step:
    0.0 to 0.2  tick: a wooden peg knocks past
    0.3 to 0.9  stop: the wheel clunks to a halt, with a jingle of iron
    1.0 to 2.4  loss: a guitar string sags, a good-humoured "aw well"

    python3 assets/audio/make_poster_wheel_audio.py
"""
import numpy as np

import make_standoff_audio as A

SR = A.SR


def knock(n, hz, seed, ring=0.022):
    """Wood on wood: a few damped tones and the click of the hit."""
    t = np.arange(n) / SR
    y = sum(a * np.sin(2 * np.pi * hz * f * t) * np.exp(-t / (ring / f ** 0.5)) for f, a in ((1, 1.0), (2.72, 0.5), (5.1, 0.22)))
    click = A.fft_filter(np.random.default_rng(seed).standard_normal(n), lo=1500, hi=7000, order=2) * np.exp(-t / 0.003)
    return y + 0.5 * click / np.max(np.abs(click))


def jingle(n, seed):
    t = np.arange(n) / SR
    r = np.random.default_rng(seed)
    y = np.zeros(n)
    for start in (0.03, 0.09, 0.17):
        i = int(start * SR)
        for f in r.uniform(3200, 6800, 4):
            y[i:] += np.sin(2 * np.pi * f * t[: n - i]) * np.exp(-t[: n - i] / 0.07) * r.uniform(0.4, 1)
    return y / np.max(np.abs(y))


def sag(n):
    """Two plucked notes; the second slides down."""
    y = np.zeros(n)
    first = A.karplus_strong(A.midi_hz(55), 0.5, brightness=0.7, decay=0.99, seed=4)
    y[: len(first)] += 0.7 * A.fade(first, fout=0.2)
    slow = A.karplus_strong(A.midi_hz(51), 1.6, brightness=0.7, decay=0.996, seed=5)
    i = int(0.24 * SR)
    t = np.arange(n - i) / SR
    rate = 1 - 0.16 * np.clip((t - 0.15) / 0.8, 0, 1) ** 1.4 + 0.006 * np.sin(2 * np.pi * 6 * t)
    y[i:] += np.interp(np.cumsum(rate), np.arange(len(slow)), slow)
    y = A.spring_reverb(A.fft_filter(y, lo=70, hi=3200, order=2), seed=8)
    return y / np.max(np.abs(y))


def make():
    out = np.zeros(int(2.5 * SR))

    def put(at, until, y, loud):
        k = int((until - at) * SR)
        out[int(at * SR): int(at * SR) + k] += loud * A.fade(y[:k] / np.max(np.abs(y[:k])), fout=0.04)
    put(0.0, 0.2, knock(int(0.2 * SR), 620, 1), 0.8)
    n = int(0.6 * SR)
    put(0.3, 0.9, A.spring_reverb(knock(n, 210, 2, 0.06), seed=2) + 0.2 * jingle(n, 3), 1.0)
    put(1.0, 2.4, A.fade(sag(int(1.4 * SR)), fout=0.4), 0.8)
    return A.normalise(out)


if __name__ == "__main__":
    sound = make()
    A.to_ogg(A.write_wav("poster_wheel.wav", sound))
    A.preview("poster_wheel.wav", sound)
    print("poster_wheel: %.2f s" % (len(sound) / SR))
