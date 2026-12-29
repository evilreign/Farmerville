#!/usr/bin/env python3
"""Joints and clips of the decorations that move (docs/CRATES.md).

    python3 assets/animation/decor_rig.py

Reads the models out of assets/Decor/*.glb and writes
    src/shared/Config/DecorRigs.luau   where every joint is, taken from the models themselves
    src/shared/Clips/Decor.luau        the clips, as data. Shared.Chase.ClipBuilder makes KeyframeSequences of it.
Every crate has its own file beside this one, decor_<crate>.py, with RIGS (what is joined to what) and clips() (which calls
clip()). Run this one again after changing a model or a clip. No packages needed.

A moving mesh is one part called like its joint (its Motor6D). Item space: x right, y up, the front at -z, studs, from the
middle of the item on the ground. A clip is {joint: [(time, pose, ease), ...]}; pose = (rx, ry, rz) or (rx, ry, rz, x, y, z) in degrees
and studs, on top of how the model stands in Blender. Every joint has its own keys.
"""
import glob
import importlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PACKS = os.path.join(ROOT, "assets", "Decor", "FarmPack_*.glb")
RIGS_OUT = os.path.join(ROOT, "src", "shared", "Config", "DecorRigs.luau")
CLIPS_OUT = os.path.join(ROOT, "src", "shared", "Clips", "Decor.luau")
TOP = "HumanoidRootPart"

LINEAR, SMOOTH, HOLD = (0, 0), (5, 2), (1, 0)      # Enum.PoseEasingStyle, PoseEasingDirection
SPEED_UP, SLOW_DOWN = (5, 0), (5, 1)

# item: seat = (part, where the top of its board is, from where the part turns): somebody can sit there. idle clip, joints {part: what it hangs from}, welds {part: the joint it goes with}, hides = parts that are gone until a
# marker shows them, shines = {part: (asleep, lit)}, how strongly its picture shines, heats = {part: dict(cold, hot, up, down, tint, color)}: how strongly it glows and in how many seconds (Heat <part>, Cool <part>),
# clock = True: it goes by the clock, so that all of them are in step. While somebody stands on the item: step = how much faster its clip runs, awake = the clip that takes over.
CRATE = dict(idle="Crate_Idle", joints={"CrateBody": TOP, "CrateLid": "CrateBody"}, welds={"CrateGlow": "CrateBody"})
RIGS = {}
SINK = {}                                          # {item: studs its model reaches into the ground}

CLIPS = {}


# ---------------------------------------------------------------------------
# Clips
# ---------------------------------------------------------------------------
def clip(name, joints, loop=True, priority=None, markers=()):
    """markers: [(time, name)]. Loops start and end the same."""
    end = max(k[0] for keys in joints.values() for k in keys)
    for j, keys in joints.items():
        assert keys[0][0] == 0, (name, j)
        if loop:
            assert keys[-1][0] == end, (name, j, "ends early")
            a, b = full(keys[0][1]), full(keys[-1][1])
            assert all(abs(p - q) < 1e-6 for p, q in zip(a[3:], b[3:])), (name, j, "jumps when it starts again")
    glows = sorted(t for t, m in markers if m.startswith(("Glow ", "Shine ")))
    assert all(b - a >= 1 or b == a for a, b in zip(glows, glows[1:])), (name, "glows too close together for sensitive eyes", glows)
    CLIPS[name] = dict(loop=loop, priority=priority if priority is not None else (0 if loop else 2), joints=joints, markers=list(markers))


def full(p):
    return tuple(p) + (0,) * (6 - len(p))


def turn(seconds, degrees, axis=1, steps=None, wobble=None):
    """An even turn. Keys at most 90 degrees apart, because a clip takes the short way round between two of them."""
    n = steps or max(4, math.ceil(abs(degrees) / 90))
    out = []
    for i in range(n + 1):
        r = [0.0, 0.0, 0.0]
        r[axis] = degrees * i / n
        out.append((seconds * i / n, tuple(r) + tuple(wobble(i / n) if wobble else (0, 0, 0)), LINEAR))
    return out


def sway(seconds, pose, beats=1, first=1):
    """There and back, `beats` times, starting on the way (so that not everything stops at once)."""
    neg = tuple(-v for v in full(pose))
    pos = full(pose)
    n = 2 * beats
    return [(seconds * i / n, (pos if (i % 2 == 0) == (first > 0) else neg), SMOOTH) for i in range(n + 1)]


def crate_clips():
    z = (0, 0, 0)
    clip("Crate_Idle", {
        "CrateBody": [(0, z, SMOOTH), (1.9, z, SPEED_UP), (2.05, (0, 0, 0, 0, -0.06, 0), SLOW_DOWN), (2.25, (0, 0, 3, 0, 0.3, 0), SPEED_UP), (2.45, (0, 0, 0, 0, 0, 0), SLOW_DOWN),
                      (2.6, (0, 0, -2.4, 0, 0.16, 0), SPEED_UP), (2.75, z, SMOOTH), (4, z, SMOOTH)],
        "CrateLid": [(0, z, SMOOTH), (2.05, z, SMOOTH), (2.3, (11, 0, 0), SMOOTH), (2.5, (1, 0, 0), SMOOTH), (2.65, (6, 0, 0), SMOOTH), (2.85, z, SMOOTH), (4, z, SMOOTH)],
    })
    # What somebody sees who opens one (client/CrateShow.luau): it falls to the ground, bounces with its lid flapping, rattles
    # harder and harder, squats, and throws the lid open. The times of the markers are in UI/CrateSpin.luau.
    body = [(0, (14, 0, -16, 0, 13, 0), SPEED_UP), (0.55, (-3, 0, 5, 0, 0, 0), SLOW_DOWN), (0.79, (5, 0, -5, 0, 1.55, 0), SPEED_UP), (1.02, (0, 0, -2.5, 0, 0, 0), SLOW_DOWN),
            (1.12, (0, 0, 2, 0, 0.32, 0), SPEED_UP), (1.22, z, SMOOTH), (1.34, z, SMOOTH)]
    lid = [(0, (2, 0, 0), SMOOTH), (0.4, (13, 0, 0), SPEED_UP), (0.55, z, SLOW_DOWN), (0.7, (30, 0, 0), SMOOTH), (0.9, (20, 0, 0), SPEED_UP), (1.02, z, SLOW_DOWN), (1.12, (10, 0, 0), SPEED_UP),
           (1.22, z, SMOOTH), (1.34, z, SMOOTH)]
    t = 1.42
    for i in range(4):
        k = 0.45 + 0.55 * i / 3
        s = 1 if i % 2 == 0 else -1
        body += [(round(t, 3), (2 * k * s, 0, 6 * k * s, 0, 0.28 * k, 0), SMOOTH), (round(t + 0.07, 3), (0, 0, -2 * k * s), SMOOTH)]
        lid += [(round(t, 3), (4 + 14 * k, 0, 0), SMOOTH), (round(t + 0.07, 3), (1, 0, 0), SMOOTH)]
        t += 0.14
    body += [(2.02, (0, 0, 0, 0, -0.1, 0), SPEED_UP), (2.15, (-5, 0, 0, 0, 0.6, 0), SPEED_UP), (2.32, z, SMOOTH), (2.4, (1.5, 0, 0, 0, 0.08, 0), SMOOTH), (2.5, z, SMOOTH), (3, z, SMOOTH)]
    lid += [(2.02, z, SPEED_UP), (2.21, (124, 0, 0), SLOW_DOWN), (2.42, (98, 0, 0), SMOOTH), (2.62, (108, 0, 0), SMOOTH), (3, (105, 0, 0), SMOOTH)]
    clip("Crate_Drop", {"CrateBody": body, "CrateLid": lid}, loop=False, markers=[(0.55, "Land"), (1.02, "Again"), (2.15, "Open")])
    # Open, with the wheel turning over it
    clip("Crate_Lid_Open", {"CrateBody": sway(3, (0.5, 0, 0.6)), "CrateLid": sway(3, (105, 0, 0))[:1] + [(1.5, (101, 0, 0), SMOOTH), (3, (105, 0, 0), SMOOTH)]})


def beats(seconds, *keys):
    """Keys of a joint that rests between them: (time, pose) or (time, pose, ease). It starts and ends as it stands."""
    out = [(k + (SMOOTH,))[:3] for k in keys]
    rest = (0, 0, 0)
    if not out or out[0][0] > 0:
        out.insert(0, (0, rest, SMOOTH))
    if out[-1][0] < seconds:
        out.append((seconds, rest, SMOOTH))
    return out


# ---------------------------------------------------------------------------
# What the models say
# ---------------------------------------------------------------------------
def read_packs():
    """{item: {part: dict(at, lo, hi, colour or None)}}, turned so that the front is at -z, from the middle of the item on the ground."""
    out = {}
    for path in sorted(glob.glob(PACKS)):
        d = open(path, "rb").read()
        js = json.loads(d[20:20 + int.from_bytes(d[12:16], "little")])
        for item in {n["name"].split("__")[0] for n in js["nodes"]}:
            out.pop(item.removeprefix("Item_"), None)              # a pack of its own replaces the one in its crate's pack
        for n in js["nodes"]:
            item, part = n["name"].split("__")
            t = n.get("translation", [0, 0, 0])
            assert "rotation" not in n and "scale" not in n, n["name"]
            prim = js["meshes"][n["mesh"]]["primitives"][0]
            a = js["accessors"][prim["attributes"]["POSITION"]]
            pbr = js["materials"][prim["material"]].get("pbrMetallicRoughness", {})
            out.setdefault(item.removeprefix("Item_"), {})[part] = dict(
                at=t, lo=[a["min"][i] + t[i] for i in range(3)], hi=[a["max"][i] + t[i] for i in range(3)],
                colour=None if "baseColorTexture" in pbr else pbr.get("baseColorFactor", [1, 1, 1, 1])[:3])
    for item, parts in out.items():
        lo = [min(p["lo"][i] for p in parts.values()) for i in range(3)]
        hi = [max(p["hi"][i] for p in parts.values()) for i in range(3)]
        c = ((lo[0] + hi[0]) / 2, lo[1] + SINK.get(item, 0), (lo[2] + hi[2]) / 2)
        for p in parts.values():
            p["at"] = (-(p["at"][0] - c[0]), p["at"][1] - c[1], -(p["at"][2] - c[2]))
        parts["_height"] = hi[1] - lo[1]                         # ground or not: all of it
    return out


def num(v):
    v = round(v, 3)
    return "0" if v == 0 else ("%d" % v if v == int(v) else repr(v))


def rgb(linear):
    return ", ".join(str(round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))) for c in linear)


def main():
    crate_clips()
    for path in sorted(glob.glob(os.path.join(HERE, "decor_*.py"))):
        name = os.path.basename(path)[:-3]
        if name != "decor_rig":
            module = importlib.import_module(name)
            assert not set(module.RIGS) & set(RIGS), name
            module.clips()
            RIGS.update(module.RIGS)
    models = read_packs()
    parents, L = {}, []
    w = L.append
    w("--!strict")
    w("-- GENERATED by assets/animation/decor_rig.py from the models in assets/Decor. Do not edit by hand.")
    w("-- What Shared.Models.DecorRig needs to put an imported decoration together:")
    w("--   height  studs, as made in Blender       idle  the clip it plays (Shared/Clips/Decor.luau)")
    w("--   sink    studs of that height that are under the ground")
    w("--   joints  { part, what it hangs from, where it turns }, from the middle of the item on the ground, front at -Z")
    w("--   welds   { part, the joint it goes with }")
    w("--   plain   parts without a texture, by colour")
    w("--   step    the idle clip runs this much faster while somebody stands on it")
    w("--   awake   the clip that plays while somebody stands on it")
    w("--   hides   parts that are gone until a marker in the clip shows them (client/DecorClips.luau)")
    w("--   shines  parts whose picture shines (EmissiveStrength): { asleep, lit by the marker Light <part> }")
    w("--   heats   parts that slowly glow (EmissiveStrength from cold to hot in `up` seconds, back in `down`), in the colour `tint`, and are")
    w("--           coloured with `color` when hot: the markers Heat <part> and Cool <part>")
    w("--   clock   the idle clip goes by the server's clock: all of them are in step")
    w("--   seat    { part, the top of its board from where the part turns }: players can sit there")
    w("export type Heat = { cold: number, hot: number, up: number, down: number, tint: Color3, color: Color3 }")
    w("export type Rig = {")
    for f in ("height: number", "sink: number?", "idle: string?", "joints: { { any } }?", "welds: { { string } }?", "plain: { [string]: Color3 }?", "step: number?", "awake: string?", "hides: { string }?", "shines: { [string]: { number } }?", "heats: { [string]: Heat }?", "clock: boolean?", "seat: { any }?"):
        w("\t%s," % f)
    w("}")
    w("")
    w("return {")
    for item in sorted(models):
        parts, rig = models[item], RIGS.get(item, {})
        w("\t%s = {" % item)
        w("\t\theight = %s," % num(parts.pop("_height")))
        if item in SINK:
            w("\t\tsink = %s," % num(SINK[item]))
        plain = ["%s = Color3.fromRGB(%s)" % (n, rgb(p["colour"])) for n, p in sorted(parts.items()) if p["colour"]]
        if plain:
            w("\t\tplain = { %s }," % ", ".join(plain))
        if rig:
            assert rig["idle"] in CLIPS, rig["idle"]
            w('\t\tidle = "%s",' % rig["idle"])
            if "step" in rig:
                w("\t\tstep = %s," % num(rig["step"]))
            if "awake" in rig:
                assert rig["awake"] in CLIPS, rig["awake"]
                w('\t\tawake = "%s",' % rig["awake"])
            if "hides" in rig:
                assert all(h in parts for h in rig["hides"]), (item, rig["hides"])
                w("\t\thides = { %s }," % ", ".join('"%s"' % h for h in rig["hides"]))
            if "shines" in rig:
                assert all(n in parts for n in rig["shines"]), (item, rig["shines"])
                w("\t\tshines = { %s }," % ", ".join("%s = { %s, %s }" % (n, num(a), num(b)) for n, (a, b) in rig["shines"].items()))
            if "heats" in rig:
                assert all(n in parts for n in rig["heats"]), (item, rig["heats"])
                w("\t\theats = {")
                for n, h in rig["heats"].items():
                    w("\t\t\t%s = { %s, tint = Color3.new(%s), color = Color3.new(%s) }," % (n, ", ".join("%s = %s" % (k, num(h[k])) for k in ("cold", "hot", "up", "down")), ", ".join(map(num, h["tint"])), ", ".join(map(num, h["color"]))))
                w("\t\t},")
            if rig.get("clock"):
                w("\t\tclock = true,")
            if "seat" in rig:
                assert rig["seat"][0] in rig["joints"], (item, rig["seat"])
                w('\t\tseat = { "%s", Vector3.new(%s) },' % (rig["seat"][0], ", ".join(num(v) for v in rig["seat"][1])))
            w("\t\tjoints = {")
            for j, up in rig["joints"].items():
                assert j in parts, (item, j, sorted(parts))
                assert parents.setdefault(j, up) == up, j
                w('\t\t\t{ "%s", "%s", Vector3.new(%s) },' % (j, up, ", ".join(num(v) for v in parts[j]["at"])))
            w("\t\t},")
            if rig.get("welds"):
                assert all(p in parts for p in rig["welds"]), item
                w("\t\twelds = { %s }," % ", ".join('{ "%s", "%s" }' % kv for kv in rig["welds"].items()))
        w("\t},")
    for item in RIGS:
        if item not in models:
            print("NOTE: %s is not in assets/Decor yet" % item)
    w("} :: { [string]: Rig }")
    open(RIGS_OUT, "w", newline="\n").write("\n".join(L) + "\n")

    L = ["--!strict", "-- GENERATED by assets/animation/decor_rig.py -- do not edit by hand.",
         "-- The clips of Diana's decorations and crates as data. Shared.Chase.ClipBuilder builds the", "-- KeyframeSequences from it (see docs/CRATES.md).",
         "-- pose = { rx, ry, rz (degrees), tx, ty, tz (studs), easingStyle, easingDirection, weight }",
         "-- (Enum.PoseEasingStyle / PoseEasingDirection values; rotation is CFrame.Angles order)", "return {", "\tparents = {"]
    w = L.append
    for j, up in parents.items():
        w('\t\t%s = "%s",' % (j, up))
    w("\t},")
    w("\tclips = {")
    for name, c in CLIPS.items():
        if not all(j in parents for j in c["joints"]):
            print("NOTE: %s left out, its model isn't in assets/Decor yet" % name)
            continue
        times = sorted({round(k[0], 3) for keys in c["joints"].values() for k in keys} | {t for t, _ in c["markers"]})
        w("\t\t%s = {" % name)
        w("\t\t\tloop = %s," % str(c["loop"]).lower())
        w("\t\t\tpriority = %d," % c["priority"])
        w("\t\t\tkeys = {")
        for t in times:
            w("\t\t\t\t{ t = %s, markers = { %s }, poses = {" % (num(t), ", ".join('"%s"' % m for at, m in c["markers"] if at == t)))
            for j, keys in c["joints"].items():
                for k in keys:
                    if round(k[0], 3) == t:
                        w("\t\t\t\t\t%s = { %s, %d, %d, 1 }," % ((j, ", ".join(num(v) for v in full(k[1]))) + k[2]))
            w("\t\t\t\t} },")
        w("\t\t\t},")
        w("\t\t},")
    w("\t},")
    w("}")
    open(CLIPS_OUT, "w", newline="\n").write("\n".join(L) + "\n")
    print("%d models, %d of them move, %d clips" % (len(models), len(RIGS), len(CLIPS)))
    return models


if __name__ == "__main__":
    sys.modules["decor_rig"] = sys.modules["__main__"]             # so that the crates' files add to this one
    main()
