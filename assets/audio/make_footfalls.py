"""Makes src/shared/Config/Footfalls.luau: when each foot of an animal lands in its running clips, and
where its single footsteps are in its sound file, so that the game can play one step for each foot.

    python3 assets/audio/make_footfalls.py

Run it again after make_animal_audio.py, and when a Run or Flee clip changes. It reads the clips
(assets/Animals/Clips/*.glb) and the finished sound files, and changes neither. Needs numpy and ffmpeg.
"""
import json
import os
import re
import struct
import subprocess

import numpy as np

from make_animal_audio import SR, steps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
CLIPS = os.path.join(ROOT, "assets", "Animals", "Clips")
CONFIG = os.path.join(ROOT, "src", "shared", "Config")
KINDS = ("Run", "Flee")
TOGETHER = 0.03  # seconds: feet that land closer together than this are heard as one
FRAMES = 240  # looks at the clip
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
SIZES = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def turn(q):
    x, y, z, w = q / max(np.linalg.norm(q), 1e-9)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def heights(path):
    """The length of a clip, and how high each bone is over one round of it."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc, rest = json.loads(data[20:20 + n]), data[28 + n:]
    nodes = doc["nodes"]
    parent = {c: i for i, x in enumerate(nodes) for c in x.get("children", [])}

    def read(i):
        a = doc["accessors"][i]
        size = SIZES[a["type"]]
        at = doc["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(rest, TYPES[a["componentType"]], a["count"] * size, at).reshape(-1, size).astype(float)

    moves, length = {}, 0
    for c in doc["animations"][0]["channels"]:
        s = doc["animations"][0]["samplers"][c["sampler"]]
        t = read(s["input"])[:, 0]
        moves[c["target"]["node"], c["target"]["path"]] = (t, read(s["output"]), s.get("interpolation", "LINEAR"))
        length = max(length, t[-1])

    def value(i, what, at, rest_pose):
        if (i, what) not in moves:
            return np.array(nodes[i].get(what, rest_pose), float)
        t, v, how = moves[i, what]
        cubic = how == "CUBICSPLINE"  # three values a key: the slope into it, itself, the slope out of it
        points = v[1::3] if cubic else v
        if at <= t[0] or len(t) < 2:
            return points[0]
        if at >= t[-1]:
            return points[-1]
        k = np.searchsorted(t, at, "right") - 1
        u, step = (at - t[k]) / (t[k + 1] - t[k]), t[k + 1] - t[k]
        a, b = points[k], points[k + 1]
        if cubic:
            return (2 * u**3 - 3 * u**2 + 1) * a + (u**3 - 2 * u**2 + u) * step * v[3 * k + 2] \
                + (3 * u**2 - 2 * u**3) * b + (u**3 - u**2) * step * v[3 * k + 3]
        if what == "rotation" and a @ b < 0:
            b = -b
        return a if how == "STEP" else a + (b - a) * u

    high = {}
    for f in range(FRAMES):
        at, world = length * f / FRAMES, {}

        def place(i):
            if i not in world:
                m = np.eye(4)
                m[:3, :3] = turn(value(i, "rotation", at, [0, 0, 0, 1])) * value(i, "scale", at, [1, 1, 1])
                m[:3, 3] = value(i, "translation", at, [0, 0, 0])
                world[i] = place(parent[i]) @ m if i in parent else m
            return world[i]

        for i, node in enumerate(nodes):
            high.setdefault(node.get("name", str(i)), []).append(place(i)[1, 3])
    return length, {k: np.array(v) for k, v in high.items()}


def landings(path):
    """When its feet land, as parts of one round of the clip."""
    length, high = heights(path)
    found = []
    for leg in sorted({k.split("_")[0] for k in high if re.match(r"Leg[A-Z]", k)}):
        bone = next((leg + end for end in ("_Toe", "_Hoof", "_Foot", "_Lower") if leg + end in high), None)
        y = high[bone] if bone else np.zeros(1)
        if np.ptp(y) < 0.02:
            continue
        down = y < y.min() + 0.16 * np.ptp(y)
        starts = [i for i in range(FRAMES) if down[i] and not down[i - 1]]
        stays = lambda i: next((j for j in range(FRAMES) if not down[(i + j) % FRAMES]), FRAMES)
        found.append(max(starts, key=stays) / FRAMES)
    found.sort()
    apart = [at for i, at in enumerate(found) if (at - found[i - 1]) % 1 * length >= TOGETHER or len(found) == 1]
    return apart or found[:1]


def footsteps(species, places, least=3):
    """Every step in the running takes that dies away before the next: from, to, and how loud to play
    it, so that a few hard ones don't stick out."""
    path = os.path.join(HERE, "animal_%s.ogg" % species.lower())
    x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, "f4").astype(float)
    hop = SR // 400
    found = []
    for start, end in places:
        y = x[int(start * SR): int(end * SR)]
        e = 20 * np.log10(np.sqrt(np.convolve(y ** 2, np.ones(2 * hop) / (2 * hop), "same")[::hop]) + 1e-6)
        at = steps(y)
        for i, t in enumerate(at):
            after = at[i + 1] if i + 1 < len(at) else end - start
            low, high = int((t + 0.05) / hop * SR), int(min(after - 0.004, t + 0.32) / hop * SR)
            if high <= low + 1:
                continue
            top = e[int(t / hop * SR): max(low, int((t + 0.1) / hop * SR))].max()
            quiet = e[low:high].min()
            if top - quiet >= 14:
                stop = low + int(np.nonzero(e[low:high] <= quiet + 2)[0][0])
                found.append([start + max(0, t - 0.008), start + stop * hop / SR, top])
    if len(found) < least:
        return []
    usual = np.median([top for *_, top in found])
    return [(a, b, float(np.clip(10 ** ((usual - top) * 0.6 / 20), 0.5, 1.6))) for a, b, top in found]


def main():
    voices = open(os.path.join(CONFIG, "AnimalVoices.luau")).read()
    lines = ["--!strict",
             "-- Made by assets/audio/make_footfalls.py; change it there. When the feet of each animal land in its",
             "-- running clips (0 to 1: one round of the clip), and its single footsteps in its sound file:",
             "-- { from, to, volume }. Client/AnimalSounds.luau plays one step for each foot that lands.",
             "-- One that isn't here, such as a snake, has its running sound go round instead.",
             "return {"]
    for species, run in re.findall(r"^\t(\w+) = \{\n.*?^\t\trun = \{(.*?)\},\n", voices, re.S | re.M):
        places = [(float(a), float(b)) for a, b in re.findall(r"\{ ([\d.]+), ([\d.]+) \}", run)]
        clips = {k: os.path.join(CLIPS, "%s_%s.glb" % (species, k)) for k in KINDS}
        lands = {k: landings(p) for k, p in clips.items() if os.path.exists(p)}
        parts = footsteps(species, places) if places else []  # no running sound picked yet
        if not parts or not lands.get("Run"):
            print("%-10s goes round" % species)
            continue
        lines.append("\t%s = {" % species)
        for k, at in lands.items():
            lines.append("\t\t%s = { %s }," % (k, ", ".join("%.3f" % t for t in at)))
        lines.append("\t\tsteps = { %s }," % ", ".join("{ %.3f, %.3f, %.2f }" % p for p in parts))
        lines.append("\t},")
        print("%-10s %s, %d steps" % (species, {k: len(v) for k, v in lands.items()}, len(parts)))
    lines.append("} :: { [string]: { Run: { number }, Flee: { number }?, steps: { { number } } } }")
    with open(os.path.join(CONFIG, "Footfalls.luau"), "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
