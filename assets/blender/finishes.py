"""Gold and diamond skins for the animals and their items.

    python3 assets/blender/finishes.py bake Goat_White Tiger_Orange     gold and diamond
    python3 assets/blender/finishes.py gold Goat_White Tiger_Orange     gold alone
    python3 assets/blender/finishes.py goods FarmPack_Goods:none        gold for a pack of items (or :item,item to cut those)
    python3 assets/blender/finishes.py stone Goat_Brown=Goat            writes assets/Animals/Goat_Diamond.glb
    python3 assets/blender/finishes.py goodstones NAME FarmPack_GoodsFur ...   writes assets/Goods/NAME.glb
    python3 assets/blender/finishes.py goldbody Tiger_Orange            writes assets/Animals/Tiger_Gold.glb (after gold)
    python3 assets/blender/finishes.py goldgoods NAME FarmPack_Goods ...   writes assets/Goods/NAME.glb, the BEADS items
    python3 assets/blender/finishes.py goldpack NAME Goat_Brown=Goat ...   writes assets/Finishes/NAME.glb (FarmPack_... for items)
    python3 assets/blender/finishes.py preview out.png Goat_White ...   ordinary, gold and diamond

A skin is a set of PBR maps on the mesh's own UVs, so the game keeps one mesh per
animal and only swaps the skin (src/shared/FinishLook.luau). For each body:

  gold     the painted pattern as light and dark gold, engraved: stripes, spots
           and wool still show. Metal, polished on the light parts.
  diamond  made by diamond.py. What is left of an older look here (stone, cut, diamond) is no longer used.

The eyes keep their painted colour in both, or the animal looks blind. Colours of a
species share one mesh and one UV layout, so a body needs one skin per finish.
Needs bpy, numpy, scipy and Pillow. Bakes go to build/finishes (not in git).
"""
import io, json, os, re, struct, sys, zlib

import bpy
import bmesh  # only there once bpy is
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combine_variants import TURNED, turn_bones

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ANIMALS = os.path.join(ROOT, "assets", "Animals")
OUT = os.path.join(ROOT, "build", "finishes")

GOLD = [(0.0, (104, 46, 6)), (0.35, (200, 100, 14)), (0.7, (255, 164, 34)), (1.0, (255, 204, 92))]
# Eyes that aren't a plain ball: where, and how far their parts reach.
OTHER_EYES = {"Good_FrogSlime": [((x, -0.68, 1.56), 0.25) for x in (-0.54, 0.54)],
              "Good_CobraVenom": [((0.61, -0.82, 2.36), 0.07), ((0.97, -0.79, 2.36), 0.07)]}
CALM_GOODS = {"Good_TigerFur": 1.0}  # fur whose stripes the shards would hide
GOOD_FACETS, GOOD_PIXELS = 520, 512  # of an item
# No clusters of small spots, pits or bumps (see without_spots). SPOTTED get their spots painted over,
# BUMPY (and SPOTTED) a much shallower engraving.
SPOTTED = {"Carbuncle", "GlowcapStag", "DireWolf", "WoollyRhino", "Yeti", "WoollyMammoth", "Griffin", "Dodo", "Procoptodon", "IrishElk", "Andrewsarchus", "Megatherium", "Skunk", "RedFox", "BighornSheep", "Cougar", "Wolverine", "Cheetah", "Jaguar", "Hyena", "Anaconda", "Hippo", "Lion", "Gorilla", "Macaque", "Baboon", "Llama", "Crocodile", "Good_SheepWool", "Good_TurkeyFeather", "Good_CheetahFur", "Good_JaguarMilk", "Good_HyenaFur", "Good_AnacondaEgg", "Good_IguanaEgg"}
BUMPY = {"Tiger", "Frog", "Armadillo", "Elephant", "Rhino", "KomodoDragon", "Iguana", "Meerkat", "Good_BighornWool", "Good_DodoEgg", "Good_ArmadilloMilk", "Good_Truffle", "Good_OstrichEgg"}
STRIPED = {"Good_FireSalamanderSkin"}  # orange stripes on a black skin: bright polished gold on dark bronze (see stripes)
RIMMED = {"Lion"}  # skin is painted on their eyeballs, round a black-rimmed eye
# Bodies that get a gold body of their own, without loose tufts of up to so many faces: in metal each
# tuft reflects another way than the skin round it, and hundreds of them read as clustered marks.
SLEEK = {"Cheetah": 16, "Jaguar": 16, "Tiger": 16, "Lion_Lioness": 16, "Lion": 2, "Gorilla": 16, "Macaque": 16, "Baboon": 16, "Hyena": 16, "Crocodile": 8, "Sheep": 0, "Rabbit": 12,
         "Skunk": 16, "RedFox": 16, "BighornSheep": 16, "Cougar": 16, "Wolverine": 16, "Dodo": 8, "Procoptodon": 16, "IrishElk": 16,
         "Andrewsarchus": 16, "Megatherium": 16,
         "Carbuncle": 16, "GlowcapStag": 16, "DireWolf": 16, "WoollyRhino": 16, "Yeti": 16, "WoollyMammoth": 16, "Griffin": 16}
SOFT = {"Sheep"}  # its gold body has the wool smoothed from round lumps to a gently rolling fleece
# Painted plates, dots or patches that no smoothing saves: plain gold, shaped only by the body itself.
PLAIN = {"Rabbit", "Armadillo", "GiantTortoise", "Ostrich", "Sheep", "Good_GlowcapStagMilk", "Good_AndrewsarchusHair", "Good_MegatheriumFur", "Good_ArmadilloMilk", "Good_JaguarMilk", "Good_TortoiseEgg", "Good_SheepWool", "Good_CrocodileTooth"}
OWN_BODY = {"Cow_Bull", "Pig_Hog", "Lion_Lioness"}  # as in AnimalInfo.luau
TUFTS = 60
CRUMBS = {"Warthog": 0.05}  # its mane is full of slivers this small, which would eat the facets: merge them first
# Loose parts of an item, by their number of faces, that its gold and diamond ones go without: clusters
# of beads, studs, rings and balls. Its gold one is a body of its own then (the goldgoods command).
BEADS = {"Good_ArmadilloMilk": (48,), "Good_JaguarMilk": (56, 86, 96), "Good_TurkeyFeather": (64,), "Good_CrocodileTooth": (120,),
         "Good_SheepWool": (90, 116), "Good_TortoiseEgg": (22, 32, 64)}
STONE_MR = 128  # the shine of a stone is the same all over, but for the eyes: a tiny picture will do
SOFT_STEPS = 7
GOLD_MIDDLE = 0.62  # how light the gold of an animal or item is halfway at least, from 0 to 1
EYE_PIXELS, FACE_PIXELS = 3.0, 1.5  # times the pixels of the body, each way
FACE_FACETS = 300
MOST_FACETS = 1400  # with a detailed face, again without those round the eyes
FACETS = 700  # of a cut body, without the ones round its eyes


def ramp(stops, t):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(t, xs, [s[1][c] for s in stops]) for c in range(3)], -1).astype(np.float32)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# ---------------------------------------------------------------- reading a body

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    """Imports a .glb and returns its mesh objects."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith("Icosphere")]:  # how the importer draws bones
        new.remove(o); bpy.data.objects.remove(o)
    return new, [o for o in new if o.type == "MESH"]


def image_of(obj):
    for node in obj.data.materials[0].node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image.colorspace_settings.name != "Non-Color":  # not a gloss map
            im = node.image
            a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)
            return a[::-1, :, :3] * 255  # top row first
    raise RuntimeError(obj.name + " has no texture")


def raster(obj, n):
    """Position, normal, tangent and bitangent of the surface at every texel, a mask, and
    which triangle it is on with the distance to that triangle's nearest edge."""
    me = obj.data
    me.calc_tangents()
    count = len(me.loops)
    def read(name, dim):
        a = np.empty(count * dim, np.float32)
        me.loops.foreach_get(name, a)
        return a.reshape(-1, dim)
    normal, tangent, sign = read("normal", 3), read("tangent", 3), read("bitangent_sign", 1)
    vi = np.empty(count, np.int32); me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
    m = np.array(obj.matrix_world, np.float32)
    pos = (co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])[vi]
    turn = unit(m[:3, :3].T).T
    normal, tangent = unit(normal @ turn.T), unit(tangent @ turn.T)
    uv = np.empty(count * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * n
    uv[:, 1] = n - uv[:, 1]
    data = np.concatenate([pos, normal, tangent, sign], 1)
    out = np.zeros((n, n, data.shape[1]), np.float32)
    mask = np.zeros((n, n), bool)
    face = np.zeros((n, n), np.int32)
    rim = np.zeros((n, n), np.float32)
    tris = np.array([p.loop_indices[:] for p in me.polygons])
    for f, t in enumerate(tris):
        a, b, c = uv[t]
        lo = np.clip(np.floor(np.min(uv[t], 0) - 1), 0, n - 1).astype(int)
        hi = np.clip(np.ceil(np.max(uv[t], 0) + 1), 0, n).astype(int)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-6 or (hi <= lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
        w1 = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
        w0 = 1 - w1 - w2
        slack = -0.75 / max(np.sqrt(abs(area)), 1)  # a little over the edge: no gaps at seams
        inside = (w0 >= slack) & (w1 >= slack) & (w2 >= slack)
        v = w0[..., None] * data[t[0]] + w1[..., None] * data[t[1]] + w2[..., None] * data[t[2]]
        sub = out[lo[1]:hi[1], lo[0]:hi[0]]
        sub[inside] = v[inside]
        mask[lo[1]:hi[1], lo[0]:hi[0]] |= inside
        face[lo[1]:hi[1], lo[0]:hi[0]][inside] = f
        long = [np.linalg.norm(pos[t[(k + 2) % 3]] - pos[t[(k + 1) % 3]]) for k in range(3)]
        size = np.linalg.norm(np.cross(pos[t[1]] - pos[t[0]], pos[t[2]] - pos[t[0]]))
        near = np.min([w * size / max(l, 1e-9) for w, l in zip((w0, w1, w2), long)], 0)
        rim[lo[1]:hi[1], lo[0]:hi[0]][inside] = near[inside]
    p, nn, tt = out[..., :3], unit(out[..., 3:6]), out[..., 6:9]
    tt = unit(tt - nn * (tt * nn).sum(-1, keepdims=True))
    bb = np.cross(nn, tt) * np.sign(out[..., 9:10] + 1e-9)
    return p, nn, tt, bb, mask, face, rim


def eyes_of(species):
    """Eye centres (offsets from the Head bone at rest) and radius, from Animals.luau."""
    text = open(os.path.join(ROOT, "src", "shared", "Animals.luau")).read()
    m = re.search(r"\n\t%s = \{.*?radius = ([\d.]+), restLeft = Vector3\.new\(([^)]*)\), restRight = Vector3\.new\(([^)]*)\)" % species, text, re.S)
    return float(m[1]), [[float(x) for x in g.split(",")] for g in (m[2], m[3])]


def eye_spots(new, species):
    rig = next(o for o in new if o.type == "ARMATURE")
    head = rig.matrix_world @ rig.data.bones["Head"].head_local
    hips = rig.matrix_world @ rig.data.bones["Hips"].head_local
    forward = 1 if (head - hips).y > 0 else -1
    radius, eyes = eyes_of(species)
    return radius, [np.array([head.x + x * forward, head.y - z * forward, head.z + y], np.float32) for x, y, z in eyes]


def near_eyes(p, mask, paint, eyes, radius, rimmed=False):
    """1 on the eyes. At their rim only what isn't coloured like the skin beside it. rimmed: only the black and the
    strong colour of the eye itself, not the pale fur round it or the lashes hidden in the brow."""
    keep = np.zeros(p.shape[:2], np.float32)
    for e in eyes:
        if rimmed:
            d = np.linalg.norm(p - e, axis=-1) / radius
            high = np.abs(p[..., 2] - e[2]) / radius
            black = np.clip((78 - paint @ np.array([0.3, 0.59, 0.11], np.float32)) / 24, 0, 1)
            strong = np.clip((1 - paint.min(-1) / np.maximum(paint.max(-1), 1) - 0.6) / 0.08, 0, 1)
            eye = np.maximum(np.maximum(black, strong), np.clip((0.4 - d) / 0.1, 0, 1))
            keep = np.maximum(keep, eye * np.clip((1.05 - d) / 0.06, 0, 1) * np.clip((0.62 - high) / 0.06, 0, 1))
            continue
        d = np.linalg.norm(p - e, axis=-1) / radius
        beside = mask & (d > 1.3) & (d < 1.9)
        skin = np.median(paint[beside], 0) if beside.any() else np.array([128, 128, 128])
        # The skin's own colour in light or shade is still skin.
        shade = np.clip((paint @ skin) / max(skin @ skin, 1), 0.8, 1.35)[..., None]
        other = np.clip((np.linalg.norm(paint - shade * skin, axis=-1) - 14) / 16, 0, 1)
        keep = np.maximum(keep, np.clip((1.12 - d) / 0.06, 0, 1) * np.maximum(np.clip((0.45 - d) / 0.1, 0, 1), other))
    return keep * mask


# ---------------------------------------------------------------- the two finishes

def pattern(rgb, mask, keep):
    """The painting as 0 (dark) to 1 (light), and its fine detail as a height."""
    luma = (rgb @ np.array([0.3, 0.59, 0.11], np.float32)) / 255
    use = mask & (keep < 0.01)
    lo, hi = np.percentile(luma[use], [3, 97])
    spread = max(hi - lo, 0.3)  # a plain animal stays nearly plain
    t = np.clip((luma - hi) / spread + 1, 0, 1)
    w = mask.astype(np.float32)
    soft = lambda a, s: ndimage.gaussian_filter(a * w, s) / np.maximum(ndimage.gaussian_filter(w, s), 1e-3)
    size = rgb.shape[0] / 512
    return t, (luma - soft(luma, 6 * size)) / spread


def without_spots(rgb, mask, keep):
    """The painting with its spots painted over in the colour round them. Clusters of small
    spots or pits upset people with trypophobia, and engraved in metal they look like holes."""
    k = max(3, rgb.shape[0] // 22)
    full = spread_out(rgb, mask)
    clean = np.stack([ndimage.gaussian_filter(ndimage.grey_closing(ndimage.gaussian_filter(full[..., c], 1), size=(k, k)), k / 3) for c in range(3)], -1)
    return (clean * (1 - keep[..., None]) + rgb * keep[..., None]).astype(np.float32)


def plain(rgb, place, mask, keep):
    """The painting blurred over the body itself, not over its picture, until only its broad light
    and dark are left. `place` is where each texel sits."""
    use = np.argwhere(mask & (keep < 0.01))
    some = use[np.random.default_rng(1).permutation(len(use))[:4000]]
    at, paint = place[some[:, 0], some[:, 1]], rgb[some[:, 0], some[:, 1]]
    reach = np.linalg.norm(np.ptp(at, 0)) * 0.05
    w = np.exp(-((at[:, None] - at[None]) ** 2).sum(-1) / (2 * reach ** 2))
    soft = w @ paint / w.sum(1, keepdims=True)
    every = np.argwhere(mask)
    d, near = cKDTree(at).query(place[every[:, 0], every[:, 1]], 12)
    d = 1 / np.maximum(d, 1e-6) ** 2
    clean = rgb.copy()
    clean[every[:, 0], every[:, 1]] = (soft[near] * d[..., None]).sum(1) / d.sum(1, keepdims=True)
    return (clean * (1 - keep[..., None]) + rgb * keep[..., None]).astype(np.float32)


def spread_out(img, mask):
    """Fills the gaps between UV islands with the nearest texel, for mip maps."""
    i = ndimage.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


def to_byte(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def lifted(t, use):
    """A dark animal or item would come out as copper: brings its middle tone up."""
    middle = np.median(t[use])
    return t ** (np.log(GOLD_MIDDLE) / np.log(max(middle, 0.02))) if middle < GOLD_MIDDLE else t


def gold(rgb, t, height, open_):
    n = rgb.shape[0]
    fold = np.clip((open_ - 0.35) / 0.6, 0, 1)
    colour = ramp(GOLD, (0.47 + 0.48 * t + np.clip(height, -0.4, 0.4) * 0.5) * (0.62 + 0.38 * fold))
    gy, gx = np.gradient(ndimage.gaussian_filter(height, 0.7 * n / 512))
    k = 3.2 * n / 512
    tangent = unit(np.stack([-gx * k, gy * k, np.ones_like(gx)], -1))
    metal = np.full_like(t, 0.95)
    rough = 0.32 - 0.14 * t + 0.25 * (1 - fold)
    return colour, tangent, metal, rough


def on_head(obj):
    """How much each facet belongs to the head, 0 to 1."""
    head = {g.index for g in obj.vertex_groups if g.name in ("Head", "Jaw")}
    on = [sum(g.weight for g in v.groups if g.group in head) for v in obj.data.vertices]
    return np.array([min(1, min(on[v] for v in q.vertices)) for q in obj.data.polygons])


def body_of(variant):
    return variant if variant in OWN_BODY else variant.split("_")[0]


def tuft_faces(co, tris, most):
    """Which triangles belong to loose pieces of at most `most` faces. The .glb splits vertices
    at seams, so pieces are joined by position."""
    _, i = np.unique(co.round(4), axis=0, return_inverse=True)
    t = i.ravel()[tris]
    links = np.concatenate([t[:, :2], t[:, 1:]])
    n = i.max() + 1
    _, part = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (n, n)), directed=False)
    of = part[t[:, 0]]
    return np.bincount(of)[of] <= most


def soften(co, tris, free):
    """Smooths a body where `free` is 1. Returns the new points and normals."""
    _, first, same = np.unique(np.round(co, 4), axis=0, return_index=True, return_inverse=True)
    same = same.ravel(); p, move = co[first].astype(np.float64), free[first][:, None] * 0.6
    t = same[tris]; n = len(p)
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]])
    near = (coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr() > 0).astype(np.float64)
    count = np.maximum(np.asarray(near.sum(1)), 1)
    for _ in range(SOFT_STEPS):
        p += (near @ p / count - p) * move
    normal = np.zeros_like(p); flat = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    for k in range(3):
        np.add.at(normal, t[:, k], flat)
    return p[same].astype(np.float32), unit(normal)[same].astype(np.float32)


def fixed_bone(name):
    return name in ("Head", "Jaw") or name.startswith(("Ear", "Lid", "Leg"))


def shave(obj, most):
    me = obj.data
    gone = tuft_faces(np.array([v.co[:] for v in me.vertices]), np.array([q.vertices[:] for q in me.polygons]), most)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if gone[f.index]], context="FACES")
    bm.to_mesh(me); bm.free()


def export_gold_body(variant, finish="Gold"):
    """Writes assets/Animals/<body>_<finish>.glb: the ordinary file with its gold (or diamond: diamond.py) skin and without tufts."""
    body = body_of(variant)
    raw = open(os.path.join(ANIMALS, variant + ".glb"), "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    g = json.loads(raw[20:20 + size]); old = raw[28 + size:]
    kinds = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
    def read(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; w = width[a["type"]]; kind = np.dtype(kinds[a["componentType"]])
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0); step = v.get("byteStride", w * kind.itemsize)
        rows = np.frombuffer(old, np.uint8, step * (a["count"] - 1) + w * kind.itemsize, at)
        return np.lib.stride_tricks.as_strided(rows, (a["count"], w * kind.itemsize), (step, 1)).copy().view(kind)
    prim = g["meshes"][0]["primitives"][0]
    tris = read(prim["indices"]).reshape(-1, 3).astype(np.int64)
    softer = {}
    if body in SOFT:
        fixed = np.array([fixed_bone(g["nodes"][i]["name"]) for i in g["skins"][0]["joints"]])
        at = prim["attributes"]; w = read(at["WEIGHTS_0"]); w = w / w.sum(1, keepdims=True)
        softer[at["POSITION"]], softer[at["NORMAL"]] = soften(read(at["POSITION"]), tris, 1 - (w * fixed[read(at["JOINTS_0"])]).sum(1))
    kept = tris[~tuft_faces(read(prim["attributes"]["POSITION"]), tris, SLEEK.get(body, 0))]
    used, tight = np.unique(kept, return_inverse=True)
    blob, views, accs = bytearray(), [], []
    def view(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), **({"target": target} if target else {})})
        blob.extend(data)
        return len(views) - 1
    def accessor(i, a, target=None):
        accs.append({**{k: v for k, v in g["accessors"][i].items() if k not in ("min", "max", "byteOffset")}, "bufferView": view(a.tobytes(), target), "count": len(a),
                     **({"min": a.min(0).tolist(), "max": a.max(0).tolist()} if "min" in g["accessors"][i] else {})})
        return len(accs) - 1
    new = {"attributes": {k: accessor(i, softer.get(i, read(i))[used], 34962) for k, i in prim["attributes"].items()}, "material": 0}
    kind = np.uint16 if len(used) < 65536 else np.uint32
    new["indices"] = accessor(prim["indices"], tight.reshape(-1, 1).astype(kind), 34963)
    accs[-1]["componentType"] = 5123 if kind is np.uint16 else 5125
    skin = g["skins"][0]
    inverse = read(skin["inverseBindMatrices"])
    if body.split("_")[0] in TURNED:
        turn_bones(g)
        inverse = inverse * np.tile(np.array([-1, 1, -1, 1], np.float32), 4)
    skin["inverseBindMatrices"] = accessor(skin["inverseBindMatrices"], inverse)
    name = body + "_" + finish
    maps = (("", "color"), ("_normal", "normal"), ("_mr", "mr"))
    g["images"] = [{"name": name + n, "mimeType": "image/jpeg", "bufferView": view(jpeg(os.path.join(OUT, f"{variant}_{finish}_{k}.png"), 512 if k == "mr" else None))} for n, k in maps]
    g["textures"] = [{"source": i, "sampler": 0} for i in range(3)]
    g["materials"] = [{"name": name, "normalTexture": {"index": 1}, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}}}]
    g["meshes"][0]["primitives"] = [new]
    for n in g["nodes"] + g["scenes"]:
        if n.get("name") == variant:
            n["name"] = name
    g.pop("animations", None); g.pop("extensionsUsed", None)
    g["accessors"], g["bufferViews"], g["buffers"] = accs, views, [{"byteLength": len(blob)}]
    text = json.dumps(g, separators=(",", ":")).encode(); text += b" " * (-len(text) % 4)
    while len(blob) % 4:
        blob.append(0)
    path = os.path.join(ANIMALS, name + ".glb")
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    print(f"exported {name}.glb, {len(tris)} -> {len(kept)} triangles, {os.path.getsize(path) // 1024} KB", flush=True)


def drop_tufts(me, near):
    """Takes most of the loose tufts off a furry body, all but the TUFTS biggest: they can't be cut
    any further, so hundreds of them would leave no facets for the body. Nothing near the eyes goes."""
    co = np.array([v.co[:] for v in me.vertices])
    links = np.array([e.vertices[:] for e in me.edges])
    _, part = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (len(co), len(co))), directed=False)
    faces, area, eye = np.zeros(part.max() + 1), np.zeros(part.max() + 1), np.full(part.max() + 1, np.inf)
    for q in me.polygons:
        faces[part[q.vertices[0]]] += 1; area[part[q.vertices[0]]] += q.area
    np.minimum.at(eye, part, near(co))
    tufts = np.where((faces <= 16) & (eye > 3))[0]
    if len(tufts) < 400:  # a crocodile keeps its scutes
        return
    gone = np.zeros(len(faces), bool); gone[tufts[np.argsort(-area[tufts])][TUFTS:]] = True
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if gone[part[v.index]]], context="VERTS")
    bm.to_mesh(me); bm.free()
    print("  took off", gone.sum(), "of", len(tufts), "tufts", flush=True)


def cut(obj, eyes, radius, crumbs=0):
    """The body as a cut stone: few, large, flat facets. The skin round the eyes is left
    alone, so the lids still close. Bones and weights carry over."""
    new = obj.copy(); new.data = obj.data.copy()
    bpy.context.collection.objects.link(new)
    me = new.data
    m = np.array(new.matrix_world)
    co = np.array([v.co[:] for v in me.vertices]) @ m[:3, :3].T + m[:3, 3]
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4 / max(np.linalg.norm(m[:3, 0]), 1e-6))
    if crumbs:
        scale = np.linalg.norm(m[:3, 0])
        far = [v for v in bm.verts if min(np.linalg.norm(m[:3, :3] @ np.array(v.co) + m[:3, 3] - e) for e in eyes) > radius * 3]
        bmesh.ops.remove_doubles(bm, verts=far, dist=crumbs / scale)
    bm.to_mesh(me); bm.free()
    drop_tufts(me, lambda c: np.min([np.linalg.norm(c @ m[:3, :3].T + m[:3, 3] - e, axis=1) for e in eyes], 0) / radius)
    co = np.array([v.co[:] for v in me.vertices]) @ m[:3, :3].T + m[:3, 3]
    near = np.min([np.linalg.norm(co - e, axis=1) for e in eyes], 0) / radius
    new.vertex_groups.new(name="_cut")
    face = {g.index for g in new.vertex_groups if g.name in ("Head", "Jaw") or g.name.startswith("Lid")}
    on_face = [min(1, sum(g.weight for g in v.groups if g.group in face)) for v in me.vertices]
    guarded = sum(1 for p in me.polygons if min(near[v] for v in p.vertices) < 1.5)
    total = len(me.polygons)
    whole, most = me.copy(), min(total * 0.6, MOST_FACETS + guarded)
    # The face keeps more facets than the body, so its nose and mouth still show. A detailed face can
    # eat the whole budget: then raise it, and then favour the face less, until the body has its share.
    for favour in (0.8, 0.5, 0.0):
        budget = min(most, FACETS + FACE_FACETS + guarded)
        new.data = whole
        group = new.vertex_groups["_cut"]  # the mesh holds the groups
        for i, d in enumerate(near):
            group.add([i], float(np.clip((d - 1.5) / (1.5 if favour else 0.2), 0, 1)) * (1 - favour * on_face[i]), "REPLACE")
        bpy.context.view_layer.update()
        while True:
            new.data = whole.copy()
            decimate(new, budget / total, "_cut")
            on = [any(g.group in face and g.weight > 0.3 for g in v.groups) for v in new.data.vertices]
            body = sum(1 for q in new.data.polygons if not any(on[v] for v in q.vertices))
            if body >= FACETS * 0.9 or budget >= most:
                break
            budget = min(most, budget + (FACETS - body) * 1.3)
        if body >= FACETS * 0.55:
            break
    me = new.data
    new.vertex_groups.remove(new.vertex_groups["_cut"])
    near = np.min([np.linalg.norm(corners(new) - e, axis=1) for e in eyes], 0) / radius
    eye = np.array([min(near[v] for v in q.vertices) < 1.15 for q in me.polygons])
    unwrap(new, np.where(eye, EYE_PIXELS, np.where(on_head(new) > 0.5, FACE_PIXELS, 1.0)))
    print("  cut", total, "->", len(me.polygons), "facets,", guarded, "kept round the eyes,", body, "on the body", flush=True)
    return new


def decimate(new, ratio, group=""):
    mod = new.modifiers.new("Cut", "DECIMATE")
    mod.ratio = min(1, ratio)
    if group:
        mod.vertex_group = group; mod.vertex_group_factor = 10
    while new.modifiers[0] != mod:
        bpy.context.view_layer.objects.active = new
        bpy.ops.object.modifier_move_up(modifier="Cut")
    bpy.context.view_layer.objects.active = new
    bpy.ops.object.modifier_apply(modifier="Cut")
    for p in new.data.polygons:
        p.use_smooth = False


def unwrap(new, scale=None):
    """`scale` says for each face how many times the pixels it gets, each way."""
    me = new.data
    bpy.context.view_layer.objects.active = new
    bpy.ops.object.select_all(action="DESELECT"); new.select_set(True)
    def project(chosen):
        me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool)); me.edges.foreach_set("select", np.zeros(len(me.edges), bool))
        me.polygons.foreach_set("select", chosen)
        bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=0.6, island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
    if scale is None:
        project(np.ones(len(me.polygons), bool))
        return
    for k in np.unique(scale):
        project(scale == k)
    def islands(change, **how):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
        change(**how)
        bpy.ops.object.mode_set(mode="OBJECT")
    islands(bpy.ops.uv.average_islands_scale)
    layer = me.uv_layers.active.data
    for q in me.polygons:
        for li in q.loop_indices:
            layer[li].uv = layer[li].uv * float(scale[q.index])
    islands(bpy.ops.uv.pack_islands, rotate=True, scale=True, margin=0.004)


ICE = [(0.0, (22, 84, 176)), (0.25, (76, 156, 232)), (0.5, (158, 214, 250)), (0.72, (226, 244, 255)), (1.0, (255, 255, 255))]


def look_inside(obj, geo):
    """What you see through each facet of a clear stone: the facets at the back, some of them
    through one more reflection. Every shard is a flat tone, as in a real cut diamond.
    Returns the tone 0..1 and which shard it is."""
    p, nn, mask, face = geo[0], geo[1], geo[4], geo[5]
    me = obj.data
    m = np.array(obj.matrix_world)
    co = [Vector(c) for c in corners(obj)]
    # Only the facets of the same loose part count: a horn doesn't show the jar behind it.
    links = np.array([e.vertices[:] for e in me.edges])
    _, part = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (len(co), len(co))), directed=False)
    polys = [q.vertices[:] for q in me.polygons]
    of = np.array([part[q[0]] for q in polys])
    trees, first = {}, {}
    for k in np.unique(of):
        first[k] = np.where(of == k)[0]
        trees[k] = BVHTree.FromPolygons(co, [polys[f] for f in first[k]])
    rng = np.random.default_rng(5)
    count = len(me.polygons)
    normals = unit(np.array([q.normal[:] for q in me.polygons]) @ m[:3, :3].T)
    bend = unit(-normals + rng.normal(0, 0.28, (count, 3)))
    own, back = rng.random(count), rng.random(count)
    pts, faces = p[mask], face[mask]
    tone = np.empty(len(pts), np.float32); shard = np.empty(len(pts), np.int64)
    skip = max(obj.dimensions) * 1e-3
    for i in range(len(pts)):
        f = faces[i]
        way = bend[f]
        tree, ids = trees[of[f]], first[of[f]]
        hit, _, j, _ = tree.ray_cast(Vector(pts[i] + way * skip), Vector(way))
        if hit is None:
            j = k = f
        else:
            j = ids[j]
            way = way - 2 * way.dot(normals[j]) * normals[j]
            _, _, k, _ = tree.ray_cast(hit + Vector(way) * skip, Vector(way))
            k = j if k is None else ids[k]
        tone[i] = 0.44 * own[f] + 0.34 * back[j] + 0.22 * back[k]
        shard[i] = (f * 7919 + j * 104729 + k) % 1000003
    return tone, shard


def diamond(rgb, obj, source, n, paint_shows=0.3, calm=None):
    """Maps for the cut body `obj`; `source` is the painted one, for the eyes and the pattern.
    `calm`, 0 to 1 for each facet, quiets the shards so that the painting shows instead.
    Worked out at twice the size, so the edges of the shards come out smooth."""
    small = raster(obj, n)
    n *= 2
    geo = raster(obj, n)
    p, mask, rim = geo[0], geo[4], geo[6]
    # The painting at each texel: from the nearest texel of the painted body.
    sp, smask = source[0], source[4]
    _, i = cKDTree(sp[smask]).query(p[mask], workers=2)
    paint = np.zeros((n, n, 3), np.float32); paint[mask] = rgb[smask][i]
    t = ndimage.gaussian_filter(pattern(paint, mask, np.zeros((n, n)))[0], 1.2)[mask]
    tone, shard = look_inside(obj, geo)
    quiet = np.zeros(len(tone)) if calm is None else calm[geo[5][mask]]
    c = ramp(ICE, np.clip((tone - 0.5) * 2.0 * (1 - 0.8 * quiet) + 0.51 + (paint_shows + 0.9 * quiet) * (t - 0.5 - 0.14 * quiet), 0, 1))
    # Some shards split the light into colours.
    fire = (shard * 48271 % 65521) / 65521
    for low, tint in ((0.0, (255, 170, 226)), (0.03, (160, 255, 226)), (0.06, (190, 170, 255)), (0.09, (255, 240, 170))):
        hit = (fire >= low) & (fire < low + 0.03)
        c[hit] = c[hit] * 0.45 + np.array(tint, np.float32) * 0.55
    wide = max(obj.dimensions) * 0.0022
    c += (255 - c) * (np.clip(1 - rim[mask] / wide, 0, 1) * 0.8 * (1 - 0.75 * quiet))[:, None]
    colour = np.zeros_like(paint); colour[mask] = c
    half = lambda a: spread_out(a, mask).reshape(n // 2, 2, n // 2, 2, 3).mean((1, 3))
    colour, paint, geo = half(colour), half(paint), small
    n //= 2
    flat = np.zeros_like(paint); flat[..., 2] = 1
    return colour, flat, np.full((n, n), 0.4, np.float32), np.full((n, n), 0.06, np.float32), geo, paint


def folds(objs, n):
    """How open each spot of the surface is, 0 in a deep fold to 1."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 24
    if not sc.world:
        sc.world = bpy.data.worlds.new("World")
    sc.world.light_settings.distance = max(objs[0].dimensions) * 0.12
    nt = objs[0].data.materials[0].node_tree
    node = nt.nodes.new("ShaderNodeTexImage"); node.image = bpy.data.images.new("Folds", n, n, float_buffer=True)
    nt.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type="AO", margin=4)
    a = np.empty(n * n * 4, np.float32); node.image.pixels.foreach_get(a)
    nt.nodes.remove(node)
    return ndimage.gaussian_filter(a.reshape(n, n, 4)[::-1, :, 0], 1)


def save(name, finish, rgb, mask, keep, colour, tangent, metal, rough):
    k = keep[..., None]
    colour = colour * (1 - k) + rgb * k
    tangent = unit(tangent * (1 - k) + np.array([0, 0, 1], np.float32) * k)
    metal, rough = metal * (1 - keep), rough * (1 - keep) + 0.18 * keep
    mr = np.stack([np.full_like(rough, 255), rough * 255, metal * 255], -1)
    os.makedirs(OUT, exist_ok=True)
    for kind, img in (("color", colour), ("normal", tangent * 127.5 + 127.5), ("mr", mr)):
        Image.fromarray(spread_out(to_byte(img), mask)).save(os.path.join(OUT, f"{name}_{finish}_{kind}.png"))


def rest(new):
    """The pose it was modelled in, without a clip playing."""
    for o in new:
        o.animation_data_clear()
        if o.type == "ARMATURE":
            for b in o.pose.bones:
                b.matrix_basis.identity()
    bpy.context.view_layer.update()


def bake_animal(variant, stones=True):
    clear()
    new, meshes = load(os.path.join(ANIMALS, variant + ".glb"))
    rest(new)
    obj = max(meshes, key=lambda o: len(o.data.vertices))
    rgb = image_of(obj)
    n = rgb.shape[0]
    if body_of(variant) in SLEEK:
        shave(obj, SLEEK[body_of(variant)])
    if body_of(variant) in SOFT and not stones:
        fixed = {g.index for g in obj.vertex_groups if fixed_bone(g.name)}
        free = np.array([1 - min(1, sum(g.weight for g in v.groups if g.group in fixed)) for v in obj.data.vertices])
        co, _ = soften(np.array([v.co[:] for v in obj.data.vertices]), np.array([q.vertices[:] for q in obj.data.polygons]), free)
        obj.data.vertices.foreach_set("co", co.ravel()); obj.data.update()
    geo = raster(obj, n)
    radius, eyes = eye_spots(new, variant.split("_")[0])
    if variant == "Pig_Hog":  # its head is wider than the pig's: look for the dark of its eyes
        dark = geo[4] & (rgb.sum(-1) < 110)
        eyes = [geo[0][dark & (np.linalg.norm(geo[0] - e, axis=-1) < radius * 2.2)].mean(0) for e in eyes]
        print("  hog eyes", eyes, flush=True)
    keep = near_eyes(geo[0], geo[4], rgb, eyes, radius, variant.split("_")[0] in RIMMED)
    species = variant.split("_")[0]
    painted = rgb
    if species in PLAIN:
        rgb = plain(rgb, geo[0], geo[4], keep)
    elif species in SPOTTED:
        rgb = without_spots(rgb, geo[4], keep)
    t, height = pattern(rgb, geo[4], keep)
    open_ = folds([obj], n)
    if species in PLAIN:
        height, open_ = height * 0, 1 - (1 - open_) * 0.35
    elif species in SPOTTED or species in BUMPY:
        height, open_ = height * 0.3, 1 - (1 - open_) * 0.5
    t = lifted(t, geo[4] & (keep < 0.01))
    save(variant, "Gold", painted, geo[4], keep, *gold(rgb, t, height, open_))

    if not stones:
        return
    stone = cut(obj, eyes, radius, CRUMBS.get(species, 0))
    stone.name = stone.data.name = "Stone"
    *maps, sgeo, paint = diamond(rgb, stone, geo, 512 if n <= 512 else 1024, calm=on_head(stone))
    save(variant, "Diamond", paint, sgeo[4], near_eyes(sgeo[0], sgeo[4], paint, eyes, radius), *maps)
    for o in list(bpy.context.scene.objects):
        o.hide_render = False
    bpy.data.objects.remove(obj)
    stone.data.materials.clear()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, variant + "_Diamond.blend"))
    print(variant, "done", flush=True)


# ---------------------------------------------------------------- the items

def jpeg(path, size=None):
    im = Image.open(path).convert("RGB")
    if size and im.width > size:
        im = im.resize((size, size), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=92, subsampling=0)
    return b.getvalue()


def export_stone(variant, body):
    """Writes assets/Animals/<body>_Diamond.glb: the ordinary file with the cut body and its
    skin in place of its own. Bones stay byte for byte the same, so every clip fits."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, variant + "_Diamond.blend"))
    obj = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Stone"))
    me = obj.data
    raw = open(os.path.join(ANIMALS, variant + ".glb"), "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    g = json.loads(raw[20:20 + size]); old = raw[28 + size:]
    skin = g["skins"][0]
    turned = body.split("_")[0] in TURNED
    if turned:
        turn_bones(g)
    joint = {g["nodes"][n]["name"]: i for i, n in enumerate(skin["joints"])}
    names = [v.name for v in obj.vertex_groups]
    pos, nrm, uvs, jts, wts = [], [], [], [], []
    layer = me.uv_layers.active.data
    for q in me.polygons:
        for li in q.loop_indices:
            v = me.vertices[me.loops[li].vertex_index]
            x, y, z = v.co; a, b, c = q.normal
            pos.append((x, z, -y)); nrm.append((a, c, -b))
            u, w = layer[li].uv; uvs.append((u, 1 - w))
            near = sorted(((e.weight, joint[names[e.group]]) for e in v.groups if names[e.group] in joint), reverse=True)[:4]
            near += [(0, 0)] * (4 - len(near)); total = sum(e[0] for e in near)
            wts.append([e[0] / total for e in near]); jts.append([e[1] for e in near])
    blob, views, accs = bytearray(), [], []
    def view(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), **({"target": target} if target else {})})
        blob.extend(data)
        return len(views) - 1
    def accessor(a, kind, code, target, bounds=False):
        accs.append({"bufferView": view(a.tobytes(), target), "componentType": code, "count": len(a), "type": kind,
                     **({"min": a.min(0).tolist(), "max": a.max(0).tolist()} if bounds else {})})
        return len(accs) - 1
    f32 = lambda a: np.array(a, np.float32)
    prim = {"attributes": {
        "POSITION": accessor(f32(pos), "VEC3", 5126, 34962, True), "NORMAL": accessor(unit(f32(nrm)), "VEC3", 5126, 34962),
        "TEXCOORD_0": accessor(f32(uvs), "VEC2", 5126, 34962), "JOINTS_0": accessor(np.array(jts, np.uint8), "VEC4", 5121, 34962),
        "WEIGHTS_0": accessor(f32(wts), "VEC4", 5126, 34962)},
        "indices": accessor(np.arange(len(pos), dtype=np.uint16), "SCALAR", 5123, 34963), "material": 0}
    binds = g["accessors"][skin["inverseBindMatrices"]]; bv = g["bufferViews"][binds["bufferView"]]
    inverse = old[bv.get("byteOffset", 0):][:bv["byteLength"]]
    if turned:
        inverse = (np.frombuffer(inverse, np.float32).reshape(-1, 4, 4) * np.array([-1, 1, -1, 1], np.float32)).tobytes()
    accs.append({**binds, "bufferView": view(inverse), "byteOffset": 0})
    skin["inverseBindMatrices"] = len(accs) - 1
    name = body + "_Diamond"
    g["images"] = [{"name": name + n, "mimeType": "image/jpeg", "bufferView": view(jpeg(os.path.join(OUT, f"{variant}_Diamond_{k}.png"), STONE_MR if k == "mr" else None))} for n, k in (("", "color"), ("_mr", "mr"))]
    g["textures"] = [{"source": 0, "sampler": 0}, {"source": 1, "sampler": 0}]
    g["materials"] = [{"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 1}}}]
    g["meshes"][0]["primitives"] = [prim]
    for n in g["nodes"]:
        if n["name"] == variant:
            n["name"] = name
    for n in g["scenes"]:
        if n.get("name") == variant:
            n["name"] = name
    g.pop("animations", None); g.pop("extensionsUsed", None)
    g["accessors"], g["bufferViews"], g["buffers"] = accs, views, [{"byteLength": len(blob)}]
    text = json.dumps(g, separators=(",", ":")).encode(); text += b" " * (-len(text) % 4)
    while len(blob) % 4:
        blob.append(0)
    path = os.path.join(ANIMALS, name + ".glb")
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    print(f"exported {name}.glb, {len(me.polygons)} facets, {os.path.getsize(path) // 1024} KB", flush=True)


def export_good_stones(out, chosen):
    """Writes assets/Goods/<out>.glb. `chosen` is {pack: [item, ...]}."""
    clear()
    objs = []
    for pack, names in chosen.items():
        with bpy.data.libraries.load(os.path.join(OUT, pack + "_Diamond.blend")) as (src, dst):
            dst.objects = [n + "_Diamond" for n in names]
        for name, o in zip(names, dst.objects):
            bpy.context.collection.objects.link(o)
            m = material(name, "Diamond", os.path.join(OUT, "jpg"))
            m.name = name + "_Diamond"
            o.data.materials.clear(); o.data.materials.append(m)
            o.parent = None; o.matrix_world = Matrix.Translation((len(objs) * 6, 0, 0))
            o.name = o.data.name = name + "_Diamond__Body"
            objs.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    path = os.path.join(ROOT, "assets", "Goods", out + ".glb")
    bpy.context.scene.name = out
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported", path, os.path.getsize(path) // 1024, "KB", flush=True)


def export_gold(name, chosen):
    """Writes assets/Finishes/<name>.glb: small plates that only carry the gold skins into
    Studio. `chosen` is [(bake, [what wears it, ...]), ...]: one animal, or the items of a pack."""
    clear()
    n = 0
    for bake, wearers in chosen:
        m = material(bake, "Gold", os.path.join(OUT, "jpg"))
        m.name = bake + "_Gold"
        for w in wearers:
            me = bpy.data.meshes.new(f"Finish_{w}_Gold__Plate")
            me.from_pydata([(-.5, 0, 0), (.5, 0, 0), (.5, 0, 1), (-.5, 0, 1), (0, .1, .5)], [],
                           [(0, 1, 2, 3), (1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)])
            uv = me.uv_layers.new(name="UVMap").data
            for li, l in enumerate(me.loops):
                x, _, z = me.vertices[l.vertex_index].co
                uv[li].uv = (x + .5, z)
            me.materials.append(m)
            o = bpy.data.objects.new(me.name, me)
            o.location = (n % 10 * 1.5, 0, n // 10 * 1.5)
            bpy.context.collection.objects.link(o); n += 1
    folder = os.path.join(ROOT, "assets", "Finishes"); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".glb")
    bpy.context.scene.name = name
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported", path, n, "plates", os.path.getsize(path) // 1024, "KB", flush=True)


def items_of(pack):
    raw = open(os.path.join(ROOT, "assets", "Goods", pack + ".glb"), "rb").read()
    g = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    return sorted({m["name"].split("__")[0].removeprefix("Good_") for m in g["meshes"]})


def weld(obj):
    """Joins the vertices the .glb had to split, so loose parts are whole again."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(obj.data); bm.free()


def eye_faces(obj):
    """Which faces of an item are its eyes: round balls of 12 x 8 (the generators' eye()),
    with the glint and the pupil on them. Also how many eyes there are."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    seen, parts = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, part = [v], []
        seen.add(v)
        while stack:
            a = stack.pop(); part.append(a.co[:])
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b); stack.append(b)
        co = np.array(part); lo, hi = co.min(0), co.max(0)
        parts.append((co, (lo + hi) / 2, (hi - lo) / 2))
    bm.free()
    balls = [(co, c, h.max()) for co, c, h in parts if len(co) == 86 and h.max() < h.min() * 1.04]
    whites = lambda c, r: any(c2 is not c and r > r2 * 1.2 and np.linalg.norm(c - c2) < r for _, c2, r2 in balls)
    eyes = [e for e in balls if not whites(e[1], e[2])]
    found = [co for co, *_ in balls]
    for at, r in OTHER_EYES.get(obj.name.split("__")[0], ()):
        found += [co for co, c, h in parts if np.linalg.norm(c - at) < r and h.max() < r]
        eyes.append((None, np.array(at), r))
    # World 2's items: a tiny highlight (38 or 42 points) on a ball, some with a coloured ring and a pupil. Their lids stay out.
    for co, c, h in parts:
        near = [(b, m, r) for b, m, r in parts if len(b) in (56, 80, 114, 128, 146) and r.max() < 0.24 and np.linalg.norm(m - c) < max(0.13, 0.65 * r.max())]
        if len(co) in (38, 42) and near and h.max() < max(0.035, 0.27 * max(r.max() for *_, r in near)):
            found += [co] + [b for b, *_ in near]
            eyes.append((None, c, 0))
    found += [co for co, c, h in parts if len(co) <= 62 and any(np.linalg.norm(c - e) < r * 1.3 and h.max() < r for _, e, r in eyes)]
    me = obj.data
    if not eyes:
        return np.zeros(len(me.polygons), bool), 0
    d, _ = cKDTree(np.concatenate(found)).query([v.co[:] for v in me.vertices])
    return np.array([(d[list(q.vertices)] < 1e-3).all() for q in me.polygons]), len(eyes)


def cut_parts(obj):
    """Cuts every loose part of an item by itself, so that horns, ears and lids keep their
    shape. Big parts get the most facets; small ones such as single locks stay as they are."""
    bpy.ops.object.select_all(action="DESELECT"); obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = list(bpy.context.selected_objects)
    area = [sum(q.area for q in o.data.polygons) for o in parts]
    for o, a in zip(parts, area):
        have, want = len(o.data.polygons), 34 + GOOD_FACETS * a / sum(area)
        if have > 48 and want < have:
            decimate(o, want / have)
        for q in o.data.polygons:
            q.use_smooth = False
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


# What is left closes the gaps: (faces of the part, scale, whether only its upper half).
REFIT = {"Good_SheepWool": [(288, (1.15, 1.15, 1.15), False), (312, (1, 0.88, 0.88), False)],  # the ball grows, its straps close round it
         "Good_TortoiseEgg": [(952, (1, 1, 1.3), True)]}  # an egg, not a ball


def without_beads(obj):
    counts = BEADS.get(obj.name.split("__")[0])
    if not counts:
        return
    me = obj.data
    _, same = np.unique(np.round([v.co[:] for v in me.vertices], 4), axis=0, return_inverse=True)
    f = same.ravel()[np.array([q.vertices[:] for q in me.polygons])]; e = np.concatenate([f[:, :2], f[:, 1:]]); n = f.max() + 1
    _, part = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    points, part = part[same.ravel()], part[f[:, 0]]
    for faces, scale, upper in REFIT.get(obj.name.split("__")[0], []):
        for k in np.where(np.bincount(part) == faces)[0]:
            mine = np.where(points == k)[0]; co = np.array([me.vertices[i].co[:] for i in mine]); mid = (co.min(0) + co.max(0)) / 2
            new = mid + (co - mid) * scale
            if upper:
                new = np.where((co[:, 2] > mid[2])[:, None], new, co)
            for i, c in zip(mine, new):
                me.vertices[i].co = c
    gone = np.isin(np.bincount(part)[part], counts)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[q for q in bm.faces if gone[q.index]], context="FACES")
    bm.to_mesh(me); bm.free()
    print("  ", obj.name, "goes without", gone.sum(), "of", len(gone), "faces", flush=True)


def export_gold_goods(out, packs):
    """Writes assets/Goods/<out>.glb: the BEADS items without those parts. They have no picture: the
    game puts the ordinary gold skin on them, which fits because the UVs are the same."""
    clear()
    objs = []
    for pack in packs:
        for o in load(os.path.join(ROOT, "assets", "Goods", pack + ".glb"))[1]:
            name = o.name.split("__")[0]
            if name not in BEADS:
                bpy.data.objects.remove(o); continue
            without_beads(o)
            o.data.materials.clear()
            o.parent = None; o.matrix_world = Matrix.Translation((len(objs) * 6, 0, 0))
            o.name = o.data.name = name + "_Gold__Body"
            objs.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    path = os.path.join(ROOT, "assets", "Goods", out + ".glb")
    bpy.context.scene.name = out
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_normals=True,
                              export_materials="NONE", export_animations=False)
    print("exported", path, len(objs), "items", os.path.getsize(path) // 1024, "KB", flush=True)


def striped(rgb, up, mask):
    """Where the orange stripes of a STRIPED item are and where its black skin is, from 0 to 1. up: how high
    each texel lies, because the glowing ground under the item is orange too."""
    size = rgb.shape[0] / 512
    full = ndimage.gaussian_filter(spread_out(rgb, mask), (1.2 * size, 1.2 * size, 0))
    ease = lambda a, b, v: (lambda q: q * q * (3 - 2 * q))(np.clip((v - a) / (b - a), 0, 1))
    stripe = ease(42, 74, full[..., 1] - full[..., 2]) * ease(0.3, 0.5, up)
    return stripe, ease(104, 78, full @ np.array([0.3, 0.59, 0.11], np.float32)) * (1 - stripe)


def stripes(rgb, up, mask, colour, normal, metal, rough):
    """Gold for an item that is known by its orange stripes: they shine, the black skin stays a dark, dull bronze.
    Both are smooth, with one soft step between them."""
    size = rgb.shape[0] / 512
    stripe, skin = striped(rgb, up, mask)
    fold = np.clip(colour[..., :1] / 255, 0.55, 1)
    want = np.array((214, 128, 26), np.float32) * (1 - stripe - skin)[..., None] + np.array((255, 214, 104), np.float32) * stripe[..., None] + np.array((104, 52, 12), np.float32) * skin[..., None]
    gy, gx = np.gradient(ndimage.gaussian_filter(stripe, 1.5 * size))
    k = 1.6 * size
    tangent = unit(np.stack([-gx * k, gy * k, np.ones_like(gx)], -1))
    m = mask[..., None]
    return (np.where(m, want * fold, colour).astype(np.float32), np.where(m, tangent, normal).astype(np.float32), metal,
            np.where(mask, 0.3 - 0.12 * stripe + 0.22 * skin, rough).astype(np.float32))


def bake_goods(pack):
    pack, _, some = pack.partition(":")  # FarmPack_Goods:Good_ChickenEgg cuts only that one
    clear()
    _, meshes = load(os.path.join(ROOT, "assets", "Goods", pack + ".glb"))
    meshes.sort(key=lambda o: o.name)
    rgb = image_of(meshes[0]); n = rgb.shape[0]
    for o in meshes:
        without_beads(o)
    mask, keep, eyes = np.zeros((n, n), bool), np.zeros((n, n), np.float32), {}
    geos = {}
    for o in meshes:
        flags, count = eye_faces(o)
        g = raster(o, n)
        geos[o.name] = (g, flags)
        mask |= g[4]; keep = np.maximum(keep, (flags[g[5]] & g[4]).astype(np.float32))
        eyes[o.name] = count
    print(pack, "eyes:", eyes, flush=True)
    t, height = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    painted, eased = rgb, np.ones((n, n), np.float32)
    for name, (g, _) in geos.items():  # light and dark within each item, not within the pack
        name = name.split("__")[0]
        if name in PLAIN or name in SPOTTED:
            rgb = np.where(g[4][..., None], plain(rgb, g[0], g[4], keep) if name in PLAIN else without_spots(rgb, g[4], keep), rgb)
        t1, h1 = pattern(rgb, g[4], keep)
        h1 = h1 * (0 if name in PLAIN else 0.3 if name in SPOTTED or name in BUMPY else 1)
        t[g[4]], height[g[4]] = lifted(t1, g[4] & (keep < 0.01))[g[4]], h1[g[4]]
        if name in PLAIN or name in SPOTTED or name in BUMPY:
            eased[g[4]] = 0.4
    open_ = 1 - (1 - ndimage.zoom(folds(meshes, n // 4), 4, order=1)) * eased
    maps = gold(rgb, t, height, open_)
    for name, (g, _) in geos.items():
        if name.split("__")[0] in STRIPED:
            maps = stripes(rgb, g[0][..., 2], g[4], *maps)
    save(pack, "Gold", painted, mask, keep, *maps)
    del mask, keep
    stones = []
    for o in meshes:
        g, flags = geos.pop(o.name)
        if some and o.name.split("__")[0] not in some.split(","):
            continue
        stone = o.copy(); stone.data = o.data.copy(); bpy.context.collection.objects.link(stone)
        stone.data.materials.clear()
        # The eyes go aside while the rest is cut.
        only = stone.copy(); only.data = stone.data.copy(); bpy.context.collection.objects.link(only)
        for piece, drop in ((stone, flags), (only, ~flags)):
            bm = bmesh.new(); bm.from_mesh(piece.data); bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if drop[f.index]], context="FACES")
            bm.to_mesh(piece.data); bm.free(); weld(piece)
        stone = cut_parts(stone)
        cutcount = len(stone.data.polygons)
        if len(only.data.polygons):
            bpy.ops.object.select_all(action="DESELECT"); only.select_set(True); stone.select_set(True)
            bpy.context.view_layer.objects.active = stone
            bpy.ops.object.join()
        else:
            bpy.data.objects.remove(only)
        unwrap(stone)
        name = o.name.split("__")[0]
        *maps, sgeo, paint = diamond(rgb, stone, g, GOOD_PIXELS * (2 if name in CALM_GOODS else 1), 0.6, np.full(len(stone.data.polygons), CALM_GOODS.get(name, 0.0)))
        k = ((sgeo[5] >= cutcount) & sgeo[4]).astype(np.float32)
        save(name, "Diamond", paint, sgeo[4], k, *maps)
        stone.name = stone.data.name = name + "_Diamond"
        stone.location.x = 0
        stones.append(stone)
    if some == "none":
        print(pack, "gold", flush=True)
        return
    for o in meshes:
        bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, pack + "_Diamond.blend"))
    print(pack, "done", flush=True)


# ---------------------------------------------------------------- pictures

def material(name, finish, jpegs=None):
    m = bpy.data.materials.new(f"{name}_{finish}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    def tex(kind, data):
        node = nt.nodes.new("ShaderNodeTexImage")
        path = os.path.join(OUT, f"{name}_{finish}_{kind}.png")
        if jpegs:  # for export: smaller files, and named as Studio shows them
            os.makedirs(jpegs, exist_ok=True)
            data_, path = jpeg(path, (STONE_MR if finish == "Diamond" else 1024) if kind == "mr" else None), os.path.join(jpegs, f"{name}_{finish}_{kind}.jpg")
            open(path, "wb").write(data_)
        node.image = bpy.data.images.load(path)
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        return node.outputs[0]
    nt.links.new(tex("color", False), bsdf.inputs["Base Color"])
    split = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex("mr", True), split.inputs[0])
    nt.links.new(split.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(split.outputs[2], bsdf.inputs["Metallic"])
    bump = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("normal", True), bump.inputs["Color"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return m


def sky():
    """The kind of surroundings Roblox reflects: blue sky, clouds and haze."""
    h, w = 512, 1024
    rng = np.random.default_rng(3)
    v = np.linspace(1, -1, h)[:, None] * np.ones((1, w))
    noise = sum(ndimage.zoom(rng.random((4 * 2 ** i, 8 * 2 ** i)), (h / (4 * 2 ** i), w / (8 * 2 ** i)), order=3, mode="grid-wrap") / 2 ** i for i in range(5))
    cloud = np.clip((noise - np.percentile(noise, 62)) * 3, 0, 1) * np.clip(v * 5, 0, 1)
    up = np.clip(v, 0, 1)[..., None]
    s = np.array([0.72, 0.86, 1.0]) * (1 - up) + np.array([0.16, 0.38, 0.86]) * up
    s = s * (1 - cloud[..., None]) + 1.25 * cloud[..., None]
    g = np.array([0.5, 0.56, 0.62]) * np.ones((h, w, 1))  # Roblox reflects the sky alone, haze below
    s = np.where(v[..., None] > 0, s, g)
    environment(s)


def environment(rgb):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new("Sky", w, h, float_buffer=True)
    im.pixels.foreach_set(np.concatenate([rgb, np.ones((h, w, 1))], -1)[::-1].astype(np.float32).ravel())
    im.pack()
    world = bpy.data.worlds.new("World"); bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    back = next(n for n in nt.nodes if n.type == "BACKGROUND")
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = im
    nt.links.new(env.outputs[0], back.inputs[0])


def star(at, size, colour, cam):
    """A sparkle: what the particles look like in the game."""
    me = bpy.data.meshes.new("Star")
    pts = []
    for i in range(8):
        a, r = i * np.pi / 4, (1, 0.1)[i % 2]
        pts.append((np.cos(a) * r * size * (0.6 if i % 4 == 0 else 1), np.sin(a) * r * size, 0))
    me.from_pydata(pts, [], [list(range(8))])
    o = bpy.data.objects.new("Star", me)
    bpy.context.collection.objects.link(o)
    o.matrix_world = cam.matrix_world.to_3x3().to_4x4()
    o.location = at
    m = bpy.data.materials.new("Star"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*colour, 1); e.inputs[1].default_value = 1.6
    nt.links.new(e.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    me.materials.append(m)
    o.visible_shadow = o.visible_glossy = o.visible_diffuse = False


def stage(width, height, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2; sc.cycles.glossy_bounces = 1; sc.cycles.diffuse_bounces = 1
    sc.render.resolution_x, sc.render.resolution_y = width, height
    sc.view_settings.view_transform = "Standard"
    sky()
    sun = bpy.data.lights.new("Sun", "SUN"); sun.energy = 3.2; sun.angle = 0.03; sun.color = (1, 0.95, 0.86)
    so = bpy.data.objects.new("Sun", sun); so.rotation_euler = (0.75, 0.25, 0.5)
    bpy.context.collection.objects.link(so)
    me = bpy.data.meshes.new("Ground"); me.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("Ground", me); bpy.context.collection.objects.link(ground)
    m = bpy.data.materials.new("Grass"); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (0.16, 0.36, 0.09, 1); b.inputs["Roughness"].default_value = 1
    me.materials.append(m)


def bring(name, finish):
    """One animal in the scene: its root objects, body, head and hips."""
    if finish == "Diamond":
        with bpy.data.libraries.load(os.path.join(OUT, name + "_Diamond.blend")) as (src, dst):
            dst.objects = [o for o in src.objects]
        new = [o for o in dst.objects if o]
        for o in new:
            bpy.context.collection.objects.link(o)
        obj = next(o for o in new if o.type == "MESH" and o.name.startswith("Stone"))
    else:
        new, meshes = load(os.path.join(ANIMALS, name + ".glb"))
        obj = max(meshes, key=lambda o: len(o.data.vertices))
    rest(new)
    if finish:
        obj.data.materials.clear(); obj.data.materials.append(material(name, finish))
    rig = next(o for o in new if o.type == "ARMATURE")
    at = lambda b: np.array(rig.matrix_world @ rig.data.bones[b].head_local)
    return [o for o in new if o.parent is None], obj, at("Head"), at("Hips")


def corners(obj):
    co = np.empty(len(obj.data.vertices) * 3, np.float32); obj.data.vertices.foreach_get("co", co)
    m = np.array(obj.matrix_world)
    return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def preview(out, names, closeup=False, px=560, samples=16):
    """One row per animal: ordinary, gold, diamond."""
    rows = []
    for name in names:
        clear()
        stage(px * 3, int(px * 0.78), samples)
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); bpy.context.collection.objects.link(cam)
        bpy.context.scene.camera = cam
        group = [bring(name, f) for f in (None, "Gold", "Diamond")]
        _, obj, head, hips = group[0]
        co = corners(obj)
        face = np.arctan2(head[1] - hips[1], head[0] - hips[0])
        want = np.radians(180 + (62 if closeup else 30))  # to the left, a little towards the camera
        turn = Matrix.Rotation(want - face, 4, "Z")
        co = co @ np.array(turn)[:3, :3].T
        head = np.array(turn)[:3, :3] @ head
        size = co.max(0) - co.min(0)
        skull = np.linalg.norm(co[:, :2] - head[:2], axis=1) + np.abs(co[:, 2] - head[2])
        mid = head + (0, 0, 0) if closeup else (co.max(0) + co.min(0)) / 2
        gap = size[0] * 1.1 if not closeup else 5.2 * np.linalg.norm(eyes_of(name.split("_")[0])[1][0])
        for i, (roots, *_ ) in enumerate(group):
            move = Matrix.Translation(((i - 1) * gap - mid[0], -mid[1], 0)) @ turn
            for r in roots:
                r.matrix_world = move @ r.matrix_world
        bpy.context.view_layer.update()
        wide = max(gap * 3.12, size[2] * 1.12 * 3 / 0.78 if not closeup else 0)
        cam.data.lens = 60
        away = wide / (36 / 60)
        cam.location = (0, -away, mid[2] + away * 0.13)
        cam.rotation_euler = (Vector((0, 0, mid[2])) - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        rng = np.random.default_rng(zlib.crc32(name.encode()))
        for (roots, obj, *_), glow in zip(group[1:], ((1, 0.9, 0.5), (0.88, 0.96, 1))):
            pts = corners(obj)
            view = unit(np.array(cam.location) - pts)
            nrm = np.array([obj.matrix_world.to_3x3() @ v.normal for v in obj.data.vertices])
            front = np.where(((unit(nrm) * view).sum(1) > 0.3) & (pts[:, 0] > np.percentile(pts[:, 0], 45)))[0]
            for j in rng.choice(front, 5):
                star(pts[j] + view[j] * 0.5, wide * rng.uniform(0.006, 0.016), glow, cam)
        path = f"/tmp/finish_{name}.png"
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        rows.append(Image.open(path).convert("RGB"))
    sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y)); y += r.height
    sheet.save(out)


def preview_goods(out, pack, names, px=420, samples=16):
    """Three rows: ordinary, gold and diamond, one column per item."""
    clear()
    stage(px * len(names), int(px * 3 * 0.95), samples)
    _, meshes = load(os.path.join(ROOT, "assets", "Goods", pack + ".glb"))
    plain = {o.name.split("__")[0]: o for o in meshes}
    with bpy.data.libraries.load(os.path.join(OUT, pack + "_Diamond.blend")) as (src, dst):
        dst.objects = [n + "_Diamond" for n in names]
    skin = material(pack, "Gold")
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = max(3.3 * len(names), 9.4)
    cam.rotation_euler = (np.radians(76), 0, 0)
    up = Vector((0, np.cos(np.radians(76)), np.sin(np.radians(76))))
    cam.location = Vector((0, -np.sin(np.radians(76)), np.cos(np.radians(76)))) * 60 + Vector((0, 0, 1.2))
    shown = []
    for col, name in enumerate(names):
        for row in range(3):
            if row == 2:
                o = next(o for o in dst.objects if o.name.startswith(name + "_Diamond")); bpy.context.collection.objects.link(o)
                o.data.materials.clear(); o.data.materials.append(material(name, "Diamond"))
            else:
                o = plain[name].copy(); o.data = plain[name].data.copy(); bpy.context.collection.objects.link(o)
                if row:
                    o.data.materials.clear(); o.data.materials.append(skin)
            o.parent = None
            o.rotation_mode = "XYZ"; o.rotation_euler = (0, 0, np.radians(-24))
            o.location = Vector(((col - (len(names) - 1) / 2) * 3.2, 0, 0)) + up * (1 - row) * 3.05 - Vector((0, 0, 0.1))
            shown.append((row, o))
    for o in meshes:
        bpy.data.objects.remove(o)
    bpy.data.objects["Ground"].location.z = -30
    bpy.context.view_layer.update()
    rng = np.random.default_rng(4)
    for row, o in shown:
        if row:
            pts = corners(o); front = np.where((pts[:, 1] < np.median(pts[:, 1])) & (abs(pts[:, 0] - pts[:, 0].mean()) > np.ptp(pts[:, 0]) * 0.32))[0]
            for j in rng.choice(front if len(front) else len(pts), 3):
                star(pts[j] + np.array((0, -2, 0.5)), rng.uniform(0.1, 0.22), ((1, 0.9, 0.5), (0.88, 0.96, 1))[row - 1], cam)
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "bake":
        for name in args:
            bake_animal(name)
    elif what == "gold":
        for name in args:
            bake_animal(name, stones=False)
            print(name, "gold", flush=True)
    elif what == "goldbody":  # variants of the SLEEK bodies
        for a in args:
            export_gold_body(a)
    elif what == "stone":  # variant=body
        for a in args:
            export_stone(*a.split("="))
    elif what == "goodstones":  # name pack[:item,item] ...
        export_good_stones(args[0], {a.split(":")[0]: a.split(":")[1].split(",") if ":" in a else ["Good_" + i for i in items_of(a)] for a in args[1:]})
    elif what == "goods":
        for pack in args:
            bake_goods(pack)
    elif what == "goldgoods":  # name pack ...
        export_gold_goods(args[0], args[1:])
    elif what == "goldpack":  # name variant=body ... or name FarmPack_... ...
        export_gold(args[0], [(a.split("=")[0], [a.split("=")[1]] if "=" in a else items_of(a)) for a in args[1:]])
    elif what == "goodsview":
        preview_goods(args[0], args[1], args[2:])
    elif what == "preview":
        preview(args[0], args[1:])
    elif what == "closeup":
        preview(args[0], args[1:], closeup=True)
