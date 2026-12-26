#!/usr/bin/env python3
"""Write and play the music of the rooster race: "Cluck and Run", a goofy chase tune.

An original tune for Farmerville (Alex asked for goofy chase music, 2026-12-26). It is in the
spirit of old comedy chases, a honking sax over a fast two-beat band, and borrows no melody. Its
hook is a cluck: four pecks on one note and a squawk up (buk buk buk buk BAWK).

The band is the FluidR3 GM sound font (Frank Wen, MIT licence), played by FluidSynth.

Outputs (in the same folder as this script):
    race_music.ogg    48 s, 48 bars at 240 beats a minute, loops without a seam

    pip install numpy mido      (and fluidsynth and ffmpeg on PATH)
    apt-get install fluidsynth fluid-soundfont-gm
    python3 assets/audio/make_race_music.py [OUTPUT FOLDER]
"""

import os
import subprocess
import sys
import tempfile

import mido
import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, fft_convolve, fft_filter, reverb_ir, to_ogg, write_wav

SOUND_FONT = os.environ.get("SOUND_FONT", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
BPM = 240
BARS = 48
EIGHTH = 240  # ticks
BAR = 8 * EIGHTH
KEY = 2  # the notes below are written in C; the band plays in D
SWING = 26  # ticks an off-beat eighth comes late: a lilt, not a shuffle
BEND = 4  # semitones a full pitch bend is worth
rng = np.random.default_rng(1963)

# --------------------------------------------------------------------------- #
# The tune. One string per bar: note, length in eighths. "." is a rest.
# ! = a squawk (scooped from below, growled), ' = short, ~ = falls off the end
# --------------------------------------------------------------------------- #
HOOK = [
    "G4'1 G4'1 G4'1 G4'1 E5!2 C5'2",
    "D5 1 C5 1 A4 1 C5 1 G4'2 . 2",
    "A4'1 A4'1 A4'1 A4'1 G5!2 E5'2",
    "F5 1 E5 1 C#5 1 E5 1 A4'2 . 2",
]
A1 = HOOK + [
    "D5 1 E5 1 F5 1 F#5 1 A5 1 F#5 1 D5'1 A4'1",
    "B4 1 C5 1 C#5 1 D5 1 F5 1 D5 1 B4'1 G4'1",
    "C5'2 G4'1 G#4'1 A4 1 B4 1 C5'2",
    ". 8",
]
A2 = HOOK + [
    "A5!2 F#5'1 D5'1 C5 1 D5 1 F#5 1 A5 1",
    "G5!2 F5'1 D5'1 B4 1 D5 1 F5 1 G5 1",
    "E5 1 D#5 1 E5'1 G5!3 E5'2",
    "C5'2 . 2 C5'1 . 3",
]
# Stop-time: the sax struts low down, a xylophone answers.
B = [
    "E4!2 G#4'1 B4'1 D5'1 B4'1 G#4'2",
    ". 8",
    "A4!2 C#5'1 E5'1 G5'1 E5'1 C#5'2",
    ". 8",
    "F#5 1 G5 1 F#5 1 D5 1 F#5 1 G5 1 F#5 1 D5 1",
    "G#5 1 A5 1 G#5 1 F#5 1 A5!3 . 1",
    "G4 1 G#4 1 A4 1 A#4 1 B4 1 C5 1 C#5 1 D5 1",
    "D#5 1 E5 1 F5 1 F#5 1 G5!~3 . 1",
]
A3 = HOOK + [
    "D5 1 F#5 1 A5 1 F#5 1 C6!2 A5'2",
    "B5 1 A5 1 G5 1 F5 1 D5 1 B4 1 G4'2",
    "E5 1 G5 1 E5 1 C5 1 D#5!2 E5'1 C5'1",
    "C5'1 . 1 G4'1 . 1 C5'2 . 2",
]
# The second strain, in F: the banjo and the fiddle have it first, then the sax goes berserk.
C1 = [
    "A4 2 C5'1 C5'1 F5 2 C5'2",
    "D5 1 C5 1 D5 1 F5 1 C5 2 A4'2",
    "A#4 2 D5'1 D5'1 G5 2 D5'2",
    "E5 1 D5 1 E5 1 G5 1 C5 2 . 2",
    "A5 2 F5'1 F5'1 C5 2 F5'2",
    "D5 1 F5 1 A#5 1 F5 1 D5 2 A#4'2",
    "A4 1 C5 1 F5 1 A5 1 G5 1 E5 1 C5 1 E5 1",
    "F5'2 . 2 F5'2 . 2",
]
C2 = [
    "A5 1 G#5 1 A5 1 C5 1 F5!2 C5'2",
    "D5 1 C#5 1 D5 1 F5 1 A5!~3 . 1",
    "A#5 1 A5 1 A#5 1 D5 1 G5!2 D5'2",
    "E5 1 D#5 1 E5 1 G5 1 A#5!~3 . 1",
    "C6 1 A5 1 F5 1 C5 1 A5 1 F5 1 C5 1 A4 1",
    "A#5 1 G5 1 D5 1 A#4 1 G5 1 D5 1 A#4 1 G4 1",
    "G4'1 G4'1 G4'1 G4'1 G4'1 G4'1 G4'1 G4'1",
    "B4 1 D5 1 F5 1 G#5 1 G5!~2 . 2",
]
TUNE = A1 + A2 + B + A3 + C1 + C2

# The chord of each bar; "/" splits it in two.
CHORDS = (
    ["C", "C", "A7", "A7", "D7", "G7", "C", "G7"]
    + ["C", "C", "A7", "A7", "D7", "G7", "C", "C/G7"]
    + ["E7", "E7", "A7", "A7", "D7", "D7", "G7", "G7"]
    + ["C", "C", "A7", "A7", "D7", "G7", "C", "C/C7"]
    + ["F", "F", "Gm", "C7", "F", "A#", "F/C7", "F"]
    + ["F", "F", "Gm", "C7", "F", "Gm", "G7", "G7"]
)
NAMES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def pitch(name):
    return NAMES[name[:-1]] + 12 * (int(name[-1]) + 1) + KEY


def chord(name):
    """Root (0 to 11) and the notes above it."""
    root = name.rstrip("m7")
    third = 3 if "m" in name else 4
    return (NAMES[root] + KEY) % 12, [0, third, 7] + ([10] if "7" in name else [])


def near(pc, low):
    """That note of the scale, the first at or above `low`."""
    return low + (pc - low) % 12


class Part:
    """One instrument: notes and bends, written out as a MIDI track of its own."""

    def __init__(self, program, drums=False):
        self.program, self.drums, self.events = program, drums, []

    def note(self, at, length, key, velocity, late=0):
        if at % (2 * EIGHTH) == EIGHTH:
            at += SWING
        at = max(0, int(at + late + rng.normal(0, 4)))
        velocity = int(np.clip(velocity + rng.normal(0, 4), 1, 127))
        self.events.append((at, 1, mido.Message("note_on", note=int(key), velocity=velocity)))
        self.events.append((at + max(20, int(length)), 0, mido.Message("note_off", note=int(key))))
        return at

    def slide(self, at, length, start, end):
        """Bends from `start` to `end` semitones."""
        for i in range(13):
            value = start + (end - start) * i / 12
            self.events.append((max(0, int(at + length * i / 12)), 0.5, mido.Message("pitchwheel", pitch=int(np.clip(value / BEND * 8191, -8191, 8191)))))

    def save(self, path):
        song = mido.MidiFile(ticks_per_beat=2 * EIGHTH)
        track = mido.MidiTrack()
        song.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM)))
        channel = 9 if self.drums else 0
        track.append(mido.Message("program_change", program=self.program, channel=channel))
        for control, value in ((101, 0), (100, 0), (6, BEND), (91, 0), (93, 0), (7, 110)):
            track.append(mido.Message("control_change", control=control, value=value, channel=channel))
        now = 0
        for at, _, message in sorted(self.events, key=lambda e: (e[0], e[1])):
            track.append(message.copy(channel=channel, time=at - now))
            now = at
        song.save(path)


def melody(bars):
    """(start, length, key, marks) of every note in the bars, starts from the first bar."""
    out = []
    for i, bar in enumerate(bars):
        at = 0
        words = bar.replace("!", "! ").replace("'", "' ").replace("~", "~ ").split()
        j = 0
        while j < len(words):
            name, marks = words[j], ""
            while name[-1] in "!'~":
                name, marks = name[:-1], marks + name[-1]
            j += 1
            while words[j] in ("~", "!", "'"):
                marks += words[j]
                j += 1
            length = int(words[j])
            j += 1
            if name != ".":
                out.append((i * BAR + at * EIGHTH, length * EIGHTH, pitch(name), marks))
            at += length
        assert at == 8, bar
    return out


def sing(part, notes, offset, shift=0, loud=100, scoop=True):
    for at, length, key, marks in notes:
        short = 0.5 if "'" in marks else 0.88
        accent = 18 if "!" in marks else (4 if at % (4 * EIGHTH) == 0 else -4)
        began = part.note(offset + at, length * short, key + shift, loud + accent)
        if scoop and "!" in marks:
            part.slide(began, 85, -3, 0)
        elif scoop and at % (2 * EIGHTH) == 0 and length > EIGHTH:
            part.slide(began, 45, -0.8, 0)
        if scoop and "~" in marks:
            part.slide(began + length * 0.45, length * 0.4, 0, -4)
            part.slide(began + length + 30, 1, 0, 0)


def compose():
    band = {
        "sax": Part(66), "sax2": Part(65), "growl": Part(66), "tuba": Part(58), "banjo": Part(105), "piano": Part(3),
        "fiddle": Part(110), "xylo": Part(13), "cluck": Part(59), "bone": Part(57), "whistle": Part(78),
        "drums": Part(0, True),
    }
    bar_at = lambda n: n * BAR

    # Lead: sax everywhere but the first half of the second strain.
    for start, bars in ((0, A1), (8, A2), (16, B), (24, A3), (40, C2)):
        notes = melody(bars)
        sing(band["sax"], notes, bar_at(start), loud=104)
        sing(band["growl"], [n for n in notes if "!" in n[3]], bar_at(start), loud=108)
    sing(band["fiddle"], melody(C1), bar_at(32), loud=98, scoop=False)
    sing(band["sax2"], melody(C1), bar_at(32), shift=-12, loud=70)
    # A second sax a chord note under the lead when the hook comes back.
    for start, bars in ((24, A3), (40, C2)):
        under = []
        for at, length, key, marks in melody(bars):
            root, tones = chord(CHORDS[start + at // BAR].split("/")[0])
            below = [k for k in range(key - 9, key - 2) if (k - root) % 12 in tones]
            under.append((at, length, below[-1], marks))
        sing(band["sax2"], under, bar_at(start), loud=86)

    # Rhythm: tuba on one and three, banjo and piano on two and four, and a banjo roll.
    for n in range(BARS):
        halves = CHORDS[n].split("/")
        stop = 16 <= n < 20  # stop-time: only the first beat of each bar...
        for beat in range(4):
            root, tones = chord(halves[min(beat // 2, len(halves) - 1)])
            at = bar_at(n) + beat * 2 * EIGHTH
            if beat % 2 == 0 and not (stop and beat):
                low = near(root, 36) if beat == 0 or len(halves) > 1 else near((root + 7) % 12, 33)
                band["tuba"].note(at, EIGHTH * 1.3, low, 112 if beat == 0 else 98)
            if stop and beat:
                continue
            keys = sorted(near((root + t) % 12, 57) for t in tones)
            if beat % 2 == 1 or stop:
                for i, key in enumerate(keys):
                    band["piano"].note(at, EIGHTH * 0.6, key + 12, 84)
                    band["banjo"].note(at, EIGHTH, key, 88, late=i * 7)
            if not stop:
                roll = [keys[0], keys[-1], keys[1], keys[-1] + 0]
                band["banjo"].note(at + EIGHTH, EIGHTH, roll[beat] + (12 if beat % 2 else 0), 74 if n < 32 or n >= 40 else 92)

    # Drums: a train beat on the snare, bass drum with the tuba, a cowbell and blocks for the clowning.
    KICK, SNARE, HAT, CRASH, SPLASH, COWBELL, HI_BLOCK, LO_BLOCK, CLAP = 36, 38, 42, 49, 55, 56, 76, 77, 39
    d = band["drums"]
    for n in range(BARS):
        at = bar_at(n)
        if 16 <= n < 20:
            d.note(at, 60, KICK, 110)
            d.note(at, 60, SPLASH if n % 2 == 0 else HAT, 90)
            if n % 2 == 0:
                for e in (2, 4, 6):
                    d.note(at + e * EIGHTH, 40, HAT, 58)
            continue
        fill = n % 8 == 7
        for e in range(8):
            strong = e in (2, 6)
            if not (fill and e >= 4):
                d.note(at + e * EIGHTH, 40, SNARE, 98 if strong else (46 if e % 2 else 34))
            d.note(at + e * EIGHTH, 40, HAT, 66 if e % 2 == 0 else 48)
        for e in (0, 4):
            d.note(at + e * EIGHTH, 60, KICK, 108)
        if n >= 24 and n not in (31, 47):  # claps once it gets going
            for e in (2, 6):
                d.note(at + e * EIGHTH, 40, CLAP, 72)
        if n % 8 == 0:
            d.note(at, 200, CRASH, 92)
        if fill:
            for i, (e, drum) in enumerate(((4, 50), (4.5, 50), (5, 48), (5.5, 48), (6, 45), (6.5, 45), (7, SNARE), (7.5, SNARE))):
                d.note(at + int(e * EIGHTH), 40, drum, 84 + 4 * i)
    for n in range(20, 24):  # ...and the roll that winds it up again
        for i in range(16):
            d.note(bar_at(n) + i * EIGHTH // 2, 30, SNARE, 40 + ((n - 20) * 16 + i))

    # The jokes. The xylophone answers in the stop-time.
    def run(part, at, names, step, loud, gate=0.8):
        for i, name in enumerate(names.split()):
            if name != ".":
                part.note(at + int(i * step), step * gate, pitch(name), loud)

    run(band["xylo"], bar_at(17), "E6 D6 B5 G#5 E5 G#5 E6 .", EIGHTH, 118)
    run(band["xylo"], bar_at(19), "G6 E6 C#6 A5 E5 A5 A6 .", EIGHTH, 118)
    run(band["xylo"], bar_at(33), ". . . . F6 A6 C7 .", EIGHTH, 92)
    run(band["xylo"], bar_at(39), ". . C6 D6 E6 G6 A#6 .", EIGHTH, 100)

    # Buk buk buk ba-GAWK, on a muted trumpet, where the sax stops for breath.
    def cluck(at, low, loud=112):
        for e in (0, 1, 2):
            t = band["cluck"].note(at + e * EIGHTH, 62, pitch(low), loud - 14)
            band["cluck"].slide(t, 60, 1.5, -2.5)
        t = band["cluck"].note(at + 3 * EIGHTH, EIGHTH * 2.3, pitch(low) + 7, loud + 10)
        band["cluck"].slide(t, 110, -4, 1.5)
        band["cluck"].slide(t + 130, 330, 1.5, -4)
        band["cluck"].slide(t + 700, 1, 0, 0)

    cluck(bar_at(7), "G4")
    cluck(bar_at(15) + 2 * EIGHTH, "G4")
    cluck(bar_at(35) + 3 * EIGHTH, "C5", 100)

    # Slide whistle up, trombone down.
    def glide(part, at, length, key, start, end, loud):
        part.slide(at - 5, 1, start, start)
        part.events.append((int(at), 1, mido.Message("note_on", note=key, velocity=loud)))
        part.slide(at + 10, length, start, end)
        part.events.append((int(at + length + 40), 0, mido.Message("note_off", note=key)))

    glide(band["whistle"], bar_at(23) + 2 * EIGHTH, 5 * EIGHTH, pitch("G5") + 4, -4, 4, 100)
    glide(band["whistle"], bar_at(41) + 5 * EIGHTH, 3 * EIGHTH, pitch("A5"), 4, -4, 84)
    glide(band["bone"], bar_at(47) + 4 * EIGHTH, 3 * EIGHTH, pitch("G3"), 4, -3, 118)
    glide(band["bone"], bar_at(31) + 5 * EIGHTH, 2.6 * EIGHTH, pitch("C4"), -4, 0, 116)
    for n in (1, 3, 9, 11, 25, 27):  # the horn's "wah" under the end of each hook
        glide(band["bone"], bar_at(n) + 6 * EIGHTH, 1.5 * EIGHTH, near(chord(CHORDS[n])[0], 50), -3, 0, 104)
    return band


# How loud each one is, where it sits from left (-1) to right (1), and how much room is on it.
MIX = {
    "sax": (1.0, 0.0, 0.16), "sax2": (0.5, 0.3, 0.2), "growl": (0.34, 0.0, 0.1), "tuba": (0.62, -0.05, 0.05),
    "banjo": (0.5, -0.45, 0.1), "piano": (0.42, 0.42, 0.12), "fiddle": (0.62, 0.12, 0.2), "xylo": (0.6, 0.35, 0.22),
    "cluck": (0.72, 0.2, 0.14), "bone": (0.55, -0.35, 0.16), "whistle": (0.5, 0.25, 0.25), "drums": (0.7, 0.0, 0.1),
}


def play(part, folder, name):
    midi, wav = os.path.join(folder, name + ".mid"), os.path.join(folder, name + ".wav")
    part.save(midi)
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.6", "-R", "0", "-C", "0", "-r", str(SR), "-O", "float", "-T", "wav", "-F", wav, SOUND_FONT, midi],
                   check=True, stdout=subprocess.DEVNULL)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "f4").astype(float)


def loop(x, length):
    """What rings on after the last bar goes under the first one."""
    out = np.zeros(length)
    for start in range(0, len(x), length):
        piece = x[start:start + length]
        out[: len(piece)] += piece
    return out


def tone(name, x):
    if name == "sax":
        x = x / np.abs(x).max()
        return np.tanh(2.2 * x) * 0.75 + 0.3 * fft_filter(x, lo=1500, hi=5000, order=2)
    if name == "growl":  # a throat rattle on the squawks
        x = x / np.abs(x).max()
        t = np.arange(len(x)) / SR
        return fft_filter(np.tanh(6 * x) * (0.65 + 0.35 * np.tanh(3 * np.sin(2 * np.pi * 34 * t))), lo=350, hi=4500, order=2)
    if name in ("banjo", "piano"):
        return fft_filter(x, lo=220, order=2)
    return x


def loudness(x):
    """Level of the louder parts of a track, so that the mix doesn't depend on the sound font's own levels."""
    n = SR // 10
    parts = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
    return np.sqrt(np.mean(parts[parts > parts.max() * 0.2] ** 2))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else base.OUT
    length = BARS * 4 * 60 * SR // BPM
    room = [reverb_ir(0.9, 0.7, predelay=0.012, seed=s) for s in (4, 5)]
    mix = np.zeros((length, 2))
    with tempfile.TemporaryDirectory() as folder:
        for name, part in compose().items():
            gain, pan, wet = MIX[name]
            x = tone(name, play(part, folder, name))
            x *= 0.12 * gain / loudness(x)
            angle = (pan + 1) * np.pi / 4
            for side, level in enumerate((np.cos(angle), np.sin(angle))):
                mix[:, side] += loop(x * level * np.sqrt(2), length)
                mix[:, side] += loop(fft_convolve(x, room[side]) * wet, length)
    for side in range(2):
        mix[:, side] = fft_filter(mix[:, side], lo=45, hi=15000, order=2, circular=True)
    mix = np.tanh(0.75 * mix / np.percentile(np.abs(mix), 99.7))  # only the drum hits are rounded off
    mix *= 10 ** (-4 / 20) / np.abs(mix).max()  # Ogg adds a little to the peaks
    base.OUT = out
    wav = write_wav("race_music.wav", mix)
    print(to_ogg(wav), "%.3f s" % (len(mix) / SR))
    os.remove(wav)


if __name__ == "__main__":
    main()
