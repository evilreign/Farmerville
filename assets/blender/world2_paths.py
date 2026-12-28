"""The worn paths of World 2: one mesh for each zone and one for the hub, exported as assets/World2/W2Pack_Paths.glb.

    python assets/blender/world2_paths.py             # writes the pack and assets/textures/w2_path_*.png

Roblox paints its terrain in blocks of 4 studs, so a path of terrain has stepped edges. These follow World2Layout.trailX,
get wider and narrower, and dip under the floor at both edges, where the texture has faded to the colour of that floor.
Everything is flat dirt with two wheel ruts, or big flat slabs in the Golden City: no small stones, holes or spots (docs/WORLD2.md).

Where the floor changes, inside a zone or from one zone to the next, BLENDS lays a sheet of ground from wall to wall that fades from one floor to the other, and
the path fades with it: terrain can only switch from one colour to the next.

A zone's floor changed? Change FLOORS, run this again and import the pack.
In the game (World/World2/init.luau) W2_Path_<zone> lies with its middle halfway down the zone, SINK studs into the floor.
"""
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import small_assets as SA  # noqa: E402
import trees as T  # noqa: E402

LENGTH, TOP = 400, -46                                       # as in World2Layout
HALF = 6.2                                                   # half the usual width; the rails of zone 1 begin 7.5 from the middle
TILE = 80                                                    # studs of path on one texture; LENGTH is a whole number of these
SINK = 0.5                                                   # PATH_SINK in World/World2/init.luau
REACH = 32                                                   # half the width of every zone's mesh, so its middle is x = 0
STEP = 2.5
W, H = 512, 2048

# Colours of Atmosphere.luau, and the dirt that is trodden into each: (floor, middle of the path, ruts)
LOOKS = {
    "asphalt": ((158, 128, 100), (190, 160, 122), (148, 118, 90)),
    "leafygrass": ((128, 192, 72), (184, 158, 108), (146, 120, 82)),
    "limestone": ((92, 134, 134), (142, 164, 150), (104, 134, 128)),
    "ice": ((208, 230, 242), (234, 242, 248), (184, 208, 226)),
    "pavement": ((176, 146, 116), (206, 178, 142), (162, 130, 102)),
    "slabs": ((176, 146, 116), (236, 214, 176), (214, 176, 128)),   # paving on Pavement: (floor, palest slab, darkest slab)
}
# What each zone's path runs through: (from this many studs in, floor)
FLOORS = {1: [(0, "asphalt")], 2: [(0, "asphalt")], 3: [(0, "asphalt"), (22, "asphalt_leafygrass"), (102, "leafygrass"), (320, "leafygrass_limestone_a")],
          4: [(0, "leafygrass_limestone_b"), (80, "limestone")], 5: [(0, "limestone"), (320, "limestone_ice_a")],
          6: [(0, "limestone_ice_b"), (80, "ice"), (320, "ice_pavement_a")], 7: [(0, "ice_pavement_b"), (80, "pavement")], 8: [(0, "pavement")], 9: [(0, "pavement"), (58, "slabs")]}
# zone: {path in FLOORS: (from this many studs in, to, floor before, floor after, where the whole fade begins and ends)}. TILE long, so
# that one texture fits the piece of path in it. A fade through a gate has a half (_a, _b) in each of the two zones.
BLENDS = {
    3: {"asphalt_leafygrass": (22, 102, "asphalt", "leafygrass", 22, 102), "leafygrass_limestone_a": (320, 400, "leafygrass", "limestone", 320, 480)},
    4: {"leafygrass_limestone_b": (0, 80, "leafygrass", "limestone", -80, 80)},
    5: {"limestone_ice_a": (320, 400, "limestone", "ice", 320, 480)},
    6: {"limestone_ice_b": (0, 80, "limestone", "ice", -80, 80), "ice_pavement_a": (320, 400, "ice", "pavement", 320, 480)},
    7: {"ice_pavement_b": (0, 80, "ice", "pavement", -80, 80)},
}
GROUND_W, GROUND_H, GROUND_HALF = 2048, 1024, 80             # the sheet's texture, and half its width: its sides end inside the walls
ENDS = {9: 318}                                              # studs in, where a path stops short: the city square begins
PIECE = 100                                                  # studs in one part, so the far ones can be drawn simply
# Across the path: (place, -1 to 1; height over the floor)
SHAPE = ((-1.0, -0.42), (-0.9, 0.05), (-0.72, 0.16), (-0.54, 0.17), (-0.42, 0.07), (-0.3, 0.18), (0, 0.22),
         (0.3, 0.18), (0.42, 0.07), (0.54, 0.17), (0.72, 0.16), (0.9, 0.05), (1.0, -0.42))
FLAT = tuple((s, min(h, 0.05) if abs(s) > 0.8 else 0.14) for s, h in SHAPE)   # paving has no ruts
RUTS = 0.54                                                  # the ruts and their edges lie within this


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def trail(z):
    if z > TOP:
        return 0.0
    calm = min(float(smooth(15, 130, abs(z - TOP + LENGTH * i))) for i in range(9))
    return -math.sin((TOP - z) / 95) * 20 * calm


def wander(seed):
    """A smooth line that wanders between about -1 and 1."""
    rng = np.random.default_rng(seed)
    waves = [(a, 2 * math.pi / length, rng.uniform(0, 7)) for a, length in ((0.5, 71), (0.32, 37), (0.2, 17), (0.1, 9))]
    return lambda t: sum(a * math.sin(k * t + p) for a, k, p in waves)


def noise(rng, along, across, size=(H, W)):
    """Soft noise that repeats, with features of about this many pixels along and across the path; -1 to 1 or so."""
    f = np.fft.rfft2(rng.standard_normal(size))
    fy, fx = np.fft.fftfreq(size[0])[:, None], np.fft.rfftfreq(size[1])[None]
    n = np.fft.irfft2(f * np.exp(-((fy * along) ** 2 + (fx * across) ** 2) * 6), size)
    return n / (2.2 * n.std())


def paint_slabs(rng, floor, pale, dark):
    """Few, big, flat slabs with soft thin joints, laid in rows across the path."""
    rows = 15
    across = np.linspace(-1, 1, W)[None] * HALF              # studs
    along = np.arange(H)[:, None] * TILE / H
    wave = noise(rng, 200, 120) * 0.12
    c = np.empty((H, W, 3))
    edge = np.full((H, W), 9.0)                              # studs to the nearest joint
    outside = np.zeros((H, W))
    ends = np.arange(rows + 1) * TILE / rows
    ends[1:-1] += rng.uniform(-0.5, 0.5, rows - 1)
    last = 0.5
    for i in range(rows):
        a, b = ends[i], ends[i + 1]
        here = (along + wave >= a) & (along + wave < b)
        if i in (0, rows - 1):                               # the texture repeats: the wave may carry a joint over its end
            here |= (along + wave < 0) if i == 0 else (along + wave >= TILE)
        cut = rng.uniform(0.8, 2.4) * (-1 if last > 0 else 1)   # joints never line up from row to row
        last = cut
        lo, hi = -HALF * rng.uniform(0.84, 0.92), HALF * rng.uniform(0.84, 0.92)
        for x0, x1 in ((lo, cut), (cut, hi)):
            inside = here & (across + wave >= x0) & (across + wave < x1)
            c[inside] = pale + (dark - pale) * rng.uniform(0.0, 0.75)
        away = np.minimum.reduce([np.abs(along + wave - a), np.abs(along + wave - b), np.abs(across + wave - cut) + 0 * along, np.abs(across + wave - lo) + 0 * along, np.abs(across + wave - hi) + 0 * along])
        edge = np.where(here, away, edge)
        outside = np.where(here & ((across + wave < lo) | (across + wave >= hi)), 1.0, outside)
    stone = 1 - outside
    c = np.where(outside[..., None] > 0, floor, c)
    worn = noise(rng, 90, 60) * 0.022
    for size, amount in (((70, 90), 0.025), ((30, 44), 0.016)):
        n = noise(rng, *size)
        worn = worn + (smooth(0.28, 0.4, n) - smooth(0.28, 0.4, -n)) * amount
    c = c * (1 + worn * stone)[..., None]
    rim = (1 - smooth(0.12, 0.34, edge)) * stone
    c += (np.minimum(pale * 1.05, 255) - c) * (rim * 0.4)[..., None]   # a worn, paler rim
    joint = 1 - smooth(0.05, 0.13, edge)
    c += ((floor * 0.86) - c) * (joint * 0.75 * stone)[..., None]
    return c


def turned(blend, t, drift=0.0):
    """How far the floor has turned into the next, 0 to 1, t studs in. Nothing drifts at the two ends of the fade."""
    a, b = blend[4:]
    u = np.clip((t - a - 8) / (b - a - 16), 0, 1)
    return smooth(0, 1, u + drift * 4 * u * (1 - u))


def paint_ground(zone, name):
    """The sheet of ground: long soft tongues of one floor reaching into the other, calmer beside the path."""
    a, b, before, after, start, stop = BLENDS[zone][name]
    whole = GROUND_H * (stop - start) // (b - a)             # both halves are cut from one picture, so they fit
    size, px = (whole, GROUND_W), GROUND_W / (2 * GROUND_HALF)
    rng = np.random.default_rng(sum(map(ord, before + after)) if stop - start > b - a else zone)
    t = start + (np.arange(whole)[:, None] + 0.5) / whole * (stop - start)
    x = (np.arange(GROUND_W)[None] + 0.5) / px - GROUND_HALF
    path = np.array([trail(TOP - LENGTH * (zone - 1) - v) for v in t[:, 0]])[:, None]
    away = smooth(HALF, HALF + 14, np.abs(x - path))
    drift = (noise(rng, 34 * px, 20 * px, size) * 0.2 + noise(rng, 15 * px, 6 * px, size) * 0.09) * away
    k = turned(BLENDS[zone][name], t, drift)[..., None]
    c = np.array(LOOKS[before][0], float) * (1 - k) + np.array(LOOKS[after][0], float) * k
    tone = noise(rng, 22 * px, 18 * px, size) * 0.03
    for along, across, amount in ((12, 7, 0.03), (6, 3, 0.02)):
        n = noise(rng, along * px, across * px, size)
        tone = tone + (smooth(0.2, 0.5, n) - smooth(0.2, 0.5, -n)) * amount
    c = c * (1 + tone * (0.3 + 0.7 * away))[..., None]
    first = GROUND_H * (a - start) // (b - a)
    return save("ground%d" % zone if name == "asphalt_leafygrass" else "ground_" + name, c[first:first + GROUND_H])


def paint_blend(name):
    """A path that fades from one floor's look to the next, as the ground beside it does."""
    blend = next(b[name] for b in BLENDS.values() if name in b)
    a, _, before, after = blend[:4]
    t = (np.arange(H)[:, None] + 0.5) * TILE / H
    t = np.where(t < a % TILE, t + TILE, t) + a // TILE * TILE
    k = turned(blend, t)[..., None]
    return save(name, colours(before) * (1 - k) + colours(after) * k)


def paint(name):
    return save(name, colours(name)) if name in LOOKS else paint_blend(name)


def colours(name):
    floor, dirt, rut = (np.array(c, float) for c in LOOKS[name])
    rng = np.random.default_rng(sum(map(ord, name)))
    s = np.linspace(-1, 1, W)[None]
    side, soft, ragged = noise(rng, 190, 70), noise(rng, 60, 40), noise(rng, 34, 9)
    away = np.abs(s) + side * 0.1 + soft * 0.05
    trodden = 0.45 * (1 - smooth(0.66, 0.95, away)) + 0.55 * (1 - smooth(0.66, 0.73, away + ragged * 0.035))
    inside = 1 - smooth(0.86, 0.97, np.abs(s))               # the rim is the floor's own colour
    trodden = trodden * inside
    c = floor + (dirt - floor) * trodden[..., None]
    drift = noise(rng, 520, 4000) * 0.03
    for middle in (-0.42, 0.42):
        d = np.abs(s - middle - drift) + ragged * 0.006
        deep = (1 - smooth(0.055, 0.085, d)) * 0.55 + (1 - smooth(0.02, 0.05, d + soft * 0.012)) * 0.35
        lip = smooth(0.085, 0.1, d) * (1 - smooth(0.115, 0.15, d + ragged * 0.012)) * 0.45
        for amount, color in ((deep, rut), (lip, np.minimum(dirt * 1.1, 255))):
            c += (color - c) * np.clip(amount * trodden, 0, 1)[..., None]
    # Brush strokes along the path, with clear edges.
    tone = noise(rng, 260, 110) * 0.03
    for along, across, amount in ((130, 40, 0.045), (60, 16, 0.04), (26, 9, 0.022)):
        n = noise(rng, along, across)
        tone = tone + (smooth(0.28, 0.4, n) - smooth(0.28, 0.4, -n)) * amount
    if name == "slabs":
        rng = np.random.default_rng(9)
        c, tone, inside = paint_slabs(rng, floor, dirt, rut), 0 * tone, inside
    return c * (1 + tone * (0.3 + 0.7 * inside))[..., None]


def save(name, c):
    h, w = c.shape[:2]
    c = np.clip(c, 0, 255).astype(np.uint8)
    path = os.path.join(SA.TEX, "w2_path_%s.png" % name)
    img = bpy.data.images.new("w2_path_" + name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = c / 255.0
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)
    return SA.tex_material("w2_path_" + name, path, rough=0.95)


def strip(name, stations, half, middle, mat, corners=(), shape=SHAPE):
    """A piece of path. stations: studs along; half(t) -> left, right half width; middle(t) -> x. Ahead (+Y) is into the zone."""
    n = len(shape)
    verts, uvs, faces = [], [], []
    for t in stations:
        left, right = half(t)
        x0, x1, dt = middle(t), middle(t + 0.5), 0.5
        lean = math.hypot(x1 - x0, dt)
        nx, ny = dt / lean, -(x1 - x0) / lean                # straight across the path
        for s, h in shape:
            d = abs(s) * HALF                                # the ruts keep their distance; what is wider is trodden ground
            if abs(s) > RUTS:
                d = RUTS * HALF + (abs(s) - RUTS) / (1 - RUTS) * ((left if s < 0 else right) - RUTS * HALF)
            d = math.copysign(min(d, left if s < 0 else right), s)
            verts.append((x0 + nx * d, t + ny * d, h + SINK))
            uvs.append(((s + 1) / 2, t / TILE))
    for i in range(len(stations) - 1):
        for j in range(n - 1):
            a = i * n + j
            faces.append((a, a + 1, a + n + 1, a + n))
    for x, y in corners:                                     # out of sight under the floor: they only set the size of the mesh
        a = len(verts)
        e = -math.copysign(0.4, x)
        verts += [(x, y, 0.0), (x + e, y, 0.0), (x + e, y + 0.4, 0.0)] if y <= 0 else [(x, y, 0.0), (x + e, y, 0.0), (x + e, y - 0.4, 0.0)]
        uvs += [(0, 0)] * 3
        faces.append((a, a + 1, a + 2))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        layer.data[loop.index].uv = uvs[loop.vertex_index]
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.materials.append(mat)
    # Lit like the floor beside it, with just a hint of its own shape: no dark line where it dips, no seam between pieces.
    normals = []
    for v in me.vertices:
        up = v.normal if v.index % n not in (0, n - 1) else None
        q = (0.0, 0.0, 1.0) if up is None else (up.x * 0.35, 0.0, 1.0)
        size = math.sqrt(sum(c * c for c in q))
        normals.append(tuple(c / size for c in q))
    me.normals_split_custom_set_from_vertices(normals)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def ground(zone, name, number, mat):
    """A sheet of BLENDS[zone]. It lies just over the floor and lower still under the path's edges, and dips into the floor where the fade ends."""
    a, b, _, _, start, stop = BLENDS[zone][name]
    top = TOP - LENGTH * (zone - 1)
    across = (-80, -62, -46, -32, -22, -14, -10, -5, 0, 5, 10, 14, 22, 32, 46, 62, 80)
    first, last = wander(200 + zone), wander(300 + zone)
    rows = [(t, None, 0.1) for t in range(a + 8, b - 7, 4)]
    # Ice is uneven, so there the ends go deeper. In a gate two sheets meet edge to edge.
    deep = -0.35 if name == "asphalt_leafygrass" else -SINK
    rows = ([(a, 0, deep), (a, 2.5, 0.08)] if a == start else [(a, None, 0.1), (a + 4, None, 0.1)]) + rows
    rows += [(b, -2.5, 0.08), (b, 0, deep)] if b == stop else [(b - 4, None, 0.1), (b, None, 0.1)]
    n = len(across)
    verts, faces = [], []
    for t, inset, h in rows:
        for off in across:
            y = t
            if inset is not None:                            # a wavy end, where the sheet is the floor's own colour
                y += inset + (1.5 + 1.5 * first(off)) * (t == a) - (1.5 + 1.5 * last(off)) * (t == b)
            x = off + trail(top - y) * (1 - float(smooth(14, 80, abs(off))))
            verts.append((x, y, SINK + (min(h, 0.03) if abs(off) <= 10 else h)))
    for i in range(len(rows) - 1):
        for j in range(n - 1):
            q = i * n + j
            faces.append((q, q + 1, q + n + 1, q + n))
    me = bpy.data.meshes.new("W2_Path_%d__Ground%s" % (zone, number))
    me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        x, y, _ = verts[loop.vertex_index]
        layer.data[loop.index].uv = ((x + GROUND_HALF) / (2 * GROUND_HALF), min(max((y - a) / (b - a), 0.001), 0.999))
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.materials.append(mat)
    me.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(verts))   # lit like the flat floor
    o = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def zone_path(zone, mats):
    top = TOP - LENGTH * (zone - 1)
    left, right = wander(zone * 2), wander(zone * 2 + 1)

    def half(t):
        free = float(smooth(4, 30, min(t, LENGTH - t)))      # every path is the same width where two meet
        return HALF + 1.1 * left(t) * free, HALF + 1.1 * right(t) * free
    end = ENDS.get(zone, LENGTH)
    changes = [at for at, _ in FLOORS[zone]]
    cuts = sorted({*(c for c in range(0, end, PIECE) if all(c == at or abs(c - at) > 10 for at in changes)), end, *changes})
    parts = []
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        floor = [f for at, f in FLOORS[zone] if at <= a][-1]
        steps = max(1, round((b - a) / STEP))
        corners = ((-REACH, 0), (REACH, 0), (-REACH, LENGTH), (REACH, LENGTH)) if i == 0 else ()
        parts.append(strip("W2_Path_%d__Path%d" % (zone, i + 1), [a + (b - a) * k / steps for k in range(steps + 1)], half, lambda t: trail(top - t), mats[floor], corners, FLAT if floor == "slabs" else SHAPE))
    for i, name in enumerate(BLENDS.get(zone, {})):
        parts.append(ground(zone, name, i + 1 if i else "", paint_ground(zone, name)))
    return parts


def hub_path(mats):
    """From the portal (36 studs behind the hub's middle), wide around the arrival, to the first gate. Its middle is 5 studs north of the hub's."""
    left, right = wander(101), wander(102)
    y0, y1 = -36.0, 46.0

    def half(t):
        yard = 11.5 * math.cos(math.pi / 2 * min(abs(t) / 27, 1)) ** 2
        end = math.sqrt(max(0.0, 1 - max(0.0, (y0 + 9 - t) / 9) ** 2))
        free = float(smooth(4, 30, y1 - t))
        return tuple(max(0.05, (HALF + yard + (0.9 + yard * 0.09) * w(t) * free) * end) for w in (left, right))
    steps = round((y1 - y0) / 2)
    corners = ((-REACH, y0), (REACH, y0), (-REACH, y1), (REACH, y1))
    return [strip("W2_Path_Hub__Path1", [y0 + (y1 - y0) * k / steps for k in range(steps + 1)], half, lambda t: 0.0, mats[FLOORS[1][0][1]], corners)]


def main():
    T.clear_scene()
    mats = {name: paint(name) for name in sorted({f for fs in FLOORS.values() for _, f in fs})}
    models = {"W2_Path_%d" % z: zone_path(z, mats) for z in FLOORS}
    models["W2_Path_Hub"] = hub_path(mats)
    for i, name in enumerate(sorted(models)):
        for o in models[name]:
            o.location.x = i * (GROUND_HALF * 2 + 6)
            o.select_set(True)
        print(name, len(models[name]), "parts", sum(SA.tri_count(o) for o in models[name]), "tris")
    bpy.context.scene.name = "W2Pack_Paths"
    out = os.path.join(SA.ROOT, "World2", "W2Pack_Paths.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO", export_animations=False)
    print("PACK Paths: %.1f MB" % (os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
