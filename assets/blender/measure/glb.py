import json, struct, io
import numpy as np
from PIL import Image

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

def quat_mat(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])

def local_mat(n):
    if "matrix" in n:
        return np.array(n["matrix"]).reshape(4, 4).T
    M = np.eye(4)
    R = quat_mat(n.get("rotation", [0, 0, 0, 1]))
    S = np.diag(n.get("scale", [1, 1, 1]))
    M[:3, :3] = R @ S
    M[:3, 3] = n.get("translation", [0, 0, 0])
    return M

class GLB:
    def __init__(self, path):
        f = open(path, "rb").read()
        l = struct.unpack("<I", f[12:16])[0]
        self.j = json.loads(f[20:20 + l])
        off = 20 + l
        bl = struct.unpack("<I", f[off:off + 4])[0]
        self.bin = f[off + 8:off + 8 + bl]
        j = self.j
        self.names = [n.get("name") for n in j["nodes"]]
        parent = {}
        for i, n in enumerate(j["nodes"]):
            for c in n.get("children", []):
                parent[c] = i
        self.world = []
        for i in range(len(j["nodes"])):
            M = np.eye(4); k = i
            while k is not None:
                M = local_mat(j["nodes"][k]) @ M
                k = parent.get(k)
            self.world.append(M)

    def acc(self, i):
        a = self.j["accessors"][i]
        bv = self.j["bufferViews"][a["bufferView"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = CT[a["componentType"]]; nc = NC[a["type"]]
        assert bv.get("byteStride") in (None, np.dtype(dt).itemsize * nc)
        arr = np.frombuffer(self.bin, dt, a["count"] * nc, o).reshape(a["count"], nc)
        if a.get("normalized"):
            arr = arr.astype(float) / np.iinfo(dt).max
        return arr

    def node(self, name):
        return self.names.index(name)

    def mesh(self):
        mi = [i for i, n in enumerate(self.j["nodes"]) if "mesh" in n][0]
        pr = self.j["meshes"][self.j["nodes"][mi]["mesh"]]["primitives"][0]
        at = pr["attributes"]
        P = self.acc(at["POSITION"]).astype(float)
        W = self.world[mi]
        P = P @ W[:3, :3].T + W[:3, 3]
        N = self.acc(at["NORMAL"]).astype(float) @ W[:3, :3].T
        UV = self.acc(at["TEXCOORD_0"]).astype(float)
        J = self.acc(at["JOINTS_0"]).astype(int)
        Wt = self.acc(at["WEIGHTS_0"]).astype(float)
        I = self.acc(pr["indices"]).reshape(-1, 3).astype(int)
        skin = self.j["skins"][self.j["nodes"][mi]["skin"]]
        jn = [self.names[k] for k in skin["joints"]]
        return dict(P=P, N=N, UV=UV, J=J, W=Wt, I=I, jn=jn)

    def image(self):
        im = self.j["images"][0]
        bv = self.j["bufferViews"][im["bufferView"]]
        o = bv.get("byteOffset", 0)
        return np.asarray(Image.open(io.BytesIO(self.bin[o:o + bv["byteLength"]])).convert("RGB")).astype(float) / 255
