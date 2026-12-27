#!/usr/bin/env python3
"""Write and play the background music: one tune for the farm world, one theme for World 1.

Both are original tunes for Farmerville (Alex asked for them on 2026-12-26).

"Morning Chores" (farm): an easy country tune in G. Picked guitar and upright bass, with a
whistle, a fiddle and a harmonica taking turns, and room to breathe before it starts over.

"Into the Wild" (World 1): one theme in D in three arrangements, for the three kinds of land in
the valley. The meadow has a flute and a fiddle over strummed guitar; the jungle turns the theme
minor, for pan flute, marimba and hand drums; the savannah sings it, over kalimba, balafon and
drums. All three have the same speed, length and roots, so the game can fade from one to another
in the middle of the tune (src/client/Music.luau).

The band is the FluidR3 GM sound font (Frank Wen, MIT licence), played by FluidSynth.

Outputs (in the same folder as this script), all looping without a seam:
    music_farm.ogg                                                   120 s
    music_meadow.ogg, music_jungle.ogg, music_savannah.ogg     110 s each

    pip install numpy mido      (and fluidsynth and ffmpeg on PATH)
    apt-get install fluidsynth fluid-soundfont-gm
    python3 assets/audio/make_world_music.py [OUTPUT FOLDER] [farm meadow jungle savannah]
"""

import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import mido
import numpy as np

import make_standoff_audio as base
from make_standoff_audio import SR, fft_convolve, fft_filter, reverb_ir, to_ogg, write_wav

SOUND_FONT = os.environ.get("SOUND_FONT", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
EIGHTH = 240  # ticks
BAR = 8 * EIGHTH
BARS = 48
LOUDNESS = -20.0  # LUFS, the same for all, so one volume in the game suits them all

# --------------------------------------------------------------------------- #
# The tunes. One string per bar: note, length in eighths. "." is a rest.
# --------------------------------------------------------------------------- #
FARM_BPM = 96
FARM_A = [
    "D4 1 E4 1 G4 2 A4 1 B4 3",
    "B4 1 A4 1 G4 2 E4 2 D4 2",
    "E4 1 G4 1 C5 3 B4 1 G4 2",
    "B4 3 A4 1 G4 4",
    "E4 1 G4 1 B4 3 A4 1 G4 2",
    "E4 2 G4 1 A4 1 G4 4",
    "A4 2 B4 1 A4 1 D4 2 E4 1 F#4 1",
    "A4 6 . 2",
]
FARM_A2 = FARM_A[:5] + [
    "C5 2 B4 1 A4 1 G4 2 E4 2",
    "D4 2 G4 1 B4 1 A4 2 F#4 2",
    "G4 6 . 2",
]
FARM_B = [
    "E5 3 D5 1 C5 2 G4 2",
    "D5 3 B4 1 G4 4",
    "C5 2 B4 1 A4 1 E5 2 C5 2",
    "B4 6 G4 1 A4 1",
    "C5 3 D5 1 E5 2 G5 2",
    "D5 2 B4 2 G4 2 B4 2",
    "A4 1 B4 1 C5 2 A4 2 F#4 2",
    "D5 5 . 3",
]
FARM_C = [
    "B4 6 A4 1 G4 1",
    "E4 6 . 2",
    "G4 4 A4 2 C5 2",
    "E5 6 . 2",
    "D5 4 B4 4",
    "B4 2 G4 2 D4 4",
    "F#4 4 A4 4",
    "D5 6 . 2",
]
FARM_CHORDS = (
    "G G C G Em C D D".split() + "G G C G Em C G/D G".split() + "C G Am Em C G D7 D".split()
    + "G G C G Em C G/D G".split() + "Em Em C C G G D D".split() + "G C G D G C D D7".split()
)

WILD_BPM = 105
WILD_A = [
    "D4 2 A4 3 G4 1 F#4 1 E4 1",
    "G4 3 E4 1 C4 2 E4 2",
    "D4 2 G4 3 A4 1 B4 2",
    "A4 6 . 2",
    "D4 2 A4 3 B4 1 A4 1 F#4 1",
    "G4 2 E4 2 C5 3 B4 1",
    "B4 2 A4 1 G4 1 D4 2 G4 2",
    "E4 6 . 2",
]
WILD_A2 = WILD_A[:4] + [
    "D5 3 C5 1 A4 2 F#4 2",
    "G4 2 A4 1 C5 1 E5 2 C5 2",
    "D5 3 B4 1 G4 2 B4 2",
    "D5 6 . 2",
]
WILD_B = [
    "E5 3 D5 1 C5 2 A4 2",
    "C5 3 B4 1 G4 4",
    "B4 2 D5 2 G5 3 E5 1",
    "D5 6 A4 2",
    "C5 2 A4 1 C5 1 E5 2 D5 2",
    "E5 2 C5 2 G4 4",
    "A4 1 B4 1 D5 2 B4 2 G4 2",
    "A4 6 . 2",
]
WILD_C = ["A4 8", "F#4 4 G4 2 F#4 2", "E4 6 G4 2", "C5 6 . 2", "B4 6 A4 2", "G4 4 D4 4", "A4 7 . 1", ". 8"]
WILD_CHORDS = (
    "D C G D D C G Am".split() + "D C G D D C G D".split() + "Am C G D Am C G Am".split()
    + "D D C C G G D D".split() + "D C G D D C G D".split() + "D C G D D C G Am".split()
)
NAMES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def pitch(name):
    return NAMES[name[:-1]] + 12 * (int(name[-1]) + 1)


def near(pc, low):
    """That note of the scale, the first at or above `low`."""
    return low + (pc - low) % 12


class Part:
    """One instrument: its notes, written out as a MIDI file of its own."""

    def __init__(self, song, program, drums=False):
        self.song, self.program, self.drums, self.events = song, program, drums, []

    def note(self, at, length, key, velocity, late=0):
        rng = self.song.rng
        if at % (2 * EIGHTH) == EIGHTH:
            at += self.song.swing
        at = max(0, int(at + late + rng.normal(0, 5)))
        velocity = int(np.clip(velocity + rng.normal(0, 4), 1, 127))
        self.events.append((at, 1, mido.Message("note_on", note=int(key), velocity=velocity)))
        self.events.append((at + max(20, int(length)), 0, mido.Message("note_off", note=int(key))))

    def swell(self, at, length, low, high):
        """Louder to the middle and back, for held notes."""
        for i in range(17):
            value = low + (high - low) * np.sin(np.pi * i / 16)
            self.events.append((int(at + length * i / 16), 0.5, mido.Message("control_change", control=11, value=int(value))))

    def save(self, path):
        song = mido.MidiFile(ticks_per_beat=2 * EIGHTH)
        track = mido.MidiTrack()
        song.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(self.song.bpm)))
        channel = 9 if self.drums else 0
        track.append(mido.Message("program_change", program=self.program, channel=channel))
        for control, value in ((91, 0), (93, 0), (7, 110)):
            track.append(mido.Message("control_change", control=control, value=value, channel=channel))
        now = 0
        for at, _, message in sorted(self.events, key=lambda e: (e[0], e[1])):
            track.append(message.copy(channel=channel, time=at - now))
            now = at
        song.save(path)


class Song:
    def __init__(self, bpm, chords, swing=0, minor=False, seed=1):
        assert len(chords) == BARS
        self.bpm, self.chords, self.swing, self.minor = bpm, chords, swing, minor
        self.rng = np.random.default_rng(seed)
        self.parts, self.mix = {}, {}

    def part(self, name, program, gain, pan, wet, drums=False):
        """gain, from left (-1) to right (1), and how much room is on it."""
        self.parts[name] = Part(self, program, drums)
        self.mix[name] = (gain, pan, wet)
        return self.parts[name]

    def bend(self, key):
        """The jungle is the same theme with its third lowered."""
        return key - 1 if self.minor and key % 12 == NAMES["F#"] else key

    def chord(self, bar, beat=0):
        """Root (0 to 11) and the notes of the chord at that beat."""
        halves = self.chords[bar].split("/")
        name = halves[min(beat // 2, len(halves) - 1)]
        root = NAMES[re.sub("[m7]", "", name)]
        tones = [root, root + (3 if "m" in name else 4), root + 7] + ([root + 10] if "7" in name else [])
        return root, [self.bend(t % 12 + 60) % 12 for t in tones]

    def melody(self, bars):
        """(start, length, key) of every note, starts from the first bar."""
        out = []
        for i, bar in enumerate(bars):
            words, at = bar.split(), 0
            for name, length in zip(words[::2], map(int, words[1::2])):
                if name != ".":
                    out.append((i * BAR + at * EIGHTH, length * EIGHTH, self.bend(pitch(name))))
                at += length
            assert at == 8, bar
        return out

    def sing(self, part, bars, start, shift=0, loud=88, gate=0.93, held=False):
        for at, length, key in self.melody(bars):
            on_beat = 5 if at % (4 * EIGHTH) == 0 else -3
            part.note(start * BAR + at, length * gate, key + shift, loud + on_beat)
            if held and length >= 3 * EIGHTH:
                part.swell(start * BAR + at, length, 92, 122)

    def under(self, part, bars, start, loud=70, shift=0):
        """A second voice: the chord note a third to a sixth below the tune."""
        for at, length, key in self.melody(bars):
            if length < 2 * EIGHTH:
                continue
            _, tones = self.chord(start + at // BAR, at % BAR // (2 * EIGHTH))
            below = [k for k in range(key - 9, key - 2) if k % 12 in tones]
            part.note(start * BAR + at, length * 0.93, below[-1] + shift, loud)

    def pad(self, part, bars, low, loud=62):
        """Held chords, each note moving to the nearest of the next."""
        for n in bars:
            _, tones = self.chord(n)
            for t in tones[:3]:
                part.note(n * BAR, BAR * 1.02, near(t, low), loud)
            part.swell(n * BAR, BAR, 84, 112)

    def pick(self, part, bars, pattern, low, loud):
        """A picking pattern, a digit an eighth: chord notes from the bottom up, "." rests."""
        for n in bars:
            for e, c in enumerate(pattern):
                if c != ".":
                    _, tones = self.chord(n, e // 2)
                    ladder = [k for k in range(low, low + 30) if k % 12 in tones[:3]]
                    part.note(n * BAR + e * EIGHTH, EIGHTH * 2.4, ladder[int(c)], loud + (8 if e % 4 == 0 else 0))

    def strum(self, part, bars, pattern, low, loud):
        """D down, U up, "." nothing."""
        for n in bars:
            for e, c in enumerate(pattern):
                if c == ".":
                    continue
                _, tones = self.chord(n, e // 2)
                keys = [k for k in range(low, low + 20) if k % 12 in tones]
                keys = keys if c == "D" else keys[::-1][:4]
                for i, key in enumerate(keys):
                    part.note(n * BAR + e * EIGHTH, EIGHTH * 1.7, key, loud + (6 if c == "D" else -8), late=i * 9)

    def bass(self, part, bars, pattern, loud, low=28):
        """R root, F fifth, O octave, a digit's worth of eighths long until the next one."""
        for n in bars:
            hits = [e for e, c in enumerate(pattern) if c != "."]
            for i, e in enumerate(hits):
                root, _ = self.chord(n, e // 2)
                key = near(root, low)
                key += {"R": 0, "F": 7 if key + 7 < low + 14 else -5, "O": 12}[pattern[e]]
                length = (hits + [8])[i + 1] - e
                part.note(n * BAR + e * EIGHTH, length * EIGHTH * 0.85, key, loud if e == 0 else loud - 8)

    def beat(self, part, bars, drum, pattern, loud):
        """A drum: 16 letters a bar (or 8), x loud, o soft, "." nothing."""
        step = BAR // len(pattern)
        for n in bars:
            for i, c in enumerate(pattern):
                if c != ".":
                    part.note(n * BAR + i * step, 60, drum, loud if c == "x" else loud - 26)

    def run(self, part, at, names, step, loud):
        for i, name in enumerate(names.split()):
            if name != ".":
                part.note(at + i * step, step * 1.6, self.bend(pitch(name)), loud)


def farm():
    s = Song(FARM_BPM, FARM_CHORDS, swing=34, seed=11)
    guitar = s.part("guitar", 25, 0.62, -0.3, 0.12)
    guitar2 = s.part("guitar2", 24, 0.42, 0.38, 0.14)
    bass = s.part("bass", 32, 0.62, 0.0, 0.05)
    whistle = s.part("whistle", 78, 0.68, 0.08, 0.3)
    fiddle = s.part("fiddle", 110, 0.68, 0.25, 0.26)
    harmonica = s.part("harmonica", 22, 0.66, -0.18, 0.24)
    banjo = s.part("banjo", 105, 0.32, -0.5, 0.14)
    strings = s.part("strings", 48, 0.3, 0.1, 0.3)
    drums = s.part("drums", 40, 0.32, 0.0, 0.12, drums=True)  # the brush kit

    every = range(BARS)
    s.pick(guitar, every, "03142315", 48, 72)
    s.strum(guitar2, [*range(8, 32), *range(40, 48)], "..D.U.D.", 55, 58)
    s.bass(bass, [*range(4, 32)], "R...F...", 88)
    s.bass(bass, [*range(0, 4), *range(32, 48)], "R.......", 82)
    s.sing(whistle, FARM_A, 0, shift=12, loud=80)
    s.sing(fiddle, FARM_A2, 8, loud=84, held=True)
    s.sing(fiddle, FARM_B, 16, loud=86, held=True)
    s.under(harmonica, FARM_B, 16, loud=66)
    s.sing(harmonica, FARM_A2, 24, loud=86, held=True)
    s.under(fiddle, FARM_A2, 24, loud=66)
    s.sing(harmonica, FARM_C, 32, loud=80, held=True)
    s.pad(strings, range(16, 24), 55)
    s.pad(strings, range(32, 42), 55)
    # The way back to the start: just the band, with the banjo and the whistle chatting.
    s.pick(banjo, [*range(12, 16), *range(24, 32), *range(40, 47)], "2.354.35", 55, 70)
    s.run(whistle, 41 * BAR + 4 * EIGHTH, "E6 G6 E6 D6", EIGHTH, 70)
    s.run(whistle, 43 * BAR + 4 * EIGHTH, "D6 E6 D6 A5", EIGHTH, 66)
    s.run(banjo, 47 * BAR, "D5 C5 A4 F#4 D4 . . .", EIGHTH, 74)
    s.beat(drums, [*range(8, 32), *range(40, 48)], 38, "..x...x.", 62)
    s.beat(drums, [*range(8, 32), *range(40, 48)], 42, "oooooooo", 66)
    s.beat(drums, [*range(4, 32), *range(40, 48)], 36, "x...o...", 74)
    s.beat(drums, range(32, 40), 42, "..o...o.", 66)
    return s


def wild(kind, seed):
    return Song(WILD_BPM, WILD_CHORDS, swing=0, minor=kind == "jungle", seed=seed)


def meadow():
    s = wild("meadow", 21)
    guitar = s.part("guitar", 25, 0.5, -0.38, 0.12)
    harp = s.part("harp", 46, 0.46, 0.4, 0.28)
    bass = s.part("bass", 32, 0.6, 0.0, 0.05)
    flute = s.part("flute", 73, 0.76, 0.05, 0.32)
    fiddle = s.part("fiddle", 40, 0.62, -0.15, 0.3)
    horn = s.part("horn", 60, 0.54, 0.2, 0.34)
    strings = s.part("strings", 48, 0.42, 0.0, 0.32)
    drums = s.part("drums", 0, 0.36, 0.0, 0.16, drums=True)

    every = range(BARS)
    full = [*range(8, 24), *range(32, 44)]
    # The strumming only comes in under the whole band: on its own it sounds stiff. The opening and
    # the way back to it are picked, on strings, with the bass and a soft beat from the first bar.
    s.strum(guitar, [*range(8, 24), *range(32, 40)], "D.DU.UDU", 50, 60)
    s.pick(guitar, [*range(0, 8), *range(40, 48)], "03142315", 50, 72)
    s.pick(harp, [*range(0, 16), *range(24, 32), *range(40, 48)], "02435342", 55, 66)
    s.bass(bass, [*range(0, 24), *range(32, 48)], "R..RF...", 86)
    s.bass(bass, range(24, 32), "R.......", 80)
    s.pad(strings, every, 55)
    s.sing(flute, WILD_A, 0, shift=12, loud=80, held=True)
    s.sing(fiddle, WILD_A, 0, loud=72, held=True)
    s.sing(fiddle, WILD_A2, 8, loud=84, held=True)
    s.sing(flute, WILD_B, 16, loud=86, held=True)
    s.under(horn, WILD_B, 16, loud=70)
    s.sing(horn, WILD_C, 24, shift=-12, loud=80, held=True)
    s.sing(flute, WILD_A2, 32, shift=12, loud=84, held=True)
    s.sing(fiddle, WILD_A2, 32, loud=76, held=True)
    s.under(horn, WILD_A2, 32, loud=68)
    s.run(flute, 41 * BAR, "E5 G5 C6 . . . . .", EIGHTH, 70)
    s.run(flute, 43 * BAR, "A5 F#5 D5 . . . . .", EIGHTH, 66)
    s.beat(drums, every, 36, "x.....o.", 76)
    s.beat(drums, [*range(0, 24), *range(32, 48)], 82, "xoxoxoxo", 62)  # shaker
    s.beat(drums, full, 54, "..x...x.", 52)  # tambourine
    s.beat(drums, [15, 23, 39], 47, "........o.o.x.x.", 74)
    return s


def jungle():
    s = wild("jungle", 31)
    marimba = s.part("marimba", 12, 0.58, -0.32, 0.18)
    kalimba = s.part("kalimba", 108, 0.42, 0.42, 0.24)
    bass = s.part("bass", 32, 0.6, 0.0, 0.05)
    pipes = s.part("pipes", 75, 0.74, 0.08, 0.4)
    ocarina = s.part("ocarina", 79, 0.6, -0.1, 0.46)
    lead = s.part("lead", 12, 0.78, 0.15, 0.24)
    choir = s.part("choir", 52, 0.34, 0.0, 0.42)
    hands = s.part("hands", 0, 0.52, 0.12, 0.2, drums=True)
    shakes = s.part("shakes", 0, 0.24, -0.25, 0.2, drums=True)
    low = s.part("low", 116, 0.4, 0.0, 0.3)

    every = range(BARS)
    s.pick(marimba, [*range(0, 24), *range(32, 48)], "0.24.2.3", 45, 72)
    s.pick(kalimba, [*range(0, 16), *range(24, 48)], "4.6.35.6", 57, 64)
    s.bass(bass, [*range(0, 24), *range(32, 48)], "R..R..F.", 88)
    s.bass(bass, range(24, 32), "R.......", 80)
    s.pad(choir, [*range(0, 8), *range(16, 40)], 52)
    s.sing(pipes, WILD_A, 0, loud=84, held=True)
    s.sing(lead, WILD_A2, 8, loud=86)
    s.sing(lead, WILD_A2, 8, shift=12, loud=66)
    s.sing(pipes, WILD_B, 16, loud=86, held=True)
    s.sing(ocarina, WILD_C, 24, shift=12, loud=74, held=True)
    s.sing(pipes, WILD_A2, 32, loud=84, held=True)
    s.under(lead, WILD_A2, 32, loud=72)
    s.run(ocarina, 41 * BAR + 2 * EIGHTH, "G5 E5 G5 C6", EIGHTH, 62)  # a bird, and one that answers
    s.run(pipes, 43 * BAR + 2 * EIGHTH, "A5 F5 A5 D5", EIGHTH, 62)
    s.beat(hands, [*range(0, 24), *range(32, 48)], 64, "x.....x...x.....", 84)  # low conga
    s.beat(hands, [*range(0, 24), *range(32, 48)], 63, "...o..o....x..o.", 74)
    s.beat(hands, [*range(8, 24), *range(32, 48)], 61, "..o.o...o.....oo", 62)  # bongo
    s.beat(shakes, every, 70, "xoxoxoxo", 70)
    s.beat(shakes, [*range(8, 24), *range(32, 44)], 75, "x..x....x.......", 60)  # claves
    for n in [*range(24, 32, 2), 0, 16, 40]:
        low.note(n * BAR, BAR, 38, 84)
        low.note(n * BAR + 3 * EIGHTH, BAR, 38, 62)
    return s


def savannah():
    s = wild("savannah", 41)
    kalimba = s.part("kalimba", 108, 0.56, 0.36, 0.2)
    balafon = s.part("balafon", 12, 0.48, -0.38, 0.16)
    guitar = s.part("guitar", 24, 0.4, -0.12, 0.14)
    bass = s.part("bass", 33, 0.6, 0.0, 0.05)
    lead = s.part("lead", 108, 0.78, -0.05, 0.28)
    choir = s.part("choir", 52, 0.7, 0.0, 0.36)
    answer = s.part("answer", 53, 0.54, 0.25, 0.4)
    strings = s.part("strings", 49, 0.4, 0.0, 0.36)
    hands = s.part("hands", 0, 0.5, 0.1, 0.18, drums=True)
    shakes = s.part("shakes", 0, 0.26, -0.28, 0.18, drums=True)
    low = s.part("low", 117, 0.42, 0.0, 0.26)

    full = [*range(8, 24), *range(32, 48)]
    s.pick(kalimba, range(BARS), "3.52.46.", 55, 68)
    s.pick(balafon, full, "2..4.23.", 50, 72)
    s.strum(guitar, [*range(16, 24), *range(32, 48)], "..U..U.U", 57, 58)
    s.bass(bass, [*range(0, 8), *full], "R..F..O.", 86)
    s.bass(bass, range(24, 32), "R.......", 78)
    s.pad(strings, [*range(0, 8), *range(16, 40)], 50)
    s.sing(lead, WILD_A, 0, shift=12, loud=92)
    s.sing(lead, WILD_A, 0, loud=78)
    s.sing(answer, WILD_A, 0, loud=66, held=True)
    s.sing(choir, WILD_A2, 8, loud=84, held=True)
    s.under(answer, WILD_A2, 8, loud=70)
    s.sing(choir, WILD_B, 16, shift=-12, loud=86, held=True)
    s.sing(answer, WILD_B, 16, loud=70, held=True)
    s.sing(answer, WILD_C, 24, loud=78, held=True)
    s.sing(choir, WILD_A2, 32, loud=88, held=True)
    s.under(choir, WILD_A2, 32, loud=74)
    s.sing(lead, WILD_A2, 32, shift=12, loud=74)
    for n, names in ((41, "E4 G4 C5"), (43, "F#4 A4 D5"), (45, "E4 G4 C5")):  # the choir calls back
        for i, name in enumerate(names.split()):
            answer.note(n * BAR + i * EIGHTH, EIGHTH * (5 if i == 2 else 1), pitch(name), 76)
    s.beat(hands, [*range(0, 24), *range(32, 48)], 64, "x..x..x...x.x...", 84)
    s.beat(hands, [*range(0, 24), *range(32, 48)], 62, "..o..o..x..o..xo", 70)
    s.beat(shakes, range(BARS), 69, "xooxooxo", 66)  # beads
    s.beat(shakes, [*range(8, 24), *range(32, 40)], 67, "x.......", 46)  # a bell
    s.beat(shakes, [*range(8, 24), *range(32, 40)], 68, "...x..x.", 42)
    for n in [*range(8, 24), *range(32, 44)]:
        low.note(n * BAR, 2 * EIGHTH, 43, 88)
        low.note(n * BAR + 6 * EIGHTH, 2 * EIGHTH, 38, 74)
    return s


TRACKS = {"farm": farm, "meadow": meadow, "jungle": jungle, "savannah": savannah}


def play(part, folder, name):
    midi = os.path.join(folder, name + ".mid")
    part.save(midi)
    wav = midi[:-4] + ".wav"
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.6", "-R", "0", "-C", "0", "-r", str(SR), "-O", "float", "-T", "wav", "-F", wav, SOUND_FONT, midi],
                   check=True, stdout=subprocess.DEVNULL)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "f4").astype(float)


def loop(x, length):
    """What rings on after the last bar goes under the first one."""
    out = np.zeros(length)
    for start in range(0, len(x), length):
        piece = x[start:start + length]
        out[: len(piece)] += piece
    return out


def level(x):
    """Level of the louder parts of an instrument, so that the mix doesn't depend on the sound font's own."""
    n = SR // 10
    parts = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
    return np.sqrt(np.mean(parts[parts > parts.max() * 0.2] ** 2))


def lufs(path):
    report = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report)[-1])


def even(mix):
    """Rides the volume so that every part of the tune is about as loud as the rest, sparse or full.
    Without it the quiet parts sound in the game as if the music had been turned down. It works
    round the loop, so the end still meets the start."""
    n = len(mix)
    f = np.fft.rfftfreq(n, 1 / SR)
    for seconds in (3.0, 1.2, 1.2):
        power = np.zeros(n)
        for side in range(2):  # weighted about as the ear hears it
            x = fft_filter(mix[:, side], lo=60, order=2, circular=True)
            power += (x + 0.58 * fft_filter(x, lo=1500, order=1, circular=True)) ** 2
        blur = np.exp(-2 * (np.pi * f * seconds / 2.5) ** 2)
        power = np.maximum(np.fft.irfft(np.fft.rfft(power) * blur, n), 1e-9)
        gain = np.sqrt(power.mean() / power) ** 0.9
        mix = mix * np.clip(gain, 0.4, 2.5)[:, None]
    return mix


def make(job):
    track, out = job
    song = TRACKS[track]()
    length = round(BARS * 4 * 60 * SR / song.bpm)
    room = [reverb_ir(2.0, 1.6, bright_start=5500, predelay=0.02, seed=s) for s in (4, 5)]
    mix = np.zeros((length, 2))
    with tempfile.TemporaryDirectory() as folder:
        for name, part in song.parts.items():
            gain, pan, wet = song.mix[name]
            x = play(part, folder, name)
            x = x * gain / level(x)
            if name not in ("bass", "low", "hands", "drums"):
                x = fft_filter(x, lo=140, order=2)  # leaves the bottom to the bass
            angle = (pan + 1) * np.pi / 4
            for side, amount in enumerate((np.cos(angle), np.sin(angle))):
                mix[:, side] += loop(x * amount * np.sqrt(2), length)
                mix[:, side] += loop(fft_convolve(x, room[side]) * wet, length)
        for side in range(2):
            mix[:, side] = fft_filter(mix[:, side], lo=38, hi=11000, order=2, circular=True)  # a soft top: it sits behind the game
        mix = np.tanh(0.8 * mix / np.percentile(np.abs(mix), 99.8))  # rounds off only the peaks
        mix = even(mix)
        base.OUT = folder
        mix *= 10 ** ((LOUDNESS - lufs(write_wav("level.wav", mix * 0.5))) / 20) * 0.5
    peak = 20 * np.log10(np.abs(mix).max())
    assert peak < -1, f"{track} peaks at {peak:.1f} dB"
    base.OUT = out
    wav = write_wav(f"music_{track}.wav", mix)
    to_ogg(wav)
    os.remove(wav)
    return f"music_{track}.ogg  {length / SR:.3f} s, peak {peak:.1f} dB"


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else base.OUT
    os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(TRACKS)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(make, [(name, out) for name in names]):
            print(line)


if __name__ == "__main__":
    main()
