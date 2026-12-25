#!/usr/bin/env python3
"""Generate the mechanical bull's sounds for Farmerville.

All of it is synthesised from scratch, no samples: an angry bull with a bit of machine in it.

Outputs (in the same folder as this script):
    bull_bellow_a.ogg  ~1.9 s  long roar that rises, breaks and falls (falling off, a change of look)
    bull_bellow_b.ogg  ~1.2 s  short, rough bark of a bellow (hard bucks)
    bull_grunt.ogg     ~0.5 s  huff as a buck lands
    bull_snort.ogg     ~1.1 s  two blasts of air through the nose, with steam (when the steam comes out)
    bull_machine.ogg   ~2.0 s  loop: motor and pump while it is running
    previews/bull_audio.png    a spectrogram of each

    pip install numpy      (and ffmpeg on PATH for the .ogg)
    python3 assets/audio/make_bull_audio.py
"""

import os
import subprocess

import numpy as np

from make_standoff_audio import OUT, SR, fade, fft_convolve, fft_filter, normalise, reverb_ir, smooth, to_ogg, write_wav


def curve(points, n):
    """Smooth line through (time, value) points."""
    t = np.arange(n) / SR
    return smooth(np.interp(t, *zip(*points)), 40)


def voice(f0, seconds, formants, rough, breath, seed):
    """A big throat: glottal pulses with jitter and a growl an octave down, through moving formants.

    f0: [(t, Hz)], formants: [([(t, Hz)], bandwidth, gain)], rough and breath: [(t, 0..1)].
    """
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    pitch = curve(f0, n)
    wobble = fft_filter(r.standard_normal(n), hi=28, order=2)
    wobble /= np.std(wobble)
    ro = curve(rough, n)
    pitch = pitch * (1 + wobble * (0.008 + 0.03 * ro))
    phase = np.cumsum(pitch) / SR
    # Rosenberg-like pulse: opens slowly, shuts hard, which is what gives the harmonics
    p = phase % 1.0
    pulse = np.where(p < 0.62, np.sin(np.pi * p / 1.24) ** 2, np.maximum(0, 1 - (p - 0.62) / 0.1))
    pulse = np.diff(pulse, prepend=pulse[0]) * SR / 900
    # every other pulse weaker, and an uneven one now and then: the growl
    beat = np.floor(phase).astype(int)
    level = 1 - 0.55 * (beat % 2) + 0.35 * r.standard_normal(beat.max() + 2)[beat]
    pulse *= 1 + ro * (level - 1)
    air = fft_filter(r.standard_normal(n), lo=250, hi=5000, order=1)
    air *= 0.25 + 0.75 * np.clip(np.sin(2 * np.pi * phase), 0, 1)
    src = pulse + curve(breath, n) * air
    # formants: overlapping short windows, each filtered with that moment's shape
    win, hop = 2048, 512
    w = np.hanning(win)
    out, f = np.zeros(n + win), np.fft.rfftfreq(win, 1 / SR)
    tracks = [(curve(c, n), b, g) for c, b, g in formants]
    src = np.concatenate([src, np.zeros(win)])
    for i in range(0, n, hop):
        shape = 0.03 / (1 + (f / 900) ** 2)
        for c, b, g in tracks:
            shape = shape + g / (1 + ((f - c[min(i, n - 1)]) / b) ** 2)
        out[i:i + win] += np.fft.irfft(np.fft.rfft(src[i:i + win] * w) * shape, win) * w
    return out[:n]


def bellow(seconds, f0, mouth, rough, loud, seed):
    n = int(seconds * SR)
    x = voice(f0, seconds, [
        (mouth, 110, 1.0),
        ([(t, 2.35 * h) for t, h in mouth], 150, 0.62),
        ([(t, 1500 + h) for t, h in mouth], 260, 0.26),
        ([(0, 2900), (seconds, 2700)], 500, 0.1),
    ], rough, [(0, 0.5), (0.1, 0.25), (seconds * 0.7, 0.3), (seconds, 0.7)], seed)
    x *= curve(loud, n)
    x /= np.max(np.abs(x))
    x = np.tanh(2.4 * x)                                              # a throat pushed too hard
    # An iron chest: a few short resonances behind the voice
    t = np.arange(int(0.25 * SR)) / SR
    chest = sum(a * np.sin(2 * np.pi * q * t) * np.exp(-t / d) for q, a, d in ((196, 1, 0.05), (417, 0.6, 0.04), (893, 0.4, 0.03)))
    ring = fft_convolve(x, chest)[:n]
    x = 0.8 * x + 0.3 * ring / np.max(np.abs(ring))
    wet = fft_convolve(x, reverb_ir(0.6, 0.5, seed=seed))[:n]
    x = x + 0.14 * wet / np.max(np.abs(wet))
    return normalise(fade(fft_filter(x, lo=55, hi=9000, order=2), 0.01, 0.12))


def bellow_a():
    return bellow(1.9, [(0, 88), (0.25, 128), (0.7, 176), (1.05, 168), (1.5, 118), (1.9, 78)],
                  [(0, 260), (0.35, 480), (0.9, 600), (1.4, 450), (1.9, 280)],
                  [(0, 0.5), (0.5, 0.35), (0.95, 0.9), (1.9, 1.0)],
                  [(0, 0), (0.12, 0.6), (0.5, 0.95), (1.1, 1), (1.6, 0.55), (1.9, 0.0)], 11)


def bellow_b():
    return bellow(1.2, [(0, 120), (0.15, 192), (0.45, 205), (0.8, 150), (1.2, 92)],
                  [(0, 320), (0.2, 640), (0.6, 620), (1.2, 320)],
                  [(0, 0.8), (0.4, 0.75), (1.2, 1.0)],
                  [(0, 0), (0.05, 0.85), (0.4, 1), (0.85, 0.6), (1.2, 0)], 23)


def grunt():
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    x = voice([(0, 104), (0.1, 118), (0.5, 62)], 0.5, [([(0, 420), (0.5, 260)], 110, 1.0), ([(0, 980), (0.5, 700)], 170, 0.4)],
              [(0, 0.9), (0.5, 1)], [(0, 1.0), (0.5, 0.8)], 31)
    x *= curve([(0, 0), (0.03, 1), (0.18, 0.7), (0.5, 0)], n)
    x = np.tanh(2 * x / np.max(np.abs(x)))
    thud = np.sin(2 * np.pi * np.cumsum(52 + 60 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.08)
    clank = sum(a * np.sin(2 * np.pi * q * t) for q, a in ((612, 1), (1147, 0.7), (1733, 0.5), (2611, 0.3))) * np.exp(-t / 0.045)
    return normalise(fade(x + 0.7 * thud + 0.08 * clank, 0.002, 0.08))


def snort():
    n = int(1.1 * SR)
    r = np.random.default_rng(47)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for at, hard, seconds in ((0.0, 1.0, 0.42), (0.32, 0.8, 0.6)):      # BullRig.snort lets the steam out 0.32 s apart too
        u = np.clip(t - at, 0, None)
        env = (t >= at) * np.minimum(1, u / 0.018) * np.exp(-u / (seconds * 0.38))
        air = r.standard_normal(n)
        nose = 0.9 * fft_filter(air, lo=380, hi=1250, order=2) + 0.55 * fft_filter(air, lo=1700, hi=3300, order=2)
        hiss = fft_filter(air, lo=3800, hi=11000, order=2)
        flap = 0.72 + 0.28 * np.sign(np.sin(2 * np.pi * np.cumsum(46 - 26 * np.clip(u / seconds, 0, 1)) / SR))      # the nostrils flutter
        out += hard * env * (nose * smooth(flap, 4) + 0.45 * hiss * np.clip(u / 0.1, 0, 1))
        low = np.sin(2 * np.pi * np.cumsum(96 - 30 * np.clip(u / seconds, 0, 1)) / SR)
        out += 0.28 * hard * env * low
    return normalise(fade(np.tanh(1.5 * out / np.max(np.abs(out))), 0.002, 0.2))


def machine():
    """Every part fits a whole number of times into the 2 seconds, so it loops without a seam."""
    n = 2 * SR
    t = np.arange(n) / SR
    r = np.random.default_rng(59)
    hum = sum(a * np.sin(2 * np.pi * q * t + p) for q, a, p in ((49, 1, 0), (98, 0.7, 1), (147, 0.35, 2), (245, 0.2, 0.5), (392, 0.12, 2.2)))
    hum *= 1 + 0.18 * np.sin(2 * np.pi * 3 * t)
    grit = fft_filter(r.standard_normal(n), lo=500, hi=2200, order=2, circular=True)
    grit *= 0.5 + 0.5 * np.sin(2 * np.pi * 24.5 * t)
    puffs = fft_filter(r.standard_normal(n), lo=900, hi=5000, order=1, circular=True) * np.exp(-((t * 3) % 1) / 0.16)
    x = hum / 2 + 0.16 * grit / np.std(grit) + 0.1 * puffs / np.std(puffs)
    return normalise(x, -4)


SOUNDS = {"bull_bellow_a": bellow_a, "bull_bellow_b": bellow_b, "bull_grunt": grunt, "bull_snort": snort, "bull_machine": machine}


def preview():
    """One spectrogram of each, side by side, 0 to 6 kHz."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for name in SOUNDS:
        cmd += ["-i", os.path.join(OUT, name + ".ogg")]
    pics = ";".join("[%d]showspectrumpic=s=400x300:legend=0:scale=log:stop=6000[p%d]" % (i, i) for i in range(len(SOUNDS)))
    row = "".join("[p%d]" % i for i in range(len(SOUNDS))) + "hstack=%d" % len(SOUNDS)
    subprocess.run(cmd + ["-filter_complex", pics + ";" + row, os.path.join(OUT, "previews", "bull_audio.png")], check=True)


def main():
    ogg = True
    for name, make in SOUNDS.items():
        x = make()
        wav = write_wav(name + ".wav", x)
        ogg = bool(to_ogg(wav)) and ogg
        if ogg:
            os.remove(wav)                                            # the .ogg is what gets uploaded
        print("%-15s %.2f s  rms %.1f dB" % (name, len(x) / SR, 20 * np.log10(np.sqrt(np.mean(x ** 2)))))
    if ogg:
        preview()


if __name__ == "__main__":
    main()
