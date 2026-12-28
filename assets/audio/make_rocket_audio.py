#!/usr/bin/env python3
"""Generate the World 2 rocket's sounds, synthesised from scratch with the standoff's helpers.

Two files, each played once from its start, so the times below must stay in step with the
rocket's animation (clock = seconds after the player lets go of E):

    rocket_launch.ogg  18.0 s, starts at clock 0
        0.2 hatch unlatches and swings to 1.3 | 3.2 swings back, shuts 4.15, hiss | 4.5 ignition, grows to 8.5
        5.0 to 11.0 stone doors grind overhead, clunk | 11.2 held breath | 11.5 liftoff | 14 moves away, gone by 17.5
    rocket_return.ogg  11.0 s, starts at clock 19
        0 far engine comes down, gentler and gentler | 6.5 lands, steam | 7.0 to 10.9 doors grind shut, clunk

It is for small children: big and warm, no sharp cracks, nothing piercing, and the warm-up is much
quieter than the liftoff. Phones can't play deep bass, so every rumble also has a part at 150-600 Hz.

    pip install numpy      (and ffmpeg on PATH; matplotlib only for --check)
    python3 assets/audio/make_rocket_audio.py [OUTPUT FOLDER] [--check PICTURE FOLDER]
"""
import os
import subprocess
import sys

import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, canyon_echo, fade, fft_convolve, fft_filter, reverb_ir, smooth, to_ogg, write_wav

PEAK = 10 ** (-3.8 / 20)  # a little under -3 dBFS, because the OGG can come out slightly higher


def noise(n, lo, hi, seed, order=2):
    y = fft_filter(np.random.default_rng(seed).standard_normal(n), lo=lo, hi=hi, order=order)
    return y / np.std(y)


def curve(n, *points):
    """A loudness (or pitch) line through (second, value) points, with the corners rounded off."""
    t, v = zip(*points)
    y = np.interp(np.arange(n) / SR, t, v)
    k = int(0.03 * SR)
    return smooth(np.pad(y, k, mode="edge"), 40)[k: k + n]


def wobble(n, hz, depth, seed):
    """Slow uneven swelling, so a steady rumble feels alive."""
    return np.maximum(0.2, 1 + depth * noise(n, None, hz, seed))


def room(y, seconds, seed, dark=2200):
    """The cave: the sound with only its reverb, as loud as it went in."""
    wet = fft_convolve(y, reverb_ir(seconds, seconds, bright_start=dark, bright_end=600, predelay=0.03, seed=seed))[: len(y)]
    return wet * np.std(y) / np.std(wet)


def add(out, at, y, loud):
    i = int(at * SR)
    y = y[: len(out) - i]
    out[i: i + len(y)] += loud * y


def thud(hz, ring, seed, seconds=0.9, attack=0.006):
    """Something heavy and padded: a low tone that sags a little, a woody body and a dull puff."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    low = np.sin(2 * np.pi * hz * (t + 0.02 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / ring)
    body = sum(a * np.sin(2 * np.pi * hz * f * t) * np.exp(-t / (ring * d)) for f, a, d in ((2.3, 0.5, 0.5), (3.9, 0.3, 0.35), (6.1, 0.14, 0.25)))
    puff = noise(n, 120, 900, seed) * np.exp(-t / 0.05)
    y = (low + body + 0.16 * puff) * np.minimum(1, t / attack)
    return fade(y / np.abs(y).max(), fout=min(0.2, seconds / 2))


def unlatch(seed):
    """Two small muffled clicks of a metal latch."""
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for at, up in ((0.0, 1.0), (0.11, 0.8)):
        i = int(at * SR)
        k = t[: n - i]
        y[i:] += np.minimum(1, k / 0.003) * sum(a * np.sin(2 * np.pi * f * up * k) * np.exp(-k / r) for f, a, r in ((410, 1, 0.03), (930, 0.5, 0.035), (1510, 0.25, 0.025)))
    return fade(y / np.abs(y).max(), fout=0.05)


def swing(seconds, seed, up):
    """The hatch on its hinge: air and stone sliding, with a faint low hum of metal gliding up or down."""
    n = int(seconds * SR)
    t = np.arange(n) / n
    env = np.sin(np.pi * t) ** 1.3
    f = 175 * (1 + (0.35 if up else -0.25) * t)
    hum = sum(a * np.sin(2 * np.pi * k * np.cumsum(f) / SR) for k, a in ((1, 1), (2.01, 0.5), (3.02, 0.2)))
    return env * (0.5 * noise(n, 200, 1300, seed) * wobble(n, 14, 0.25, seed + 1) + 0.35 * hum) / 2


def hiss(seconds, seed, hi=3200):
    """Air let out: soft, and duller as it runs down."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    mix = np.clip(t / seconds, 0, 1)
    y = (1 - mix) * noise(n, 700, hi, seed) + mix * noise(n, 400, hi / 2, seed)
    return fade(y * np.minimum(1, t / 0.05) * np.exp(-t / (seconds / 3)) / 3, fout=seconds / 4)


def grind(seconds, seed):
    """Heavy stone doors far overhead: rough rubbing that catches and slips a few times a second."""
    n = int(seconds * SR)
    r = np.random.default_rng(seed)
    slip = np.zeros(n)
    at = 0.0
    while at < seconds:
        i = int(at * SR)
        k = np.arange(min(n - i, int(0.4 * SR))) / SR
        slip[i: i + len(k)] += r.uniform(0.5, 1) * np.minimum(1, k / 0.03) * np.exp(-k / 0.09)
        at += r.uniform(0.13, 0.27)
    y = noise(n, 160, 620, seed + 1) * (0.35 + slip) + 0.6 * noise(n, 45, 130, seed + 2) * (0.6 + 0.5 * slip)
    y = fade(y, fin=0.6, fout=0.15)
    y = 0.4 * y + 0.8 * room(y, 1.6, seed + 3, 1500)
    return y / np.std(y)


def engine(n, seed):
    """The same burning noise at three brightnesses; mixing them opens or closes the sound."""
    alive = wobble(n, 7, 0.16, seed)
    return [noise(n, 38, 150, seed + 1) * alive, noise(n, 90, 420, seed + 2) * alive, noise(n, 250, 1500, seed + 3) * alive]


def hum(n, pitch, seed):
    """The engine's friendly voice: a low chord (root, fifth, octave) under the noise."""
    phase = 2 * np.pi * np.cumsum(pitch) / SR
    return sum(a * np.sin(k * phase + p) for k, a, p in ((1, 1, 0), (1.5, 0.5, 1), (2, 0.6, 2), (3, 0.25, 3), (4, 0.12, 4))) * wobble(n, 5, 0.1, seed)


def finish(y, seconds, out=0.3):
    """Round the tallest peaks off softly, take out what no speaker plays, and set the level."""
    y = fft_filter(y, lo=32, hi=5500, order=2)
    y = np.tanh(1.5 * y / np.abs(y).max())
    y = fade(y[: int(seconds * SR)], fin=0.02, fout=out)
    return y * PEAK / np.abs(y).max()


def make_launch():
    seconds = 18.0
    n = int(seconds * SR)
    hatch = np.zeros(n)
    add(hatch, 0.2, unlatch(1), 0.24)
    add(hatch, 0.32, swing(1.0, 2, True), 0.29)
    add(hatch, 1.22, thud(120, 0.06, 4, 0.4), 0.16)  # it comes to rest open
    add(hatch, 3.2, swing(0.98, 5, False), 0.29)
    add(hatch, 4.15, thud(74, 0.15, 7), 0.50)
    add(hatch, 4.24, hiss(0.8, 8), 0.2)

    doors = np.zeros(n)
    add(doors, 5.0, grind(6.0, 20), 0.062)
    add(doors, 10.95, thud(52, 0.24, 25, 1.4, 0.012), 0.42)

    # the whoomp swells for a tenth of a second instead of banging
    k = np.arange(int(1.2 * SR)) / SR
    whoomp = (noise(len(k), 60, 480, 30) * 0.4 + np.sin(2 * np.pi * (58 * k + 1.6 * (1 - np.exp(-k / 0.15))))) * np.minimum(1, k / 0.10) ** 2 * np.exp(-np.maximum(0, k - 0.1) / 0.22)
    low, mid, high = engine(n, 40)
    fire = np.zeros(n)
    add(fire, 4.5, fade(whoomp, fout=0.3), 0.20)
    # warm-up, a held breath at 11.2, liftoff, then away: the bright parts leave first
    fire += low * curve(n, (4.5, 0), (4.9, .035), (8.5, .085), (11.0, .09), (11.47, .05), (11.66, .30), (12.6, .31), (14, .23), (15.5, .10), (16.6, .028), (17.5, 0))
    fire += mid * curve(n, (4.5, 0), (4.8, .025), (8.5, .062), (11.0, .066), (11.47, .035), (11.66, .27), (12.6, .27), (14, .17), (15.5, .055), (16.6, .010), (17.3, 0))
    fire += high * curve(n, (4.5, 0), (4.8, .008), (8.5, .022), (11.0, .024), (11.47, .012), (11.7, .15), (12.4, .14), (14, .06), (15.2, .010), (16.2, 0))
    # the voice climbs with the power, leans up into the liftoff, then sinks as the rocket flies off
    pitch = curve(n, (0, 55), (4.5, 55), (8.5, 73), (10.9, 78), (11.5, 98), (12.3, 110), (14, 104), (17.5, 70))
    fire += hum(n, pitch, 50) * curve(n, (4.6, 0), (8.5, .035), (10.9, .045), (11.4, .085), (11.7, .15), (13, .13), (14, .09), (16, .025), (17.3, 0))

    away = curve(n, (0, 0.12), (11.5, 0.18), (14, 0.35), (16, 1.0), (18, 1.0))
    echo = canyon_echo(fft_filter(fire, lo=110, hi=900, order=1), 0.33, 0.5, repeats=3, lp=700)[:n]
    dry = hatch + 0.22 * room(hatch, 0.9, 60) + doors + 0.2 * room(doors, 2.0, 61)
    wet = (0.5 * room(fire, 2.0, 62, 1300) + 0.35 * echo) * away * curve(n, (0, 1), (16.2, 1), (17.5, .06), (18, 0))
    return finish(dry + fire + wet, seconds)


def make_return():
    seconds = 11.0
    n = int(seconds * SR)
    low, mid, high = engine(n, 70)
    # nearer means brighter; "gentler" is the power easing off over the last two seconds
    fire = low * curve(n, (0, 0), (1, .03), (4.2, .13), (5.6, .12), (6.5, .07), (7.1, .012), (7.8, 0))
    fire += mid * curve(n, (0, 0), (1, .018), (4.2, .10), (5.6, .085), (6.5, .045), (7.0, .006), (7.6, 0))
    fire += high * curve(n, (0.8, 0), (4.4, .035), (5.6, .028), (6.5, .012), (6.9, 0))
    fire += hum(n, curve(n, (0, 104), (4, 88), (6.5, 62), (8, 50)), 80) * curve(n, (0, 0), (1, .02), (4.5, .06), (6.3, .05), (7.0, .012), (7.6, 0))
    far = curve(n, (0, 1), (4.5, 0.3), (6.5, 0.15), (11, 0.15))
    fire += room(fire, 2.0, 81, 1200) * far

    rest = np.zeros(n)
    add(rest, 6.48, thud(60, 0.17, 90, 1.1, 0.010), 0.66)
    add(rest, 6.62, hiss(1.7, 91, 2800), 0.2)
    add(rest, 7.0, grind(3.95, 95), 0.036)
    add(rest, 10.85, thud(56, 0.06, 99, 0.15, 0.008), 0.38)  # short: the file ends at 11.0
    # the engine stays under the landing thump, so coming home is calmer than leaving
    y = 0.55 * fire + rest + 0.2 * room(rest, 1.8, 82)
    return finish(y, seconds, 0.04)


def check(path, folder):
    """Nobody can listen in a build, so measure the finished OGG: loudness, brightness, clicks, and a picture."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "f4").astype(float)
    db = lambda v: 20 * np.log10(max(v, 1e-6))
    print("%s: %.3f s, %d bytes, peak %.2f dBFS at %.2f s, largest jump %.3f at %.2f s" % (
        os.path.basename(path), len(x) / SR, os.path.getsize(path), db(np.abs(x).max()), np.abs(x).argmax() / SR, np.abs(np.diff(x)).max(), np.abs(np.diff(x)).argmax() / SR))
    # a click is a burst of highs far above its surroundings
    hf = np.abs(fft_filter(x, lo=7000, order=4))
    print("  above 7 kHz: peak %.1f dBFS at %.2f s" % (db(hf.max()), hf.argmax() / SR))
    phone = fft_filter(x, lo=200, order=2)
    h = SR // 2
    print("     s    rms   >200Hz  centroid Hz")
    for i in range(0, len(x) - h + 1, h):
        s = x[i: i + h]
        p = np.abs(np.fft.rfft(s * np.hanning(h))) ** 2
        print("  %4.1f  %5.1f  %5.1f  %5.0f" % (i / SR, db(np.std(s)), db(np.std(phone[i: i + h])), (p * np.fft.rfftfreq(h, 1 / SR)).sum() / (p.sum() + 1e-12)))
    base.OUT = folder
    base.preview(os.path.basename(path)[:-4] + ".wav", x)


def main():
    args = sys.argv[1:]
    pictures = None
    if "--check" in args:
        i = args.index("--check")
        pictures = args[i + 1]
        del args[i: i + 2]
    base.OUT = folder = args[0] if args else base.OUT
    for name, make in (("rocket_launch", make_launch), ("rocket_return", make_return)):
        base.OUT = folder
        wav = write_wav(name + ".wav", make())
        ogg = to_ogg(wav)
        os.remove(wav)  # only the OGG is uploaded
        print(ogg, os.path.getsize(ogg), "bytes")
        if pictures:
            check(ogg, pictures)


if __name__ == "__main__":
    main()
