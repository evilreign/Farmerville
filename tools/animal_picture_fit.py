"""How close each species' picture can be without cutting anything off while it turns round.

Writes src/client/UI/AnimalPictureFit.luau from the models in assets/Animals: how far the
camera has to stand from every variant of a species, as a share of what Viewport's
frameModel works out from its size alone. Run it again after adding or reshaping an animal.

    python3 tools/animal_picture_fit.py
"""
import glob, json, os, struct
from multiprocessing import Pool
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "src/client/UI/AnimalPictureFit.luau")
HALF_VIEW = np.tan(np.radians(28 / 2))  # Viewport's FOV
WIDE = 170 / 124  # the picture on an animal's card
PITCH = np.radians(12)
ROOM = 1.04  # for its idle clip


def vertices(path):
    raw = open(path, "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    gltf, data = json.loads(raw[20 : 20 + size]), raw[28 + size :]
    found = []
    for mesh in gltf["meshes"]:
        for part in mesh["primitives"]:
            a = gltf["accessors"][part["attributes"]["POSITION"]]
            view = gltf["bufferViews"][a["bufferView"]]
            start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
            stride = view.get("byteStride", 12)
            found.append(np.ndarray((a["count"], 3), "<f4", data, start, (stride, 4)).astype(float))
    return np.concatenate(found)


def share(path):
    v = vertices(path)
    low, high = v.min(0), v.max(0)
    size = high - low
    if len(v) > 3000:  # only the outermost points count
        ways = np.random.default_rng(1).normal(size=(1500, 3))
        v = v[np.unique(np.concatenate([(v @ ways[i : i + 50].T).argmax(0) for i in range(0, 1500, 50)]))]
    v = v - (low + high) / 2 + [0, size[1] * 0.04, 0]
    need = 0
    for yaw in np.radians(np.arange(0, 360, 12)):
        out = np.array([np.sin(yaw) * np.cos(PITCH), np.sin(PITCH), -np.cos(yaw) * np.cos(PITCH)])
        right = np.cross([0, 1, 0], out)
        right /= np.linalg.norm(right)
        up, near = np.cross(out, right), v @ out
        need = max(need, (abs(v @ right) / HALF_VIEW / WIDE + near).max(), (abs(v @ up) / HALF_VIEW + near).max())
    # the same as frameModel
    ball = np.linalg.norm(size) / 2 / HALF_VIEW * 0.86
    tall = (size[1] * 0.54 / HALF_VIEW + size[1] * 0.1 + max(size[0], size[2]) * 0.35) * 0.95
    return os.path.basename(path).split("_")[0], need / max(ball, tall) * ROOM


if __name__ == "__main__":
    with Pool(4) as pool:
        shares = pool.map(share, sorted(glob.glob(os.path.join(ROOT, "assets/Animals/*.glb"))))
    most = {}
    for species, value in shares:
        most[species] = max(value, most.get(species, 0))
    with open(OUT, "w", newline="\n") as f:
        f.write("--!strict\n-- Made by tools/animal_picture_fit.py: don't edit. The zoom (Viewport) at which an animal fills\n")
        f.write("-- its picture on a card, at least 1.35 times as wide as high, and nothing is cut off as it turns.\nreturn {\n")
        for species in sorted(most):
            f.write(f"\t{species} = {most[species]:.2f},\n")
        f.write("} :: { [string]: number }\n")
