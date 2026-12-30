"""Animal voices made from nothing but numbers, for animals that have no recording the game may use.
No recording goes in: only what is known of the call (how high, how long, how it rises and falls)."""
import numpy as np

from make_standoff_audio import SR, fade, fft_filter


def slow(r, n, hz):
    """A line that wanders between about -1 and 1, `hz` times a second: nothing alive holds still."""
    k = max(4, int(n / SR * hz) + 3)
    y = np.interp(np.linspace(0, k - 1, n), np.arange(k), r.normal(size=k))
    w = max(1, int(SR / hz / 3))
    return np.convolve(y, np.hanning(w + 2)[1:-1] / np.hanning(w + 2).sum(), "same")


def curve(points, n):
    """Through (0..1, value) points, without corners."""
    t, v = zip(*points)
    y = np.interp(np.linspace(0, 1, n), t, v)
    w = max(3, n // 9)
    pad = np.concatenate([np.full(w, y[0]), y, np.full(w, y[-1])])
    return np.convolve(pad, np.hanning(w) / np.hanning(w).sum(), "same")[w:-w]


def throat(x, formants, floor=0.06):
    """The resonances of a throat, mouth or nose: (Hz, width, dB)."""
    S = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.full(len(f), floor)
    for hz, width, db in formants:
        g += 10 ** (db / 20) / np.sqrt(1 + ((f - hz) / (width / 2)) ** 2)
    return np.fft.irfft(S * g, len(x))


def voice(seconds, pitch, loud, seed, tilt=9, harmonics=None, formants=None, breath=0.03, wander=0.006,
          shake=(0, 0), rough=0.0, air=(1500, 7000)):
    """pitch: (when, Hz) points; loud: (when, 0..1) points; tilt: dB less per octave, or `harmonics`
    in dB one by one; shake: (Hz, how much) of a tremble; rough: how much every other beat differs."""
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    f0 = curve(pitch, n) * (1 + wander * slow(r, n, 9) + wander * 0.5 * slow(r, n, 40))
    f0 *= 1 + shake[1] * np.sin(2 * np.pi * shake[0] * t + r.uniform(0, 6))
    env = np.maximum(curve(loud, n), 0) * (1 + 0.12 * slow(r, n, 14) + 0.05 * slow(r, n, 60))
    p = 2 * np.pi * np.cumsum(f0) / SR
    x = np.zeros(n)
    for h in range(1, 41):
        if f0.min() * h > 14000 or (harmonics and h > len(harmonics)):
            break
        db = harmonics[h - 1] if harmonics else -tilt * np.log2(h)
        # The higher overtones fade more when the call is soft, as in a real throat.
        a = 10 ** (db / 20) * env ** (1 + 0.35 * np.log2(h)) * (1 + 0.18 * slow(r, n, 11)) * np.clip((15000 - f0 * h) / 2000, 0, 1)
        x += a * np.sin(p * h + r.uniform(0, 6))
    if rough:
        x *= 1 + rough * np.sin(p / 2) * (0.6 + 0.4 * slow(r, n, 8))
    noise = fft_filter(r.normal(size=n), lo=air[0], hi=air[1])
    x += breath * np.sqrt(env) * noise / noise.std() * (0.6 + 0.4 * np.maximum(0, np.sin(p)))
    if formants:
        x = throat(x, formants)
    return fade(x, 0.012, 0.012)


def outside(x, seed, much=0.10, seconds=0.35):
    """A little of the trees and ground answering, so that it does not sound like a machine."""
    r = np.random.default_rng(seed + 900)
    n = int(seconds * SR)
    tail = r.normal(size=n) * np.exp(-np.arange(n) / SR * 14)
    tail[: int(0.012 * SR)] = 0
    tail = fft_filter(tail, lo=300, hi=5000)
    y = np.concatenate([x, np.zeros(n)])
    m = len(y) + n
    wet = np.fft.irfft(np.fft.rfft(y, m) * np.fft.rfft(tail, m), m)[: len(y)]
    y = y / np.abs(y).max() + much * wet / np.abs(wet).max()
    return fade(y, 0.003, 0.06)


def sloth(seconds, top, seed, start=0.84, end=0.80, breath=0.02, crack=0.0):
    """A three-toed sloth: one long, thin, whistled "ahh-eee" that swells, holds and sinks again."""
    def made():
        pitch = [(0, top * start), (0.16, top * 0.96), (0.4, top), (0.66, top * 0.985), (0.86, top * 0.91), (1, top * end)]
        loud = [(0, 0), (0.12, 0.45), (0.36, 1), (0.62, 0.9), (0.85, 0.4), (1, 0)]
        x = voice(seconds, pitch, loud, seed, harmonics=[0, -15, -19, -17, -34], breath=breath, wander=0.004, shake=(6.3, 0.004 + crack), air=(top * 0.8, top * 1.6))
        return outside(x, seed)
    return made


NOSE = [(330, 170, 0), (980, 260, -13), (2250, 420, -17), (3400, 600, -24)]
MOUTH = [(620, 320, 0), (1350, 380, -5), (2600, 550, -10), (3700, 700, -16)]


def hum(seconds, points, seed, rough=0.12):
    """A llama humming through its nose: "mmm?", the pitch asking."""
    def made():
        x = voice(seconds, points, [(0, 0), (0.12, 0.7), (0.5, 1), (0.82, 0.75), (1, 0)], seed, tilt=8, formants=NOSE, breath=0.05, wander=0.012, shake=(7, 0.008), rough=rough, air=(500, 4000))
        return outside(x, seed, 0.07)
    return made


def yelp(seconds, low, top, seed, rough=0.10, end=0.7):
    """A llama complaining: the voice breaks upwards and falls back."""
    def made():
        x = voice(seconds, [(0, low), (0.14, low * 1.12), (0.42, top), (0.62, top * 0.98), (1, top * end)],
                  [(0, 0), (0.10, 0.6), (0.4, 1), (0.75, 0.85), (1, 0)], seed, tilt=9, formants=MOUTH, breath=0.05, wander=0.010, shake=(9, 0.006), rough=rough, air=(900, 6000))
        return outside(x, seed)
    return made


def alarm(beats, every, low, top, seed):
    """A llama's alarm: a shrill, shaking laugh of a call, each beat up and down, slowly sinking."""
    def made():
        r = np.random.default_rng(seed)
        parts = []
        for i in range(beats):
            sink = 1 - 0.035 * i
            s = every * r.uniform(0.78, 0.9)
            x = voice(s, [(0, low * sink), (0.4, top * sink * r.uniform(0.96, 1.04)), (1, low * 0.95 * sink)],
                      [(0, 0), (0.2, 0.8), (0.5, 1), (1, 0)], seed * 50 + i, tilt=6, formants=MOUTH, breath=0.09, wander=0.014, rough=0.3, air=(900, 7000))
            parts.append((i * every * r.uniform(0.98, 1.02), x / np.abs(x).max() * (0.75 if i == 0 else 1) * sink))
        y = np.zeros(int((beats * every + 0.3) * SR))
        for at, x in parts:
            k = int(at * SR)
            y[k: k + len(x)] += x[: len(y) - k]
        return outside(y[: int(beats * every * SR)], seed)
    return made


def breath_out(seconds, seed):
    """A short huff through the nose."""
    def made():
        r = np.random.default_rng(seed)
        n = int(seconds * SR)
        x = throat(r.normal(size=n), [(500, 400, -4), (1300, 600, 0), (2900, 900, -6)], 0.02) * curve([(0, 0), (0.15, 1), (0.4, 0.6), (1, 0)], n)
        return fade(x, 0.01, 0.01)
    return made


SLOTH = {
    "idle": [sloth(1.15, 2150, 1), sloth(0.85, 2020, 2), sloth(1.35, 2300, 3)],
    "chase": [sloth(0.95, 2480, 4, start=0.78), sloth(1.25, 2620, 5, start=0.8, crack=0.004), sloth(0.7, 2400, 6, start=0.75)],
    "struggle": [sloth(0.75, 2750, 7, start=0.72, crack=0.008), sloth(0.6, 2650, 8, start=0.7, crack=0.006), sloth(0.95, 2850, 9, start=0.75, crack=0.008)],
}
LLAMA = {
    "idle": [hum(0.75, [(0, 235), (0.5, 262), (1, 318)], 11), hum(0.95, [(0, 268), (0.35, 305), (0.7, 280), (1, 246)], 12), hum(0.5, [(0, 250), (0.6, 300), (1, 340)], 13), hum(1.1, [(0, 222), (0.3, 248), (0.75, 240), (1, 285)], 14)],
    "chase": [yelp(0.62, 330, 590, 15), alarm(6, 0.19, 480, 860, 16), yelp(0.75, 345, 455, 17, end=0.8), alarm(8, 0.17, 440, 800, 18)],
    "struggle": [yelp(0.55, 360, 660, 19, rough=0.2), yelp(0.8, 330, 540, 20, rough=0.25), yelp(0.45, 400, 620, 21, rough=0.2)],
}
