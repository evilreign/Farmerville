"""The diamond look: a skin for the ordinary body, so an animal keeps its own shape, face and feathers.

    python3 assets/blender/diamond.py bake Horse_Bay ...              writes assets/Animals/Horse_Diamond.glb
    python3 assets/blender/diamond.py export Horse_Bay ...            the same from the maps already in build/finishes
    python3 assets/blender/diamond.py good FarmPack_Goods:Good_ChickenEgg ...       one item
    python3 assets/blender/diamond.py goods FarmPack_GoodsDiamond1 Good_ChickenEgg ...   puts those items in a pack

The facets don't come from the body's own triangles or its picture. A smooth shell round the whole animal is
divided into even triangles, small on thin parts and large on wide ones, and every texel takes the facet it is
nearest to in space. So nothing can stretch, whatever the mesh or its UVs are like.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finishes as F  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from scipy import ndimage  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components, dijkstra  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

CORNERS, GOOD_CORNERS = 400, 170  # of the facets, over a whole animal or item: about twice as many facets
CUT = [(0.0, (8, 24, 76)), (0.2, (34, 78, 164)), (0.4, (96, 146, 216)), (0.6, (166, 200, 238)), (0.8, (208, 226, 247)), (1.0, (255, 255, 255))]
SHAVED = os.environ.get('SHAVED') != '0'  # without loose tufts and small feathers (SLEEK): each breaks a facet, and hundreds read as clustered marks
F.SLEEK = {**F.SLEEK, "Leaellynasaura": 16}  # its gold keeps the fur, but in diamond that hides the facets
KEPT = {"Griffin": (5, 7, 10, 14)}  # loose pieces of so many faces that stay on: the feathers of its wings, which close the open wing
SMALL = 1.2  # studs: pieces shorter than this go all the same (the Griffin's pointed neck feathers)
FEWER = {"Pteranodon": 330}  # corners: its thin wings would get a crowd of small facets
STRIPED = {"Zebra", "Tiger", "Skunk"}  # known by their stripes: those keep their own edges
TONE, MARKS = 0.56, 0.42
FIRE = ((255, 160, 210), (150, 250, 225), (180, 160, 255), (255, 230, 150))


def shell(obj, corners=CORNERS):
    """Even triangles all round the animal: their corners, and three corners for each."""
    new = obj.copy(); new.data = obj.data.copy(); bpy.context.collection.objects.link(new)
    new.modifiers.clear()
    new.data.transform(obj.matrix_world); new.parent = None; new.matrix_world.identity()
    size = np.ptp(F.corners(new), 0).max()
    mod = new.modifiers.new("Shell", "REMESH"); mod.mode = "VOXEL"; mod.voxel_size = size / 230
    mod = new.modifiers.new("Soft", "SMOOTH"); mod.factor = 0.5; mod.iterations = 6
    tri = new.modifiers.new("Tri", "TRIANGULATE")  # noqa: F841
    me = new.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    normal = np.empty(len(co) * 3, np.float32); me.vertices.foreach_get("normal", normal); normal = normal.reshape(-1, 3)
    tris = np.array([p.vertices[:] for p in me.polygons])
    # How thick the animal is at each point says how large its facets are there.
    tree = BVHTree.FromPolygons([Vector(c) for c in co], tris.tolist())
    thick = np.full(len(co), size * 0.3)
    for i, (c, k) in enumerate(zip(co, normal)):
        hit = tree.ray_cast(Vector(c - k * size * 2e-3), Vector(-k))
        if hit[0] is not None:
            thick[i] = hit[3]
    thick = np.clip(thick, size * 0.055, size * 0.14)
    body = F.corners(obj); _, i = cKDTree(body).query(co, workers=4)
    head = {g.index for g in obj.vertex_groups if g.name in ("Head", "Jaw") or g.name.startswith("Lid")}
    on = np.array([sum(g.weight for g in v.groups if g.group in head) for v in obj.data.vertices]).clip(0, 1)[i]
    skull = body[np.array([any(g.group in head and g.weight > 0.5 for g in v.groups) for v in obj.data.vertices])]
    small = np.median(np.ptp(skull, 0)) * 0.4 if len(skull) else size
    thick = thick * (1 - on) + np.minimum(thick, max(small, size * 0.05)) * on  # the face keeps its features
    # Corners spread evenly for the size wanted at each spot, walking along the skin, then moved to the middle of
    # what they cover until they sit still. Three neighbours make a facet, so none can be long and thin.
    ends = np.concatenate([tris[:, :2], tris[:, 1:], tris[:, [2, 0]]])
    thick = np.exp(evened(np.log(thick), ends, 40))
    long = np.linalg.norm(co[ends[:, 0]] - co[ends[:, 1]], axis=1) / thick[ends].mean(1)
    walk = coo_matrix((long, (ends[:, 0], ends[:, 1])), (len(co), len(co))).tocsr()
    pick = np.random.default_rng(11)
    want = thick ** -2.0; want /= want.sum()
    seeds = pick.choice(len(co), min(corners, len(co) // 8), replace=False, p=want)
    for step in range(14):
        _, _, owner = dijkstra(walk, directed=False, indices=seeds, return_predecessors=True, min_only=True)
        _, label = np.unique(np.where(owner < 0, seeds[0], owner), return_inverse=True)
        load = np.bincount(label, want)
        centre = np.stack([np.bincount(label, want * co[:, k]) for k in range(3)], 1) / load[:, None]
        if step == 13:
            break
        order = np.lexsort((np.linalg.norm(co - centre[label], axis=1), label))
        seeds = order[np.unique(label[order], return_index=True)[1]]
        if step in (3, 6):  # the crowded ones move to where there is too much room
            few, much = np.argsort(load)[:len(load) // 12], np.argsort(-load)[:len(load) // 12]
            for f, g in zip(few, much):
                seeds[f] = pick.choice(np.where(label == g)[0])
            seeds = np.unique(seeds)
    t = label[tris]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    _, one = np.unique(np.sort(t, 1), axis=0, return_index=True)
    order = np.lexsort((np.linalg.norm(co - centre[label], axis=1), label))
    seeds = order[np.unique(label[order], return_index=True)[1]]
    bpy.data.objects.remove(new)
    return co[seeds], t[one]


def evened(x, ends, times):
    """Evens a value out over neighbours on a mesh."""
    for _ in range(times):
        total = np.bincount(ends[:, 0], x[ends[:, 1]], len(x)) + np.bincount(ends[:, 1], x[ends[:, 0]], len(x))
        x = 0.5 * x + 0.5 * total / np.maximum(np.bincount(ends[:, 0], minlength=len(x)) + np.bincount(ends[:, 1], minlength=len(x)), 1)
    return x


def long(co, tris):
    """Which triangles belong to a piece at least SMALL studs long."""
    _, i = np.unique(co.round(4), axis=0, return_inverse=True)
    t = i.ravel()[tris]
    links = np.concatenate([t[:, :2], t[:, 1:]])
    n, part = connected_components(coo_matrix((np.ones(len(links)), (links[:, 0], links[:, 1])), (i.max() + 1,) * 2), directed=False)
    of = part[t]
    lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    np.minimum.at(lo, of, co[tris]); np.maximum.at(hi, of, co[tris])
    return (np.linalg.norm(hi - lo, axis=1) >= SMALL)[of[:, 0]]


def tufts(species):
    """finishes.py's tuft_faces, but for the pieces that this animal keeps."""
    def of(co, tris, most):
        gone = plain_tufts(co, tris, most)
        for k in KEPT.get(species, ()):
            gone &= ~(plain_tufts(co, tris, k) & ~plain_tufts(co, tris, k - 1) & long(co, tris))
        return gone
    return of


plain_tufts = F.tuft_faces


def bake(variant):
    F.clear()
    new, meshes = F.load(os.path.join(F.ANIMALS, variant + ".glb"))
    F.rest(new)
    obj = max(meshes, key=lambda o: len(o.data.vertices))
    species = variant.split("_")[0]
    rgb = F.image_of(obj)
    if SHAVED and F.body_of(variant) in F.SLEEK:
        F.shave(obj, F.SLEEK[F.body_of(variant)])
    if F.body_of(variant) in F.SOFT:
        fixed = {g.index for g in obj.vertex_groups if F.fixed_bone(g.name)}
        free = np.array([1 - min(1, sum(g.weight for g in v.groups if g.group in fixed)) for v in obj.data.vertices])
        soft, _ = F.soften(np.array([v.co[:] for v in obj.data.vertices]), np.array([q.vertices[:] for q in obj.data.polygons]), free)
        obj.data.vertices.foreach_set("co", soft.ravel()); obj.data.update()
    n = 1024
    if rgb.shape[0] != n:
        rgb = ndimage.zoom(rgb, (n / rgb.shape[0], n / rgb.shape[1], 1), order=1)
    geo = p, nn, tt, bb, mask, _, _ = F.raster(obj, n)
    radius, eyes = F.eye_spots(new, species)
    keep = F.near_eyes(p, mask, rgb, eyes, radius, species in F.RIMMED)
    if species == "TreeFrog":  # its eyes are red and black, the green beside them is skin
        keep = keep * (rgb[..., 1] < rgb[..., 0] + 25)
    if species == "Pteranodon":  # its eyes are yellow and black, the red round them is skin
        keep = keep * ((rgb[..., 0] < rgb[..., 1] * 1.45) | (rgb.max(-1) < 45))
    # Only the eye itself: single dark wrinkles beside it would stay behind as a cluster of specks.
    spots, many = ndimage.label(ndimage.binary_dilation(keep > 0.2, iterations=1))
    if many:
        size = ndimage.sum_labels(keep, spots, np.arange(1, many + 1))
        keep = keep * np.isin(spots, 1 + np.where(size > size.max() * 0.08)[0])
    clean = F.plain(rgb, p, mask, keep) if species in F.PLAIN else F.without_spots(rgb, mask, keep) if species in (F.SPOTTED | F.BUMPY) - STRIPED else rgb
    skin(variant, obj, n, rgb, geo, keep, clean, FEWER.get(species, CORNERS))


def skin(name, obj, n, rgb, geo, keep, clean, corners=CORNERS):
    """Works out the maps of one body. `clean` is its painting without what would look like clustered marks."""
    p, nn, tt, bb, mask, _, _ = geo
    paint, _ = F.pattern(clean, mask, keep)
    open_ = F.folds([obj], n)

    co, tris = shell(obj, corners)
    a, b, c = corner = [co[tris[:, i]] for i in range(3)]
    flat = np.cross(b - a, c - a); area = np.linalg.norm(flat, axis=1)
    good = area > area.mean() * 1e-3
    tris, flat, area = tris[good], F.unit(flat[good]), area[good]
    a, b, c = corner = [k[good] for k in corner]
    middle = (a + b + c) / 3
    size = np.ptp(co, 0).max()
    # Worked out at twice the size, so that the edges come out smooth.
    big = F.raster(obj, n * 2)
    wide = big[4]
    at, true = big[0][wide], big[1][wide]
    rng = np.random.default_rng(7)
    sides = []
    for k in range(3):
        s, e = corner[k], corner[(k + 1) % 3]
        out = np.cross(F.unit(e - s), flat); out *= -np.sign(((middle - s) * out).sum(1))[:, None]
        sides.append((s, out, np.abs(((middle - s) * out).sum(1))))
    # The facet of each texel: the nearest one that looks the same way as the skin there.
    some = rng.choice(len(tris), 150000, p=area / area.sum())
    u, v = rng.random((2, len(some), 1)); over = (u + v) > 1; u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    turn = size * 0.05
    cloud = cKDTree(np.c_[a[some] + u * (b - a)[some] + v * (c - a)[some], flat[some] * turn])
    face = np.empty(len(at), np.int64); edge = np.empty((len(at), 3), np.float32)
    for lo in range(0, len(at), 200000):
        q, t = at[lo:lo + 200000], true[lo:lo + 200000]
        _, i = cloud.query(np.c_[q, t * turn], k=10, workers=4)
        f = some[i]
        past = np.stack([((q[:, None] - s[f]) * out[f]).sum(-1) for s, out, _ in sides], -1)
        off = ((q[:, None] - a[f]) * flat[f]).sum(-1)
        cost = np.hypot(past.max(-1).clip(0), off * 0.5) + turn * 0.5 * (1 - (t[:, None] * flat[f]).sum(-1))
        best = cost.argmin(1); row = np.arange(len(q))
        face[lo:lo + 200000] = f[row, best]; edge[lo:lo + 200000] = np.maximum(-past[row, best], 0)
    # Each facet is a low pyramid of three, which gives the kites and stars of a brilliant cut.
    high = np.stack([h for _, _, h in sides], 1)
    part = (edge / high[face]).argmin(1)
    rim = edge.min(1)
    lean = np.stack([F.unit(flat + out * 0.22) for _, out, _ in sides], 1)
    cut = lean[face, part]
    fits = np.clip(((cut * true).sum(1) - 0.45) / 0.3, 0, 1)[:, None]  # on a claw, a lip or a feather's edge the body's own shape wins
    normal = F.unit(cut * fits + true * (1 - fits))

    # The tone follows the animal's own shape first, then its markings, then the cut.
    up = lambda x: np.repeat(np.repeat(F.spread_out(x[..., None], mask)[..., 0], 2, 0), 2, 1)[wide]
    light = F.unit(np.array([0.25, 0.2, 1.0]))
    fold = np.clip((up(open_) - 0.2) / 0.65, 0, 1)
    # Small facets are quieter, so that a face shows its eyes and mouth and not a crowd of little triangles.
    calm = np.clip(np.sqrt(area)[face] / (size * 0.075), 0.45, 1)
    own = rng.uniform(-1, 1, len(tris))[face]
    piece = rng.choice([-1.5, -0.5, 0.0, 0.5, 1.4], (len(tris), 3), p=[0.12, 0.2, 0.28, 0.22, 0.18])[face, part]
    # A marking fills whole pieces of the cut, so its edge follows the facets and no wrinkle or hair shows through.
    of, mark = face * 3 + part, up(paint)
    whole = np.bincount(of, mark, len(tris) * 3) / np.maximum(np.bincount(of, minlength=len(tris) * 3), 1)
    even = 0.15 if name.split('_')[0] in STRIPED else 0.85
    mark = even * whole[of] + (1 - even) * mark
    usual = np.median(mark)  # however dark the animal, its commonest colour gets the same light stone
    apart = np.where(mark < usual, (mark - usual) / max(usual, 0.3), (mark - usual).clip(0, 0.3))
    if name.startswith("Skunk"):  # mostly black: its white stripes are the light stone, or they would not show
        apart = (mark - np.percentile(mark, 92)).clip(-1, 0) * 0.65
    if name in F.STRIPED:  # its stripes are the light stone and its skin the dark one, with a quieter cut, or neither would show
        stripe, black = (up(q) for q in F.striped(rgb, p[..., 2], mask))
        apart = 0.75 * stripe - 0.75 * black
        fits, calm = fits * 0.45, calm * (0.35 + 0.65 * (1 - np.maximum(stripe, black)))
        normal = F.unit(cut * fits + true * (1 - fits))
    tone = TONE + 0.05 * (true @ light) + MARKS * apart + 0.07 * own + 0.17 * piece * fits[:, 0] * calm
    # Light bent inside a stone runs from bright to dark across each piece.
    run = rng.uniform(-1, 1, (len(tris), 3))[face, part]
    deep = (edge / high[face]).min(1) * 3
    slide = ((at - middle[face]) * F.unit(rng.normal(0, 1, (len(tris), 3)))[face]).sum(1) / np.sqrt(area)[face]
    tone += (0.16 * run * (deep - 0.4) + 0.2 * slide.clip(-0.8, 0.8)) * fits[:, 0] * calm
    # Nostrils and the line of the mouth are only painted on some animals: they stay, on the head alone.
    ink = 0
    head = {g.index for g in obj.vertex_groups if g.name in ("Head", "Jaw")}
    if head:
        on = np.array([sum(g.weight for g in v.groups if g.group in head) for v in obj.data.vertices]).clip(0, 1)
        on = on[cKDTree(F.corners(obj)).query(at, workers=4)[1]]
        dark = -ndimage.gaussian_filter(F.pattern(rgb, mask, keep)[1], 1) * mask
        least = max(0.15, np.percentile(up(dark)[on > 0.5], 97))  # more than the wrinkles of the skin
        spots, many = ndimage.label(dark > least)
        # Only long lines and large nostrils. Never specks: clusters of those upset people with trypophobia.
        long = np.array([max(q[0].stop - q[0].start, q[1].stop - q[1].start) for q in ndimage.find_objects(spots)] or [0])
        strokes = np.isin(spots, 1 + np.where(long >= 45)[0])
        ink = up(ndimage.gaussian_filter(strokes.astype(np.float32), 0.8)) * on
    tone = tone * (0.3 + 0.7 * fold) * (1 - 0.75 * ink)
    colour = F.ramp(CUT, np.clip(tone, 0, 1))
    chance = rng.random((len(tris), 3))[face, part]
    for i, tint in enumerate(FIRE):
        hit = (chance > i * 0.012) & (chance < (i + 1) * 0.012)
        hit &= calm > 0.8  # never on a face
        colour[hit] = colour[hit] * 0.55 + np.array(tint) * 0.45 * (0.4 + 0.6 * fold[hit, None])
    line = np.clip(1.5 - rim / (size * 0.0011), 0, 1) * 0.4
    colour += (255 - colour) * (line * fold * fits[:, 0])[:, None]

    def half(x):
        whole = np.zeros((n * 2, n * 2, 3), np.float32); whole[wide] = x
        return F.spread_out(whole, wide).reshape(n, 2, n, 2, 3).mean((1, 3))
    full, turned = half(colour), F.unit(half(normal))
    tangent = np.stack([(turned * tt).sum(-1), (turned * bb).sum(-1), np.maximum((turned * nn).sum(-1), 0.05)], -1)
    F.save(name, "Diamond", rgb, mask, keep, full, F.unit(tangent), np.full((n, n), 0.3, np.float32), np.full((n, n), 0.22, np.float32))
    sides_ = np.stack([np.linalg.norm(corner[(k + 1) % 3] - corner[k], axis=1) for k in range(3)], 1)
    print(name, len(tris), "facets, longest side / shortest:", *np.percentile(sides_.max(1) / sides_.min(1), [50, 95]).round(2), flush=True)


def good(pack, name):
    """One item, on a picture of its own: in the pack its share would be too small for clean facets."""
    F.clear()
    obj = next(o for o in F.load(os.path.join(F.ROOT, "assets", "Goods", pack + ".glb"))[1] if o.name.split("__")[0] == name)
    rgb = F.image_of(obj)
    F.without_beads(obj)
    flags, eyes = F.eye_faces(obj)
    for q, e in zip(obj.data.polygons, flags):
        q.material_index = int(e)  # welding may drop a face, and this stays with the others
    F.weld(obj)
    me = obj.data
    eye = np.array([q.material_index == 1 for q in me.polygons])
    tris = np.array([q.loop_indices[:] for q in me.polygons])
    uv = np.array([d.uv[:] for d in me.uv_layers.active.data])[tris]
    F.unwrap(obj, np.where(eye, 2.5, 1.0))
    n = 512
    geo = F.raster(obj, n); mask, face = geo[4], geo[5][geo[4]]
    # The painting comes over through the old UVs, exactly: a pupil lies too close on its eye to go by nearness.
    a, b, c = (F.corners(obj)[np.array([q.vertices[k] for q in me.polygons])][face] for k in range(3))
    x, y, z = b - a, c - a, geo[0][mask] - a
    xx, xy, yy, zx, zy = ((g * h).sum(1) for g, h in ((x, x), (x, y), (y, y), (z, x), (z, y)))
    under = np.maximum(xx * yy - xy * xy, 1e-18)
    v, w = ((yy * zx - xy * zy) / under).clip(0, 1), ((xx * zy - xy * zx) / under).clip(0, 1)
    spot = uv[face, 0] * (1 - v - w)[:, None] + uv[face, 1] * v[:, None] + uv[face, 2] * w[:, None]
    old = rgb; h = old.shape[0]
    at = [(1 - spot[:, 1]) * h - 0.5, spot[:, 0] * h - 0.5]
    rgb, keep = np.zeros((n, n, 3), np.float32), np.zeros((n, n), np.float32)
    rgb[mask] = np.stack([ndimage.map_coordinates(old[..., k], at, order=1, mode="nearest") for k in range(3)], 1)
    keep[mask] = eye[face]
    clean = F.plain(rgb, geo[0], mask, keep) if name in F.PLAIN else F.without_spots(rgb, mask, keep) if name in F.SPOTTED | F.BUMPY else rgb
    skin(name, obj, n, rgb, geo, keep, clean, GOOD_CORNERS)
    for q in obj.data.polygons:
        q.material_index = 0
    obj.name = obj.data.name = name + "_Diamond"
    obj.parent = None
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(F.OUT, name + "_Diamond.blend"))


def goods(out, names):
    """Writes assets/Goods/<out>.glb from items that good() made."""
    F.clear()
    objs = []
    for name in names:
        with bpy.data.libraries.load(os.path.join(F.OUT, name + "_Diamond.blend")) as (_, dst):
            dst.objects = [name + "_Diamond"]
        o = dst.objects[0]
        bpy.context.collection.objects.link(o)
        m = F.material(name, "Diamond", os.path.join(F.OUT, "jpg")); m.name = name + "_Diamond"
        o.data.materials.clear(); o.data.materials.append(m)
        o.location.x += len(objs) * 6
        o.name = o.data.name = name + "_Diamond__Body"
        objs.append(o)
    bpy.context.scene.name = out
    path = os.path.join(F.ROOT, "assets", "Goods", out + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("exported", path, len(objs), os.path.getsize(path) // 1024, "KB", flush=True)


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "good":
        for a in args:
            good(*a.split(":"))
    elif what == "goods":
        goods(args[0], args[1:])
    else:
        for v in args:
            F.tuft_faces = tufts(v.split("_")[0])
            if what == "bake":
                bake(v)
            F.export_gold_body(v, "Diamond")
