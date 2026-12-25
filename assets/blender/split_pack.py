"""Splits a pack into files that Studio's upload takes (20 MB at most each). Nothing is baked or compressed again: every mesh
and picture is copied byte for byte, and the models keep their names. Models that share a picture stay together.

    python assets/blender/split_pack.py FarmPack_Garden FarmPack_WaterCrate       -> assets/Decor/Split/<pack>_1.glb, _2.glb ...
"""
import glob
import json
import os
import struct
import sys

DECOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Decor")
LIMIT = 19_000_000


def read(path):
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    js = json.loads(d[20:20 + n])
    at = 20 + n
    size = struct.unpack("<I", d[at:at + 4])[0]
    return js, d[at + 8:at + 8 + size]


def refs(o):
    """Every {"index": texture} in a material."""
    if isinstance(o, dict):
        if "index" in o:
            yield o
        for v in o.values():
            yield from refs(v)
    elif isinstance(o, list):
        for v in o:
            yield from refs(v)


def pick(js, blob, nodes):
    """The file with only these nodes. (json, blob)"""
    js = json.loads(json.dumps(js))
    out = {k: js[k] for k in ("asset", "extensionsUsed", "extensionsRequired", "samplers") if k in js}
    maps = {k: {} for k in ("meshes", "materials", "textures", "images", "accessors", "bufferViews")}
    data = bytearray()

    def take(kind, i):
        if i in maps[kind]:
            return maps[kind][i]
        item = js[kind][i]
        if kind == "meshes":
            for p in item["primitives"]:
                p["attributes"] = {k: take("accessors", a) for k, a in p["attributes"].items()}
                p["indices"] = take("accessors", p["indices"])
                p["material"] = take("materials", p["material"])
        elif kind == "materials":
            for r in refs(item):
                r["index"] = take("textures", r["index"])
        elif kind == "textures":
            assert "extensions" not in item, item
            item["source"] = take("images", item["source"])
        elif kind in ("images", "accessors"):
            assert "sparse" not in item
            item["bufferView"] = take("bufferViews", item["bufferView"])
        else:
            a = item.get("byteOffset", 0)
            data.extend(b"\0" * (-len(data) % 4))
            item["byteOffset"] = len(data)
            data.extend(blob[a:a + item["byteLength"]])
        out.setdefault(kind, []).append(item)
        maps[kind][i] = len(out[kind]) - 1
        return maps[kind][i]
    out["nodes"] = []
    for i in nodes:
        n = js["nodes"][i]
        assert "children" not in n
        n["mesh"] = take("meshes", n["mesh"])
        out["nodes"].append(n)
    out["scene"], out["scenes"] = 0, [dict(js["scenes"][0], nodes=list(range(len(nodes))))]
    data.extend(b"\0" * (-len(data) % 4))
    out["buffers"] = [{"byteLength": len(data)}]
    return out, bytes(data)


def write(path, js, blob):
    j = json.dumps(js, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)))
        f.write(struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def content(path):
    """{node: what it looks like}, to compare files by."""
    js, blob = read(path)
    view = lambda i: blob[js["bufferViews"][i].get("byteOffset", 0):][:js["bufferViews"][i]["byteLength"]]
    out = {}
    for n in js["nodes"]:
        p = js["meshes"][n["mesh"]]["primitives"][0]
        acc = [view(js["accessors"][a]["bufferView"]) for a in [p["indices"]] + [p["attributes"][k] for k in sorted(p["attributes"])]]
        m = json.loads(json.dumps(js["materials"][p["material"]]))
        pictures = [view(js["images"][js["textures"][r.pop("index")]["source"]]["bufferView"]) for r in list(refs(m))]
        out[n["name"]] = (n.get("translation"), sorted(p["attributes"]), acc, m, pictures)
    return out


def split(name):
    path = os.path.join(DECOR, name + ".glb")
    js, blob = read(path)
    groups = []                                                    # [(pictures, nodes)] joined where a model or a picture is shared
    for i, n in enumerate(js["nodes"]):
        m = js["materials"][js["meshes"][n["mesh"]]["primitives"][0]["material"]]
        keys = {n["name"].split("__")[0]} | {js["textures"][r["index"]]["source"] for r in refs(m)}
        same = [g for g in groups if g[0] & keys]
        groups = [g for g in groups if g not in same] + [(keys.union(*[g[0] for g in same]), sorted(sum([g[1] for g in same], [i])))]
    size = lambda nodes: len(pick(js, blob, nodes)[1])
    files = []
    for _, nodes in sorted(groups, key=lambda g: -size(g[1])):
        for f in files:
            if size(sorted(f + nodes)) < LIMIT:
                f[:] = sorted(f + nodes)
                break
        else:
            files.append(list(nodes))
    os.makedirs(os.path.join(DECOR, "Split"), exist_ok=True)
    for old in glob.glob(os.path.join(DECOR, "Split", name + "_*.glb")):
        os.remove(old)
    got = {}
    for k, nodes in enumerate(files, 1):
        out = os.path.join(DECOR, "Split", "%s_%d.glb" % (name, k))
        j, b = pick(js, blob, nodes)
        j["scenes"][0]["name"] = "%s_%d" % (name, k)
        write(out, j, b)
        assert os.path.getsize(out) < 20_000_000, (out, os.path.getsize(out))
        got.update(content(out))
        print("%s: %.1f MB, %s" % (os.path.basename(out), os.path.getsize(out) / 1e6, sorted({js["nodes"][i]["name"].split("__")[0] for i in nodes})))
    assert got == content(path), "the split files differ from " + name
    print(name, "CHECK ok: same meshes, pictures and names")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        split(a)
