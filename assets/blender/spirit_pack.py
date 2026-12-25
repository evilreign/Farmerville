"""The spirit tree as the game gets it: assets/Decor/FarmPack_SpiritTree.glb, from what spirit_tree.py made.

    PYTHONPATH=/tmp/sculptlibs python assets/blender/spirit_tree.py --look ember        the sculpt, into /tmp/spirit
    PYTHONPATH=/tmp/sculptlibs python assets/blender/spirit_pack.py                     the parts, the pack
    PYTHONPATH=/tmp/sculptlibs python assets/blender/spirit_pack.py --frames 3 9 12     pictures of its clip at those seconds

What only shows while it is awake (light in the cracks, spirits, petals) are parts of their own; the clip's markers bring them
up (assets/animation/decor_spirit_tree.py, client/DecorClips.luau).
"""
import math
import os
import pickle
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "animation")]
import decor_pack as D  # noqa: E402
import sculpt as S  # noqa: E402
import spirit_leaves  # noqa: E402
import spirit_tree as T  # noqa: E402

TAU = math.tau
ITEM = "deco_spirit_tree"
LOOK = T.arg("--look", "ember")
L = T.LOOKS[LOOK]
TEX = os.path.join(os.path.dirname(HERE), "textures")
X0, Y0 = T.sway(L, L["face"]["eye"][1])

# where each part turns, in Blender's axes (front at -Y)
WISPS = {}
for _i in range(6):
    _a = TAU * _i / 6 + 0.5
    WISPS["Wisp" + "ABCDEF"[_i]] = (3.4 * math.cos(_a), 3.4 * math.sin(_a), 12.4 + 0.5 * (_i % 3))
JOINTS = dict({"SpiritLidL": (X0 + L["face"]["eye"][0], Y0 - 1.64, L["face"]["eye"][1]), "SpiritLidR": (X0 - L["face"]["eye"][0], Y0 - 1.64, L["face"]["eye"][1])}, **WISPS)
JOINTS.update({"Leaves" + c: (0, 0, 9.5) for c in "ABC"})
JOINTS.update({"Blossom" + c: (4.4 * math.cos(TAU * (i + 0.5) / 4), 4.4 * math.sin(TAU * (i + 0.5) / 4), 12.6) for i, c in enumerate("ABCD")})
JOINTS.update({"PetalRing" + c: (0, 0, z) for c, z in (("A", 3.0), ("B", 7.0), ("C", 11.5))})
RUNS = ("GlowRootTips", "GlowRoots", "GlowTrunk", "GlowBrow", "GlowBoughs")      # the light on its way up


def pale(k):
    return tuple(int(v + (255 - v) * k) for v in L["glow"])


PLAIN = dict({"SpiritPupils": pale(0.6)}, **{n: pale(0.15) for n in RUNS})
PLAIN.update({n: pale(0.6) for n in WISPS})
PLAIN.update({"Veil" + n: pale(0.1) for n in WISPS})
PLAIN.update({"PetalRing" + c: (255, 150, 186) for c in "ABC"})
LOOSE = [n for n in PLAIN if n.startswith(("Wisp", "Veil", "Petal"))]


def plain(name, bits, smooth=True):
    m = bpy.data.materials.new(name)
    return T.joined(name, bits, m, smooth)


def material(name, colour, normal=None, glow=None, alpha=False):
    """As glTF knows it. The importer makes Roblox's emissive mask out of the shine, which is a picture in colour here."""
    m = S.textured(name, colour, normal, alpha)
    if glow:
        from PIL import Image
        c = np.asarray(Image.open(colour).convert("RGB"), np.float32) / 255
        g = np.asarray(Image.open(glow).convert("L"), np.float32)[:, :, None] / 255
        path = colour[:-4] + "_shine.png"
        Image.fromarray((c / np.maximum(c.max(2, keepdims=True), 0.05) * g * 255).clip(0, 255).astype(np.uint8)).save(path)
        nt = m.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path)
        p = nt.nodes["Principled BSDF"]
        nt.links.new(t.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 1.0
    return m


def cards(name, sheets, mat):
    """Leaf cards, front and back: the game draws one side of a face only."""
    out = T.Cards()
    for v, f, uv, n in sheets:
        for flip in (False, True):
            b = len(out.v)
            out.v += v
            out.uv += uv
            out.n += n
            out.f += [tuple(b + i for i in (reversed(q) if flip else q)) for q in f]
    return out.build(name, mat)


def sheets_of(c, rows, cols):
    """The single sheets of a Cards. [(verts, faces, uvs, normals)]"""
    k, m = rows * cols, (rows - 1) * (cols - 1)
    return [(c.v[i * k:(i + 1) * k], [tuple(j - i * k for j in q) for q in c.f[i * m:(i + 1) * m]], c.uv[i * k:(i + 1) * k], c.n[i * k:(i + 1) * k]) for i in range(len(c.v) // k)]


def sector(sheet, n):
    p = np.mean(sheet[0], 0)
    return int((math.atan2(p[1], p[0]) % TAU) / TAU * n) % n


def painted_caps(caps, times):
    """The mushrooms' caps: amber on top with pale spots, and gills that shine."""
    o = T.joined("caps", caps, bpy.data.materials.new("x"))       # rings of ten, from the gills to the top
    ring = np.concatenate([np.repeat(np.arange(len(v) // 10) / (len(v) // 10 - 1), 10) for v, _ in caps])
    S.paint(o, np.repeat(ring[:, None], 3, 1).astype(np.float32), "ring")
    if times:
        S.modify(o, "SUBSURF", levels=times, render_levels=times, subdivision_type="SIMPLE")
    P, r = S.co(o), S.painted_values(o, "ring")[:, 0]
    lin = lambda c: (np.array(c) / 255.0) ** 2.2
    g = np.array(L["glow"], float)
    top = S.ramp(np.clip(r, 0, 1), (0.0, tuple(g * 0.95)), (0.2, tuple(g)), (0.42, tuple(g * (0.92, 0.74, 0.6))), (1.0, tuple(g * (0.74, 0.46, 0.36))))
    top = np.asarray(top) ** 2.2
    spot = (S.smooth(S.noise(P * 9.0, 7), 0.32, 0.46) * S.smooth(r, 0.35, 0.5))[:, None]
    S.paint(o, (top * (1 - spot) + lin((255, 240, 206)) * spot).astype(np.float32))
    glow = np.clip(1.0 - r * 1.5, 0.12, 0.9)
    S.paint(o, np.repeat(glow[:, None], 3, 1).astype(np.float32), "glow")
    S.modify(o, "TRIANGULATE")
    return o


def small_wood(lids, stems, caps):
    """The eyelids and the mushrooms, on one small picture. {part: object}"""
    s = T.joined("stems", stems, bpy.data.materials.new("x"))
    n = len(s.data.vertices)
    S.paint(s, np.tile(np.array([[0.76, 0.66, 0.52]], np.float32), (n, 1)))
    S.paint(s, np.zeros((n, 3), np.float32), "glow")
    S.modify(s, "TRIANGULATE")
    fine, plain_ = painted_caps(caps, 2), painted_caps(caps, 0)
    S.modify(plain_, "DECIMATE", ratio=0.6)

    def one(objects, name):
        copies = []
        for o in objects:
            c = o.copy()
            c.data = o.data.copy()
            bpy.context.scene.collection.objects.link(c)
            copies.append(c)
        bpy.ops.object.select_all(action="DESELECT")
        for c in copies:
            c.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        bpy.ops.object.join()
        copies[0].name = name
        return copies[0]
    light = []
    for o in lids:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        S.modify(c, "DECIMATE", ratio=min(1, 1100 / len(c.data.polygons)))
        S.modify(c, "TRIANGULATE")
        light.append(c)
    high, low = one(lids + [s, fine], "high"), one(light + [s, plain_], "low")
    counts = [len(o.data.polygons) for o in light] + [len(s.data.polygons) + len(plain_.data.polygons)]
    low.data.shade_smooth()
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    colour, normal, glow = S.bake(high, low, 1024)
    path = os.path.join(TEX, "spirit_tree_small")
    S.picture(colour, path + ".png")
    S.picture(normal, path + "_n.png")
    S.picture(glow, path + "_glow.png")
    mat = material("SpiritSmall", path + ".png", path + "_n.png", path + "_glow.png")
    out, a = {}, 0
    import bmesh
    names = ["SpiritLidL" if S.co(o)[:, 0].mean() > X0 else "SpiritLidR" for o in lids] + ["Mushrooms"]
    for name, k in zip(names, counts):
        o = low.copy()
        o.data = low.data.copy()
        bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not a <= f.index < a + k], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        a += k
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.name = name
        out[name] = o
    for o in [high, low, s, fine, plain_] + light + list(lids):
        bpy.data.objects.remove(o)
    return out


def veins(body):
    """More threads, laid on the bark: along the tips of the roots, and past the face on both sides. [(points, radii)]"""
    from mathutils.bvhtree import BVHTree
    skin = BVHTree.FromPolygons([tuple(p) for p in S.co(body)], [tuple(p.vertices) for p in body.data.polygons])
    rng = random.Random(21)
    out = []

    def lay(points, towards, width):
        """Shoots each point at the bark. A thread breaks where it misses."""
        run = []
        for p, d in zip(points, towards):
            hit = skin.ray_cast(Vector(p), Vector(d))[0]
            if hit is None or (run and (Vector(run[-1]) - hit).length > 0.7):
                if len(run) > 3:
                    out.append(run)
                run = []
            if hit is not None:
                run.append(tuple(hit))
        if len(run) > 3:
            out.append(run)
        for i in range(len(out)):
            if not isinstance(out[i], tuple):
                n = len(out[i])
                soft = np.array(out[i])
                for _ in range(2):                                 # no kinks where it steps over a ridge
                    soft[1:-1] = (soft[:-2] + 2 * soft[1:-1] + soft[2:]) / 4
                f = np.linspace(0, 1, n)
                out[i] = (soft, width * (0.25 + np.sin(math.pi * f) ** 0.5) * (0.85 + 0.25 * np.sin(np.arange(n) * 1.3)))
    for pts, rad, a, w in T.strand_lines(L):                       # out along each root
        P = S.through(pts, 150)[3:44]
        side = np.array([0.1 * math.sin(i * 0.5 + a) + 0.05 * math.sin(i * 1.7) for i in range(len(P))])
        c = np.stack([-np.sin(np.arctan2(P[:, 1], P[:, 0])), np.cos(np.arctan2(P[:, 1], P[:, 0]))], 1)
        lay([(p[0] + q[0] * s_, p[1] + q[1] * s_, p[2] + 1.2) for p, q, s_ in zip(P, c, side)], [(0, 0, -1)] * len(P), 0.028)
    for q in (-1, 1):                                              # up both sides of the face
        for k, (deg, z0, z1) in enumerate(((44, 1.3, 9.6), (60, 2.0, 8.8), (30, 7.4, 10.6))):
            ph = rng.uniform(0, 6)
            pts, d = [], []
            for z in np.arange(z0, z1, 0.13):
                b = math.radians(-90 + q * (deg + 6 * math.sin(z * 1.1 + ph) + 2.5 * math.sin(z * 3.7 + ph)))
                x, y = T.sway(L, z)
                pts.append((x + 6 * math.cos(b), y + 6 * math.sin(b), z))
                d.append((-math.cos(b), -math.sin(b), 0))
            lay(pts, d, 0.029 if k < 2 else 0.023)
    return out


def runs(body):
    """Threads of light in the cracks, by how far up the tree they are. {part: bits}"""
    out = {n: [] for n in RUNS}

    def stage(p):
        r = math.hypot(p[0], p[1])
        if p[2] < 2.4 and r > 2.3:
            return RUNS[0] if r > 3.9 else RUNS[1]
        return RUNS[2] if p[2] < 5.4 else RUNS[3] if p[2] < 9.2 else RUNS[4]

    def thread(P, R, name):
        if len(P) < 2:
            return
        t = np.gradient(P, axis=0)
        V, F = [], []
        for p, d, r in zip(P, t, R):
            o = np.array((p[0], p[1], 0.0)) if p[2] > 2.4 else np.array((p[0] * 0.3, p[1] * 0.3, 2.0))
            o = T.unit(o - T.unit(d) * np.dot(o, T.unit(d)))
            side = np.cross(T.unit(d), o)
            c = p + o * 0.035
            V += [c - side * r, c + o * r * 0.7, c + side * r, c - o * r * 0.7]
        for i in range(len(P) - 1):
            F += [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for j in range(4)]
        out[name].append((V, F))
    for P, R in [(P[::2], np.asarray(R)[::2] * 0.8 + 0.004) for P, R in T.cracks(L, T.strand_lines(L))] + veins(body):
        a = 0
        for i in range(1, len(P) + 1):
            if i == len(P) or stage(P[i]) != stage(P[a]):
                thread(P[a:i + 1], R[a:i + 1], stage(P[a]))
                a = i
    return out


def petals(seed, z0, z1, n=64):
    rng = random.Random(seed)
    bits = []
    for i in range(n):
        f = i / n
        a = TAU * 1.0 * f * 3 + rng.uniform(-0.3, 0.3)
        r = rng.uniform(5.2, 7.7)
        c = np.array((r * math.cos(a), r * math.sin(a), z0 + (z1 - z0) * (f + rng.uniform(-0.12, 0.12))))
        x = T.unit([rng.gauss(0, 1) for _ in range(3)])
        y = T.unit(np.cross(T.unit([rng.gauss(0, 1) for _ in range(3)]), x))
        up = np.cross(x, y)
        s = rng.uniform(0.08, 0.14)
        # a petal: narrow foot, round shoulders, a notch at its tip, and cupped
        half = ((-0.72, 0.28), (-0.2, 0.6), (0.35, 0.68), (0.78, 0.45), (0.95, 0.2))
        at = lambda u, w: c + (x * u + y * w + up * (0.55 * w * w + 0.12 * u * u)) * s
        v = [at(-1, 0)] + [at(u, -w) for u, w in half] + [at(0.72, 0)] + [at(u, w) for u, w in reversed(half)]
        q = [(0, 1, 11), (1, 2, 10, 11), (2, 3, 9, 10), (3, 4, 8, 9), (4, 5, 6), (4, 6, 8), (6, 7, 8)]
        bits.append((v, q))
        bits.append((v, [tuple(reversed(k)) for k in q]))
    return bits


class SpiritPack(D.Pack):
    def model(self, name):
        kept = os.path.join(T.OUT, LOOK + "_kept")
        with bpy.data.libraries.load(kept + ".blend") as (a, b):
            b.objects = [n for n in a.objects if n == "Trunk" or n.startswith("Lid")]
        got = [o for o in b.objects if o]
        for o in got:
            bpy.context.scene.collection.objects.link(o)
        with open(kept, "rb") as f:
            stems, caps = pickle.load(f)
        import shutil
        for a, b in (("bark", "bark"), ("bark_n", "bark_n"), ("bark_glow", "bark_glow")):
            shutil.copy(os.path.join(T.OUT, "%s_%s.png" % (LOOK, a)), os.path.join(TEX, "spirit_tree_%s.png" % b))
        for f in spirit_leaves.sheet(L["leaves"], os.path.join(T.OUT, LOOK)):
            shutil.copy(f, os.path.join(TEX, os.path.basename(f).replace(LOOK, "spirit_tree")))
        tex = lambda n: os.path.join(TEX, "spirit_tree_%s.png" % n)
        out = {}
        body = next(o for o in got if o.name.startswith("Trunk"))
        body.data.materials.clear()
        body.data.materials.append(material("SpiritBark", tex("bark"), tex("bark_n"), tex("bark_glow")))
        out["Body"] = body
        out.update(small_wood([o for o in got if o != body], stems, caps))
        leaf = material("SpiritLeaves", tex("leaves"), glow=tex("leaves_glow"), alpha=True)
        tops, falls = T.crown(L)
        tops, falls = sheets_of(tops, 3, 3), sheets_of(falls, 6, 2)
        for i, c in enumerate("ABC"):
            out["Leaves" + c] = cards("Leaves" + c, [q for q in tops if sector(q, 3) == i], leaf)
        pairs = [falls[i:i + 2] for i in range(0, len(falls), 2)]   # a strand is two crossed sheets
        for i, c in enumerate("ABCD"):
            out["Blossom" + c] = cards("Blossom" + c, [q for p in pairs if sector(p[0], 4) == i for q in p], leaf)
        out["SpiritPupils"] = plain("SpiritPupils", T.eyes(L))
        for n, bits in runs(body).items():
            out[n] = plain(n, bits)
        for i, (n, at) in enumerate(WISPS.items()):
            hearts, veils = T.wisp(at, 0.3 + 0.04 * (i % 3), (0, -1, 0), i, 8.5)     # they look ahead, to the front
            out[n], out["Veil" + n] = plain(n, hearts), plain("Veil" + n, veils)
        for i, (c, a, b) in enumerate((("A", 0.8, 5.5), ("B", 4.5, 9.5), ("C", 8.5, 14.0))):
            out["PetalRing" + c] = plain("PetalRing" + c, petals(i, a, b), False)
        for o in out.values():
            S.modify(o, "TRIANGULATE") if len(o.data.polygons) and any(len(p.vertices) > 3 for p in o.data.polygons) and not o.name.startswith(("Leaves", "Blossom")) else None
        return out


_parts = [ITEM]
PACK = SpiritPack("SpiritTree", {"spirit_tree": {ITEM: None}}, {ITEM: (16, 16, 20)}, JOINTS, PLAIN, loose=LOOSE, pictures=8,
                  ready={ITEM: {n: None for n in ["Body", "SpiritLidL", "SpiritLidR", "Mushrooms"] + ["Leaves" + c for c in "ABC"] + ["Blossom" + c for c in "ABCD"]}})


# ---------------------------------------------------------------------------
# Pictures of the clip
# ---------------------------------------------------------------------------
def frame(t, name, night=True, face=False, res=(720, 768)):
    """The tree at a second of its clip: poses, and what the markers have lit by then."""
    import decor_frames as FR
    import decor_rig as RIG
    import decor_spirit_tree as A
    if A.CLIP not in RIG.CLIPS:
        A.clips()
    c, rig = RIG.CLIPS[A.CLIP], A.RIGS[ITEM]
    for part, up in {**rig["joints"], **rig.get("welds", {})}.items():
        PACK.hang[part] = up if up != RIG.TOP else None
    lit = {n: 0.0 for n in list(rig["hides"]) + list(rig["shines"])}
    for at, m in sorted(c["markers"]):
        what, whom = m.split(" ")
        if what in ("Light", "Dim") and at <= t:
            f = min((t - at) / (1.2 if what == "Light" else 2.0), 1)
            lit[whom] += ((1 if what == "Light" else 0) - lit[whom]) * f
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T.stage(res, night, 20)
    before = set(bpy.data.objects)
    PACK.load({ITEM: (0, 0, 0)}, {j: FR.at(keys, t) for j, keys in c["joints"].items()})
    for o in set(bpy.data.objects) - before:
        part = o.name.split("__")[-1].split(".")[0]
        p = o.data.materials[0].node_tree.nodes["Principled BSDF"]
        if part in rig["shines"]:
            a, b = rig["shines"][part]
            p.inputs["Emission Strength"].default_value = a + (b - a) * lit[part]
        elif part in rig["hides"]:
            o.hide_render = lit[part] < 0.02
            p.inputs["Alpha"].default_value = lit[part] * (0.3 if part.startswith("Veil") else 1)
            p.inputs["Emission Strength"].default_value = 0.9 if part.startswith("Veil") else 5 if part.startswith("Wisp") else 1.1 if part.startswith("Petal") else 2.2
    on = lit["GlowBoughs"]
    T.lamps(L, on > 0.5, night)
    if face:
        T.shot(name, (X0 - 2.6, -10.4, 5.2), (X0, 0, 5.4), 50)
    else:
        T.shot(name, (-9, -33, 7.5), (0, 0, 9.0), 56)
    if night:
        T.bloomed(os.path.join(T.OUT, name + ".png"), 0.4 + 0.5 * on)


if __name__ == "__main__":
    if "--frames" in sys.argv:
        from PIL import Image
        times = [float(a) for a in sys.argv[sys.argv.index("--frames") + 1:] if a.replace(".", "").isdigit()]
        shots = []
        for t in times:
            for near in (False, True):
                n = "frame_%s_%s" % (t, "face" if near else "all")
                frame(t, n, "--day" not in sys.argv, near)
                shots.append(Image.open(os.path.join(T.OUT, n + ".png")).convert("RGB"))
        w, h = shots[0].size
        sheet = Image.new("RGB", (w * len(times), h * 2))
        for i, im in enumerate(shots):
            sheet.paste(im, (w * (i // 2), h * (i % 2)))
        sheet.save(os.path.join(T.OUT, "frames.jpg"), quality=90)
    else:
        PACK.export()
        PACK.check()
