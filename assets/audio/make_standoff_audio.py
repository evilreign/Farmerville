#!/usr/bin/env python3
"""Generate the Western-standoff sound effects for Farmerville.

All audio is synthesised from scratch (no samples) and the whistle melody is an
original composition written for this game.

Outputs (in the same folder as this script):
    standoff_whistle.wav / .ogg  ~4.5 s lonely whistle + low twang guitar + wind
    standoff_sting.wav   / .ogg  ~1.2 s "draw!" sting (guitar hit + whip/whistle)
    wind_loop.wav        / .ogg  ~6 s seamlessly looping desert wind
    previews/*.png               waveform + spectrogram of each file

Requirements: python3, numpy. Optional: matplotlib (previews), ffmpeg with
libvorbis on PATH (OGG export).

    pip install numpy matplotlib
    python3 assets/audio/make_standoff_audio.py
"""

import os
import shutil
import subprocess
import wave

import numpy as np

SR = 44100
OUT = os.path.dirname(os.path.abspath(__file__))
PEAK_DBFS = -1.0
rng = np.random.default_rng(1873)  # fixed seed -> reproducible output


# --------------------------------------------------------------------------- #
# DSP helpers (numpy only)
# --------------------------------------------------------------------------- #
def fft_filter(x, lo=None, hi=None, order=4, circular=False):
    """Zero-phase Butterworth-shaped band filter applied in the FFT domain."""
    n = len(x) if circular else int(2 ** np.ceil(np.log2(len(x) * 2)))
    X = np.fft.rfft(x, n)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if hi is not None:
        g /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo is not None:
        with np.errstate(divide="ignore"):
            g /= np.sqrt(1 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * g, n)[: len(x)]


def fft_convolve(x, h):
    n = len(x) + len(h) - 1
    m = int(2 ** np.ceil(np.log2(n)))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)[:n]


def smooth(x, ms):
    """Moving-average smoothing (for control signals)."""
    k = max(1, int(SR * ms / 1000))
    return np.convolve(x, np.ones(k) / k, mode="same")


def reverb_ir(seconds, rt60, bright_start=7000, bright_end=1500, predelay=0.015, seed=0):
    """Exponentially decaying noise impulse response that darkens over time."""
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    noise = r.standard_normal(n)
    # crossfade between a bright and a dark version so the tail gets duller
    bright = fft_filter(noise, lo=120, hi=bright_start, order=2)
    dark = fft_filter(noise, lo=120, hi=bright_end, order=2)
    mix = np.clip(t / (rt60 * 0.5), 0, 1)
    ir = (1 - mix) * bright + mix * dark
    ir *= np.exp(-6.91 * t / rt60)
    ir[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    ir = np.concatenate([np.zeros(int(predelay * SR)), ir])
    return ir / np.sqrt(np.sum(ir ** 2))


def canyon_echo(x, delay, feedback, repeats=5, lp=2500):
    """Discrete, progressively darker echoes (slap off a canyon wall)."""
    d = int(delay * SR)
    y = np.zeros(len(x) + d * repeats)
    y[: len(x)] += x
    tap = x.copy()
    for i in range(1, repeats + 1):
        tap = fft_filter(tap, hi=lp, order=1) * feedback
        y[i * d: i * d + len(tap)] += tap
    return y


def karplus_strong(freq, dur, brightness=0.5, decay=0.996, pick_pos=0.18, seed=0):
    """Plucked string. Excitation is filtered noise with a pick-position comb."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    p = SR / freq
    N = int(p)
    frac = p - N
    exc = r.uniform(-1, 1, N)
    # soften the pluck (lower brightness -> rounder thumb pluck)
    for _ in range(int((1 - brightness) * 6)):
        exc = 0.5 * (exc + np.roll(exc, 1))
    # pick-position comb filter: removes harmonics with a node at the pick point
    k = max(1, int(pick_pos * N))
    exc = exc - np.roll(exc, k)
    exc -= exc.mean()
    buf = np.zeros(n + N + 2)
    buf[:N] = exc
    # first-order allpass for fractional delay tuning
    c = (1 - frac) / (1 + frac)
    ap_prev_in = 0.0
    ap_prev_out = 0.0
    for i in range(N, n + N):
        a = buf[i - N]
        b = buf[i - N + 1] if i - N + 1 < i else a
        lp = decay * 0.5 * (a + b)
        out = c * lp + ap_prev_in - c * ap_prev_out
        ap_prev_in, ap_prev_out = lp, out
        buf[i] = out
    return buf[N: N + n]


def spring_reverb(x, seed=3):
    """Cheap spring-tank flavour: dispersive allpass chain + short feedback."""
    y = x.copy()
    for d, g in [(37, 0.6), (53, 0.6), (71, 0.55), (97, 0.5), (131, 0.5)]:
        out = np.zeros_like(y)
        buf_in = np.concatenate([np.zeros(d), y])
        # allpass: out[n] = -g*x[n] + x[n-d] + g*out[n-d]  (vectorised in blocks)
        for start in range(0, len(y), d):
            end = min(start + d, len(y))
            prev = out[start - d: end - d] if start >= d else np.zeros(end - start)
            out[start:end] = -g * y[start:end] + buf_in[start:end] + g * prev
        y = out
    ir = reverb_ir(1.6, 1.2, bright_start=4500, bright_end=1200, predelay=0.03, seed=seed)
    wet = fft_convolve(y, ir)[: len(x)]
    return 0.75 * x + 0.35 * wet


def normalise(x, dbfs=PEAK_DBFS):
    x = x - np.mean(x, axis=0)
    return x * (10 ** (dbfs / 20) / np.max(np.abs(x)))


def fade(x, fin=0.0, fout=0.0):
    x = x.copy()
    if fin:
        k = int(fin * SR)
        x[:k] *= (np.sin(np.linspace(0, np.pi / 2, k)) ** 2)[:, None] if x.ndim > 1 else np.sin(np.linspace(0, np.pi / 2, k)) ** 2
    if fout:
        k = int(fout * SR)
        env = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
        x[-k:] *= env[:, None] if x.ndim > 1 else env
    return x


def write_wav(name, x):
    path = os.path.join(OUT, name)
    x = np.atleast_2d(x.T).T if x.ndim == 1 else x
    data = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(data.shape[1] if data.ndim > 1 else 1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    return path


def to_ogg(wav_path):
    if not shutil.which("ffmpeg"):
        print("  (ffmpeg not found - skipping OGG)")
        return None
    ogg = wav_path[:-4] + ".ogg"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path,
         "-c:a", "libvorbis", "-q:a", "5", ogg],
        check=True,
    )
    return ogg


def stereo(left, right):
    n = max(len(left), len(right))
    out = np.zeros((n, 2))
    out[: len(left), 0] = left
    out[: len(right), 1] = right
    return out


# --------------------------------------------------------------------------- #
# Whistle voice
# --------------------------------------------------------------------------- #
def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def whistle(notes, total, seed=0):
    """Synthesise a human whistle.

    notes: list of dicts with keys
        start, dur   seconds
        midi         target pitch
        scoop        cents below target the note starts from (pitch scoop)
        fall         cents the pitch falls over the last 'fall_t' seconds (0 = none)
        vib          max vibrato depth in cents (grows over the note)
        amp          relative loudness
    Notes may overlap slightly; pitch glides legato between consecutive notes.
    """
    r = np.random.default_rng(seed)
    n = int(total * SR)
    t = np.arange(n) / SR
    cents = np.zeros(n)        # pitch offset in cents relative to MIDI 0 * 100
    vib_depth = np.zeros(n)
    amp = np.zeros(n)
    attack = np.zeros(n)       # breathy attack envelope

    for i, nt in enumerate(notes):
        s, d = nt["start"], nt["dur"]
        i0, i1 = int(s * SR), min(n, int((s + d) * SR))
        tt = t[i0:i1] - s
        target = nt["midi"] * 100.0
        # scoop: exponential approach from below
        sc = nt.get("scoop", 60) * np.exp(-tt / nt.get("scoop_t", 0.045))
        c = target - sc
        # optional fall-off at the end (classic lonesome drop)
        if nt.get("fall", 0):
            ft = nt.get("fall_t", 0.5)
            x = np.clip((tt - (d - ft)) / ft, 0, 1)
            c -= nt["fall"] * x ** 2
        cents[i0:i1] = c
        # vibrato that blooms on long notes
        grow = np.clip((tt - 0.18) / max(0.3, d * 0.6), 0, 1) ** 1.5
        vib_depth[i0:i1] = nt.get("vib", 25) * grow
        # amplitude: soft airy attack, swell, gentle release
        a_t = nt.get("attack", 0.05)
        env = np.minimum(1, tt / a_t) ** 1.5
        swell = 1 + nt.get("swell", 0.15) * np.sin(np.pi * np.clip(tt / d, 0, 1))
        rel_t = nt.get("release", 0.07)
        rel = np.clip((d - tt) / rel_t, 0, 1) ** 1.2
        amp[i0:i1] = np.maximum(amp[i0:i1], nt.get("amp", 1.0) * env * swell * rel)
        attack[i0:i1] += np.exp(-tt / 0.035) * nt.get("amp", 1.0)

    # fill tiny gaps in pitch so phase/pitch stays continuous (legato glides)
    filled = cents.copy()
    last = filled[np.nonzero(filled)[0][0]]
    for i in range(n):
        if filled[i] == 0:
            filled[i] = last
        else:
            last = filled[i]
    filled = smooth(filled, 12)  # glide between notes

    # vibrato: ~5.3 Hz with a little rate wander
    rate = 5.3 + 0.4 * smooth(r.standard_normal(n), 300) * 8
    vib_phase = 2 * np.pi * np.cumsum(rate) / SR
    vib = smooth(vib_depth, 40) * np.sin(vib_phase)
    # slow human pitch drift (a few cents)
    drift = 6 * smooth(r.standard_normal(n), 120) * 25
    f = 440.0 * 2 ** ((filled + vib + drift - 6900) / 1200)
    phase = 2 * np.pi * np.cumsum(f) / SR

    amp = smooth(amp, 8)
    # jitter in the airflow
    amp *= 1 + 0.04 * smooth(r.standard_normal(n), 15) * 6

    tone = np.sin(phase) + 0.035 * np.sin(2 * phase + 0.4) + 0.008 * np.sin(3 * phase)
    # narrowband breath noise riding on the pitch (noise ring-modulated to f)
    nb = smooth(r.standard_normal(n), 2.5)
    nb /= np.std(nb) + 1e-9
    breath_tone = nb * np.sin(phase + 1.1)
    # broadband air, strongest at attacks, kept below harsh range
    air = fft_filter(r.standard_normal(n), lo=1800, hi=6000, order=2)
    air /= np.std(air) + 1e-9
    air_env = 0.035 * amp + 0.10 * smooth(attack, 5)

    y = amp * (tone + 0.10 * breath_tone) + air_env * air
    return y


# --------------------------------------------------------------------------- #
# 1. Standoff whistle
# --------------------------------------------------------------------------- #
# Original melody, D Aeolian, whistled one octave up (fundamentals ~1.3-2.4 kHz):
#   E6 (pickup) -> leap up a minor 7th to D7 (long, blooming vibrato)
#   -> slow bend down to C7 -> drop a perfect 5th to F6 -> step up to G6
#   -> long A6 that sags/falls away at the end (left unresolved for suspense).
MELODY = [
    dict(start=0.00, dur=0.30, midi=88, scoop=90, vib=0,  amp=0.75, attack=0.025, swell=0.0),   # E6
    dict(start=0.30, dur=1.15, midi=98, scoop=140, scoop_t=0.08, vib=28, amp=1.0, swell=0.25),   # D7
    dict(start=1.45, dur=0.42, midi=96, scoop=-60, scoop_t=0.12, vib=12, amp=0.85),              # C7 (bend down into it)
    dict(start=1.87, dur=0.55, midi=89, scoop=70, vib=14, amp=0.9),                              # F6
    dict(start=2.42, dur=0.24, midi=91, scoop=40, vib=0,  amp=0.8, attack=0.03),                 # G6
    dict(start=2.66, dur=1.25, midi=93, scoop=60, vib=32, amp=1.0, swell=0.3,
         fall=260, fall_t=0.45, release=0.40),                                                   # A6, falls off
]


def make_whistle():
    total = 4.6
    n = int(total * SR)
    w = whistle(MELODY, 3.95, seed=11)

    # low twangy guitar: open low E, then a low D under the F6
    g = np.zeros(n)
    for start, hz, amp_, seed in [(0.02, midi_hz(40), 1.0, 5), (1.87, midi_hz(38), 0.8, 6)]:
        note = karplus_strong(hz, total - start, brightness=0.6, decay=0.9975, seed=seed)
        tt = np.arange(len(note)) / SR
        note *= 1 - 0.28 * (0.5 - 0.5 * np.cos(2 * np.pi * 5.6 * tt)) * np.clip(tt / 0.4, 0, 1)  # tremolo
        i0 = int(start * SR)
        g[i0: i0 + len(note)] += amp_ * note[: n - i0]
    g = fft_filter(g, lo=50, hi=2500, order=3)
    g = spring_reverb(g)
    g /= np.max(np.abs(g))

    # soft wind bed
    wind = make_wind_mono(n, gust_seed=21, circular=False)
    wind /= np.max(np.abs(wind))
    wind *= np.clip(np.arange(n) / (0.3 * SR), 0, 1)

    # whistle reverb: big wide hall + canyon echo
    wpad = np.concatenate([w, np.zeros(n - len(w))])
    echo = canyon_echo(wpad * 0.9, delay=0.41, feedback=0.32, repeats=4, lp=2600)[:n]
    irL = reverb_ir(3.2, 2.6, seed=101)
    irR = reverb_ir(3.2, 2.6, seed=202)
    wetL = fft_convolve(echo, irL)[:n]
    wetR = fft_convolve(echo, irR)[:n]
    # echoes panned slightly opposite sides for width
    echoL = canyon_echo(wpad, 0.41, 0.30, 4, 2600)[:n] - wpad
    echoR = canyon_echo(wpad, 0.47, 0.28, 4, 2400)[:n] - wpad

    wn = np.max(np.abs(wpad))
    L = wpad / wn * 0.58 + 0.24 * echoL / wn + 0.48 * wetL / np.max(np.abs(wetL))
    R = wpad / wn * 0.58 + 0.24 * echoR / wn + 0.48 * wetR / np.max(np.abs(wetR))
    L += 0.42 * g + 0.07 * wind
    R += 0.38 * g + 0.07 * np.roll(wind, 9001)
    mix = stereo(L, R)
    mix = fade(mix, fin=0.004, fout=0.6)
    return normalise(mix)


# --------------------------------------------------------------------------- #
# 2. Draw! sting
# --------------------------------------------------------------------------- #
def make_sting():
    total = 1.25
    n = int(total * SR)
    t = np.arange(n) / SR

    # dramatic low power-chord pluck: E2 + B2 + E3 strummed fast, hard pick
    g = np.zeros(n)
    for k, (m, a) in enumerate([(40, 1.0), (47, 0.7), (52, 0.5), (28 + 12, 0.0)]):
        if a == 0:
            continue
        i0 = int(k * 0.008 * SR)
        note = karplus_strong(midi_hz(m), total, brightness=0.9, decay=0.993, pick_pos=0.12, seed=40 + k)
        g[i0:] += a * note[: n - i0]
    g = fft_filter(g, lo=55, hi=5000, order=2)
    # slight saturation for bite
    g = np.tanh(2.2 * g / np.max(np.abs(g)))
    g = fft_filter(g, hi=3800, order=2)
    g = spring_reverb(g, seed=9)
    g /= np.max(np.abs(g))

    # whip-crack transient: very short bright noise burst with a fast sweep
    crack = rng.standard_normal(n)
    crack = fft_filter(crack, lo=900, hi=7000, order=2)
    crack *= np.exp(-t / 0.012) * (t < 0.08)
    crack /= np.max(np.abs(crack))
    # "fwip" swoosh leading into the crack (air moving)
    sw = fft_filter(rng.standard_normal(n), lo=600, hi=4000, order=2)
    sw *= np.exp(-((t - 0.0) / 0.04) ** 2)
    sw /= np.max(np.abs(sw))

    # quick rising whistle "fweet" (original gesture: 1 kHz -> 2.2 kHz)
    wt = t[t < 0.32]
    f = 1050 + 1150 * (1 - np.exp(-wt / 0.05))
    env = np.minimum(1, wt / 0.01) * np.exp(-np.maximum(0, wt - 0.06) / 0.08)
    fw = env * np.sin(2 * np.pi * np.cumsum(f) / SR)
    fweet = np.zeros(n)
    fweet[: len(fw)] = fw

    dry = 0.85 * g + 0.8 * crack + 0.25 * sw + 0.30 * fweet
    irL = reverb_ir(1.5, 1.3, seed=303)
    irR = reverb_ir(1.5, 1.3, seed=404)
    wetL = fft_convolve(dry, irL)[:n]
    wetR = fft_convolve(dry, irR)[:n]
    s = np.max(np.abs(wetL))
    L = dry + 0.5 * wetL / s
    R = dry + 0.5 * wetR / s
    mix = stereo(L, R)
    mix = fade(mix, fin=0.001, fout=0.35)
    return normalise(mix)


# --------------------------------------------------------------------------- #
# 3. Wind
# --------------------------------------------------------------------------- #
def make_wind_mono(n, gust_seed=0, circular=True):
    """Soft desert wind. With circular=True the result is exactly periodic in n
    samples (FFT filtering is circular and gusts use whole cycles), so it loops
    without any seam."""
    r = np.random.default_rng(gust_seed)
    t = np.arange(n) / n  # 0..1 over the buffer
    # broadband low rumble/air
    base = fft_filter(r.standard_normal(n), lo=90, hi=900, order=2, circular=circular)
    # a moaning resonant band whose loudness follows gusts
    band = fft_filter(r.standard_normal(n), lo=320, hi=700, order=4, circular=circular)
    hiss = fft_filter(r.standard_normal(n), lo=1200, hi=3500, order=2, circular=circular)
    base /= np.std(base); band /= np.std(band); hiss /= np.std(hiss)

    def gusts(cycles, phases, weights):
        g = sum(w * np.sin(2 * np.pi * c * t + p) for c, p, w in zip(cycles, phases, weights))
        return g

    ph = r.uniform(0, 2 * np.pi, 4)
    g1 = 0.55 + 0.45 * gusts([1, 2, 3], ph[:3], [0.6, 0.3, 0.15])
    g2 = 0.5 + 0.5 * np.clip(gusts([1, 3, 5], ph[1:4], [0.5, 0.4, 0.2]), -1, 1)
    g2 = np.maximum(g2, 0) ** 1.5
    return 1.0 * g1 * base + 0.55 * g2 * band + 0.05 * g1 * hiss


def make_wind_loop():
    n = int(6.0 * SR)
    L = make_wind_mono(n, gust_seed=7, circular=True)
    R = make_wind_mono(n, gust_seed=8, circular=True)
    # keep some correlation so it's wide but not phasey
    mix = stereo(0.75 * L + 0.25 * R, 0.25 * L + 0.75 * R)
    # wind is ambient: normalise lower than effects, ~-6 dBFS peak is enough
    # but the brief asks for ~-1 dBFS; set volume in Roblox (Sound.Volume).
    return normalise(mix)


# --------------------------------------------------------------------------- #
# Previews
# --------------------------------------------------------------------------- #
def preview(name, x):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  (matplotlib not installed - skipping preview)")
        return
    os.makedirs(os.path.join(OUT, "previews"), exist_ok=True)
    mono = x.mean(axis=1) if x.ndim > 1 else x
    t = np.arange(len(mono)) / SR
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for ch in range(x.shape[1] if x.ndim > 1 else 1):
        a1.plot(t, x[:, ch] if x.ndim > 1 else x, lw=0.4, alpha=0.7)
    a1.axhline(10 ** (PEAK_DBFS / 20), color="r", lw=0.6, ls="--")
    a1.axhline(-(10 ** (PEAK_DBFS / 20)), color="r", lw=0.6, ls="--")
    a1.set_ylim(-1.05, 1.05)
    a1.set_ylabel("amplitude")
    a1.set_title(f"{name}  peak {20*np.log10(np.max(np.abs(x))):.2f} dBFS, {len(mono)/SR:.2f} s")
    a2.specgram(mono, NFFT=2048, Fs=SR, noverlap=1536, cmap="magma", vmin=-130)
    a2.set_ylim(0, 8000)
    a2.set_ylabel("Hz")
    a2.set_xlabel("s")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "previews", name.replace(".wav", ".png")), dpi=90)
    plt.close(fig)


def main():
    jobs = [
        ("standoff_whistle.wav", make_whistle),
        ("standoff_sting.wav", make_sting),
        ("wind_loop.wav", make_wind_loop),
    ]
    for name, fn in jobs:
        x = fn()
        p = write_wav(name, x)
        o = to_ogg(p)
        peak = 20 * np.log10(np.max(np.abs(x)))
        print(f"{name}: {len(x)/SR:.2f} s, peak {peak:.2f} dBFS" + (f", + {os.path.basename(o)}" if o else ""))
        preview(name, x)


if __name__ == "__main__":
    main()
