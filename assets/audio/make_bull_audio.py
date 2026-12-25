#!/usr/bin/env python3
"""Make the mechanical bull's sounds for Farmerville: a real cow's voice with a little robot in it.

Alex picked this mix ("a little robot is perfect", 2026-12-25). The voice is a recording. The machine round
it is a faint metal ring, a buzz and a servo; ROBOT sets how much of it is heard (0 none, 1 a lot).

Where the recordings come from is in recordings/SOURCES.md. All are Creative Commons 0.

Outputs (in the same folder as this script):
    bull_moo_long.ogg   ~1.9 s  a long moo (bucked off, a change of look)
    bull_moo_short.ogg  ~1.2 s  a short one (some bucks)
    bull_grunt.ogg      ~0.5 s  a grunt and a thump, as a buck lands
    bull_snort.ogg      ~1.1 s  two blasts of breath (when the steam comes out)
    bull_motor.ogg      ~2.0 s  loop: soft motor while somebody rides (synthesised)
    previews/bull_audio.png     a spectrogram of each

    pip install numpy      (and ffmpeg on PATH)
    python3 assets/audio/make_bull_audio.py [ROBOT] [OUTPUT FOLDER]
"""

import os
import subprocess
import sys

import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, fade, fft_convolve, fft_filter, normalise, reverb_ir, smooth, to_ogg, write_wav

HERE = os.path.dirname(os.path.abspath(__file__))
ROBOT = 0.6


def take(name, start, end, pitch, seconds=None):
    """That part of a recording at another pitch (below 1 is lower), stretched to last that long if given."""
    speed = (end - start) / pitch / seconds if seconds else 1
    chain = "highpass=f=55,aresample=%d,asetrate=%d,aresample=%d,atempo=%.4f" % (SR, SR * pitch, SR, speed)
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", str(start), "-to", str(end), "-i", os.path.join(HERE, "recordings", name + ".mp3"),
           "-af", chain, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, "f4").astype(float)
    return x / np.abs(x).max()


def curve(points, n, ms=15):
    """Smooth line through (time, value) points."""
    return smooth(np.pad(np.interp(np.arange(n) / SR, *zip(*points)), 4000, mode="edge"), ms)[4000:-4000]


def tin(x, ms, echo=0.5, times=6):
    d, y = int(ms * SR / 1000), x.copy()
    for i in range(1, times + 1):
        y[i * d:] += echo ** i * x[:-i * d]
    return y / np.abs(y).max()


def body(x, k):
    """The machine round the voice."""
    t = np.arange(len(x)) / SR
    y = x * (1 - 0.22 * k + 0.22 * k * np.sin(2 * np.pi * 88 * t))
    return (1 - 0.45 * k) * y + 0.45 * k * tin(y, 4.5)


def air(x, much):
    """A little of the yard round it, so that it doesn't stop dead."""
    x = np.pad(x, (0, SR // 4))
    wet = fft_convolve(x, reverb_ir(0.6, 0.5, seed=5))[:len(x)]
    return x + much * np.abs(x).max() * wet / np.abs(wet).max()


def servo(seconds, a, b, seed):
    """A little gear motor running from a to b Hz."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    phase = np.cumsum(np.geomspace(a, b, n)) / SR
    x = sum(np.sin(2 * np.pi * phase * m) / m ** 0.8 for m in (1, 2, 3, 5)) * (0.7 + 0.3 * np.sign(np.sin(2 * np.pi * 62 * t)))
    x += 0.5 * fft_filter(np.random.default_rng(seed).standard_normal(n), lo=2500, hi=7000, order=2)
    return fade(x / np.abs(x).max(), 0.01, 0.03)


def lay(seconds, *parts):
    out = np.zeros(int(seconds * SR))
    for at, gain, x in parts:
        i = int(at * SR)
        x = x[:len(out) - i]
        out[i:i + len(x)] += gain * x
    return out


def click():
    """A small metal catch."""
    t = np.arange(int(0.05 * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1900, 1), (3170, 0.6), (4730, 0.35))) * np.exp(-t / 0.008)
    return x / np.abs(x).max()


# The cow stands further off than a bull you sit on: this brings the chest and the edge of the voice nearer.
NEARER = ((70, -4), (110, -6), (150, 2), (250, 4), (330, 6), (450, 1), (800, 5), (1100, 1), (1600, 6), (2000, 5), (2500, -2), (4500, -3), (6000, -6), (9000, -6))


def moo(pitch, seconds):
    x = take("cow_moos", 12.28, 13.84, pitch, seconds)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = np.interp(np.log(np.maximum(f, 1)), np.log([p[0] for p in NEARER]), [p[1] for p in NEARER])
    x = np.fft.irfft(np.fft.rfft(x) * 10 ** (gain / 20), len(x))
    level = np.sqrt(smooth(x ** 2, 40))
    want = curve([(0, 0), (0.05, 0.1), (0.12, 0.3), (0.24, 0.6), (0.4, 0.75), (0.75, 1), (0.9, 0.9), (1, 0)], 1000, 0.5)
    want = np.interp(np.linspace(0, 1, len(x)), np.linspace(0, 1, 1000), want)
    x = x * want / (level + 0.05 * level.max())
    return x / np.abs(x).max()


def moo_long():
    x = body(moo(1.27, 1.63), ROBOT)
    s = len(x) / SR
    return normalise(fade(air(lay(s + 0.05, (0.02, 1, x), (0, 0.06 * ROBOT, servo(0.22, 420, 800, 3)), (s - 0.12, 0.06 * ROBOT, servo(0.16, 760, 400, 4))), 0.1), 0.01, 0.1))


def moo_short():
    return normalise(fade(air(body(moo(1.39, 0.93), ROBOT), 0.08), 0.01, 0.08))


def grunt():
    pig = take("pig-oink", 0.021, 0.343, 0.7)
    cow = moo(1.06, 0.7)[int(0.15 * SR):][:len(pig)]
    cow = cow / np.abs(cow).max() * curve([(0, 0), (0.04, 1), (0.2, 0.7), (0.4, 0)], len(cow))
    t = np.arange(int(0.5 * SR)) / SR
    thud = np.sin(2 * np.pi * np.cumsum(55 + 55 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.07)
    x = body(lay(len(pig) / SR, (0, 1, pig), (0, 0.2, cow)), ROBOT)
    return normalise(fade(lay(0.5, (0.005, 1, x / np.abs(x).max()), (0, 0.2, thud), (0, 0.08 * ROBOT, click())), 0.002, 0.06))


def snort():
    """The second starts 0.32 s after the first: BullRig.snort lets the steam out then."""
    a, b = take("breath-pant", 0.08, 0.368, 0.72), take("breath-pant", 4.15, 4.64, 0.72)
    a = a * curve([(0, 0), (0.04, 1), (0.22, 0.6), (0.4, 0)], len(a), 10)
    b = b * curve([(0, 0), (0.05, 1), (0.35, 0.6), (len(b) / SR, 0)], len(b), 10)
    return normalise(fade(body(lay(1.1, (0, 0.85, a), (0.32, 1, b)), 0.6 * ROBOT), 0.002, 0.1), -3)


def motor():
    """Every part fits a whole number of times into the 2 seconds, so it loops without a seam."""
    n = 2 * SR
    t = np.arange(n) / SR
    r = np.random.default_rng(59)
    noise = lambda lo, hi: fft_filter(r.standard_normal(n), lo=lo, hi=hi, order=2, circular=True)
    run = noise(90, 420) * (0.8 + 0.2 * np.sin(2 * np.pi * 3 * t))
    gears = noise(700, 2200) * (0.5 + 0.5 * np.sin(2 * np.pi * 22 * t))
    bend = 9 * np.sin(2 * np.pi * 0.5 * t)
    whine = sum(a * np.sin(2 * np.pi * 146 * m * t + bend * m) for m, a in ((1, 0.6), (2, 0.4), (3, 0.15)))
    return normalise(run / run.std() + 0.22 * gears / gears.std() + (0.1 + 0.4 * ROBOT) * whine / whine.std(), -6)


SOUNDS = {"bull_moo_long": moo_long, "bull_moo_short": moo_short, "bull_grunt": grunt, "bull_snort": snort, "bull_motor": motor}


def preview(out):
    """One spectrogram of each, side by side, 0 to 6 kHz."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for name in SOUNDS:
        cmd += ["-i", os.path.join(out, name + ".ogg")]
    pics = ";".join("[%d]showspectrumpic=s=400x300:legend=0:scale=log:stop=6000[p%d]" % (i, i) for i in range(len(SOUNDS)))
    row = "".join("[p%d]" % i for i in range(len(SOUNDS))) + "hstack=%d" % len(SOUNDS)
    os.makedirs(os.path.join(out, "previews"), exist_ok=True)
    subprocess.run(cmd + ["-filter_complex", pics + ";" + row, os.path.join(out, "previews", "bull_audio.png")], check=True)


def main():
    global ROBOT
    if len(sys.argv) > 1:
        ROBOT = float(sys.argv[1])
    if len(sys.argv) > 2:
        base.OUT = os.path.abspath(sys.argv[2])
        os.makedirs(base.OUT, exist_ok=True)
    for name, make in SOUNDS.items():
        x = make()
        wav = write_wav(name + ".wav", x)
        if to_ogg(wav):
            os.remove(wav)                                            # the .ogg is what gets uploaded
        print("%-15s %.2f s  rms %.1f dB" % (name, len(x) / SR, 20 * np.log10(np.sqrt(np.mean(x ** 2)))))
    preview(base.OUT)


if __name__ == "__main__":
    main()
