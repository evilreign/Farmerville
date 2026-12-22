"""Farmerville water assets: the farm well, the plastic bucket and the six shop troughs.

Run (Blender 5.x as a Python module):
    python assets/blender/water.py                                   # export, verify, previews
    python assets/blender/water.py --only Trough_Marble --no-preview
Options: --no-export, --no-verify, --no-preview, --fast (small bakes, for iteration)

Same conventions and baked painterly shaders as buildings.py: 1 metre = 1 stud, origin at the
bottom centre, one mesh and one texture per asset (assets/textures/water_<asset>.png).
Troughs run along X and are open on top. The game adds the water surface itself, so it can rise
and fall: the inside of every trough must match `basin` in src/shared/Config/Water.luau, which is
printed as BASINS below.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import buildings as B  # noqa: E402
import small_assets as SA  # noqa: E402

OUT_DIR = os.path.join(SA.ROOT, "Water")


# ---------------------------------------------------------------------------
# Extra paints
# ---------------------------------------------------------------------------

def k_marble(N, c0, c1, vein=(150, 150, 170)):
    base = B.k_solid(N, c0, c1, 0.4)
    warp = N.vnoise(N.obj, 0.7, 4.0, 0.6)
    s = N.math("SINE", N.math("ADD", N.math("MULTIPLY", N.math("ADD", N.x, N.math("ADD", N.y, N.z)), 1.1),
                              N.math("MULTIPLY", warp, 14.0)))
    v = N.maprange(N.math("ABSOLUTE", s), 0.0, 0.16, 0.55, 0.0)
    return N.mix(v, base, srgb(vein))


def k_speckle(N, c0, c1):
    base = B.k_solid(N, c0, c1, 0.5)
    n = N.vnoise(N.obj, 9.0, 2.0)
    return N.mix(N.maprange(n, 0.58, 0.72, 0.0, 0.35), base, srgb((120, 118, 122)))


srgb = SA.srgb
B.KINDS.update(marble=k_marble, speckle=k_speckle)
B.PAINTS.update({
    "plastic_blue": ("solid", dict(c0=(52, 124, 196), c1=(84, 160, 224), scale=0.3)),
    "plastic_dark": ("solid", dict(c0=(38, 96, 164), c1=(58, 122, 190), scale=0.3)),
    "plastic_red": ("solid", dict(c0=(206, 64, 56), c1=(234, 98, 80), scale=0.4)),
    "aluminum": ("solid", dict(c0=(168, 178, 190), c1=(214, 222, 230), scale=0.35)),
    "aluminum_dark": ("solid", dict(c0=(128, 138, 152), c1=(164, 174, 186), scale=0.35)),
    "concrete": ("speckle", dict(c0=(166, 164, 162), c1=(200, 197, 192))),
    "walnut": ("planks", dict(c0=(98, 60, 40), c1=(136, 88, 56), w=0.72, mode="h", gap=(60, 36, 26))),
    "walnut_v": ("planks", dict(c0=(98, 60, 40), c1=(136, 88, 56), w=0.72, mode="v", gap=(60, 36, 26))),
    "gold": ("solid", dict(c0=(214, 158, 52), c1=(255, 218, 118), scale=0.8)),
    "surface": ("solid", dict(c0=(84, 160, 190), c1=(104, 184, 208), scale=0.3)),  # preview only
    "marble": ("marble", dict(c0=(226, 226, 232), c1=(252, 251, 248))),
})


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def rrect(L, W, r, z, n=5):
    """Rounded rectangle ring, L along X and W along Y, at height z."""
    r = min(r, L / 2 - 1e-3, W / 2 - 1e-3)
    out = []
    for cx, cy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            out.append((cx * (L / 2 - r) + r * math.cos(a), cy * (W / 2 - r) + r * math.sin(a), z))
    return out


def shell(k, prof, key, n=5):
    """Open basin from a list of (L, W, corner radius, z): up the outside, over the rim, down inside."""
    k.loft([rrect(L, W, r, z, n) for L, W, r, z in prof], key)


def band(k, L, W, r, z, h, t, key, n=5):
    """Strap hugging a rounded rectangle, sticking out by t."""
    k.loft([rrect(L - 0.1, W - 0.1, r, z, n), rrect(L + 2 * t, W + 2 * t, r + t, z, n),
            rrect(L + 2 * t, W + 2 * t, r + t, z + h, n), rrect(L - 0.1, W - 0.1, r, z + h, n)], key, caps=False)


def trough_plastic(b):
    k = b.k("Body")
    shell(k, [(5.1, 2.2, 0.6, 0.0), (5.3, 2.4, 0.65, 0.12), (5.6, 2.7, 0.7, 1.75), (6.0, 3.1, 0.8, 1.8),
              (6.0, 3.1, 0.8, 2.12), (5.9, 3.0, 0.78, 2.2), (5.45, 2.55, 0.62, 2.2), (5.35, 2.45, 0.6, 2.1),
              (5.1, 2.2, 0.55, 0.3)], "plastic_blue")
    # moulded ribs and carry grips
    for s in (-1, 1):
        for i in range(5):
            x = -2.0 + i
            k.beam((x, s * 1.19, 0.15), (x, s * 1.35, 1.76), 0.26, 0.16, (0, s, 0), "plastic_dark", 0.05)
        k.tube([(s * 2.98, -0.55, 1.95), (s * 3.2, -0.45, 1.9), (s * 3.2, 0.45, 1.9), (s * 2.98, 0.55, 1.95)], 0.09,
               "plastic_dark", sides=6)


def trough_wooden(b):
    k = b.k("Body")
    L, W, z0, z1 = 7.6, 3.0, 0.5, 2.5
    k.box((L - 0.3, W - 0.3, 0.3), (0, 0, z0 + 0.15), "oak", 0.05)
    for s in (-1, 1):
        for i in range(3):                                      # three side planks
            h = (z1 - z0) / 3
            k.box((L, 0.28, h - 0.03), (0, s * (W / 2 - 0.14), z0 + h * (i + 0.5)), "oak", 0.05)
        k.box((0.28, W - 0.5, z1 - z0 - 0.02), (s * (L / 2 - 0.35), 0, (z0 + z1) / 2), "oak_v", 0.05)
        k.box((L + 0.2, 0.42, 0.18), (0, s * (W / 2 - 0.1), z1 + 0.06), "timber", 0.05)   # rim rail
        k.box((0.42, W - 0.6, 0.18), (s * (L / 2 - 0.3), 0, z1 + 0.06), "timber", 0.05)
        for t in (-1, 1):                                        # corner posts double as legs
            k.box((0.42, 0.42, z1 + 0.1), (s * (L / 2 - 0.55), t * (W / 2 + 0.12), (z1 + 0.1) / 2), "timber_v", 0.06)
        k.box((0.4, W - 0.1, 0.34), (s * (L / 2 - 0.55), 0, 0.33), "timber", 0.05)
        for x in (-1.25, 1.25):                                  # iron straps with rivets
            k.box((0.26, 0.08, z1 - z0), (x, s * (W / 2 + 0.03), (z0 + z1) / 2), "metal", 0.02)
            for z in (z0 + 0.3, z1 - 0.35):
                k.cyl(0.07, 0.06, (x, s * (W / 2 + 0.06), z), "metal", sides=6, axis="Y")


def trough_aluminum(b):
    k = b.k("Body")
    L, W, H = 9.7, 4.1, 2.6
    r = W / 2
    prof = [(L - 0.1, W - 0.1, r, 0.0), (L, W, r, 0.12)]
    for i in range(3):                                           # rolled ribs, like a stock tank
        z = 0.5 + i * 0.62
        prof += [(L, W, r, z), (L + 0.2, W + 0.2, r + 0.1, z + 0.12), (L + 0.2, W + 0.2, r + 0.1, z + 0.24), (L, W, r, z + 0.36)]
    prof += [(L, W, r, H - 0.22), (L + 0.3, W + 0.3, r + 0.15, H - 0.17), (L + 0.3, W + 0.3, r + 0.15, H - 0.05),
             (L + 0.2, W + 0.2, r + 0.1, H), (L - 0.2, W - 0.2, r - 0.1, H), (L - 0.28, W - 0.28, r - 0.14, H - 0.15),
             (L - 0.3, W - 0.3, r - 0.15, 0.25)]
    shell(k, prof, "aluminum", n=8)
    for s in (-1, 1):                                            # drop handles
        x = s * (L / 2 + 0.1)
        k.box((0.12, 0.9, 0.34), (x, 0, 2.02), "aluminum_dark", 0.03)
        k.tube([(x + s * 0.06, -0.4, 2.02), (x + s * 0.2, -0.38, 1.7), (x + s * 0.2, 0.38, 1.7), (x + s * 0.06, 0.4, 2.02)],
               0.07, "aluminum_dark", sides=6)
    k.cyl(0.2, 0.3, (2.4, -W / 2 - 0.28, 0.3), "brass", sides=8, axis="Y")               # drain plug


def trough_concrete(b):
    k = b.k("Body")
    shell(k, [(11.5, 4.5, 0.25, 0.35), (11.7, 4.7, 0.3, 0.5), (12.0, 5.0, 0.35, 2.65), (11.85, 4.85, 0.3, 2.8),
              (10.75, 3.75, 0.45, 2.8), (10.6, 3.6, 0.45, 2.65), (10.2, 3.2, 0.5, 0.75)], "concrete")
    for x in (-4.0, 0.0, 4.0):                                   # cast feet
        k.box((1.3, 4.3, 0.42), (x, 0, 0.21), "concrete", 0.08, seg=2)
    for s in (-1, 1):                                            # recessed-panel look: raised frame strips
        for z in (0.78, 2.2):
            k.beam((-5.2, s * (2.39 + 0.07 * z), z), (5.2, s * (2.39 + 0.07 * z), z), 0.2, 0.1, (0, s, 0), "concrete", 0.03)
        for x in (-5.2, -1.75, 1.75, 5.2):
            k.beam((x, s * 2.445, 0.78), (x, s * 2.545, 2.2), 0.2, 0.1, (0, s, 0), "concrete", 0.03)


def trough_gilded(b):
    k = b.k("Body")
    L, W = 12.2, 4.4
    shell(k, [(L - 0.7, W - 0.7, 0.3, 0.75), (L - 0.4, W - 0.4, 0.35, 0.95), (L, W, 0.4, 2.95), (L, W, 0.4, 3.1),
              (L - 0.9, W - 0.9, 0.3, 3.1), (L - 1.2, W - 1.2, 0.3, 1.15)], "walnut")
    # gold rim, belts and base moulding
    k.loft([rrect(L - 1.0, W - 1.0, 0.3, 3.05), rrect(L + 0.35, W + 0.35, 0.5, 3.05), rrect(L + 0.45, W + 0.45, 0.55, 3.2),
            rrect(L + 0.3, W + 0.3, 0.5, 3.36), rrect(L - 0.8, W - 0.8, 0.35, 3.36), rrect(L - 0.95, W - 0.95, 0.3, 3.25)],
           "gold", caps=False)
    band(k, L - 0.42, W - 0.42, 0.35, 0.82, 0.24, 0.1, "gold")
    for s in (-1, 1):
        for x in (-3.6, 0.0, 3.6):                               # upright straps
            k.beam((x, s * (W / 2 - 0.24), 0.95), (x, s * (W / 2 + 0.04), 3.05), 0.34, 0.12, (0, s, 0), "gold", 0.03)
        for x in (-1.8, 1.8):                                    # diamond studs
            k.box((0.62, 0.12, 0.62), (0, 0, 0), "gold", 0.04,
                  M=Matrix.Translation((x, s * (W / 2 - 0.05), 2.0)) @ Matrix.Rotation(math.pi / 4, 4, "Y"))
        for t in (-1, 1):                                        # turned feet and corner caps
            fx, fy = s * (L / 2 - 1.0), t * (W / 2 - 0.75)
            k.lathe([(0.0, 0.0), (0.42, 0.0), (0.55, 0.2), (0.42, 0.42), (0.3, 0.52), (0.5, 0.85), (0.0, 0.85)], 12, "gold",
                    at=(fx, fy, 0))
            k.lathe([(0.0, 0.0), (0.2, 0.0), (0.3, 0.2), (0.2, 0.42), (0.0, 0.5)], 10, "gold",
                    at=(s * (L / 2 - 0.1), t * (W / 2 - 0.1), 3.3))


def trough_marble(b):
    k = b.k("Body")
    L, W = 14.4, 5.4
    for s in (-1, 1):                                            # two carved pedestals
        for dl, dw, z, h in ((3.4, 4.8, 0.0, 0.35), (3.0, 4.4, 0.35, 0.22), (2.6, 4.0, 0.57, 0.5)):
            k.box((dl, dw, h), (s * 4.4, 0, z + h / 2), "marble", 0.08, seg=2)
    shell(k, [(L - 2.2, W - 1.7, 0.7, 0.95), (L - 1.2, W - 0.9, 0.9, 1.15), (L - 0.5, W - 0.4, 1.0, 1.7), (L - 0.3, W - 0.3, 1.0, 3.1),
              (L + 0.3, W + 0.3, 1.1, 3.3), (L + 0.4, W + 0.4, 1.15, 3.5), (L + 0.2, W + 0.2, 1.1, 3.7), (L - 1.0, W - 1.0, 0.8, 3.7),
              (L - 1.2, W - 1.2, 0.75, 3.55), (L - 1.7, W - 1.7, 0.7, 1.5)], "marble", n=6)
    band(k, L - 0.33, W - 0.33, 1.0, 2.86, 0.16, 0.07, "gold", n=6)
    band(k, L - 0.47, W - 0.39, 1.0, 1.72, 0.12, 0.07, "gold", n=6)
    for s in (-1, 1):                                            # fluting between the gold lines, rosette in the middle
        for i in range(-10, 11):
            if abs(i) > 1:
                k.beam((i * 0.56, s * (W / 2 - 0.2), 1.95), (i * 0.56, s * (W / 2 - 0.16), 2.76), 0.26, 0.14, (0, s, 0), "marble", 0.05)
        M = Matrix.Translation((0, s * (W / 2 - 0.2), 2.35)) @ Matrix.Rotation(-s * math.pi / 2, 4, "X")
        k.lathe([(0.0, 0.0), (0.5, 0.0), (0.5, 0.1), (0.36, 0.16), (0.2, 0.12), (0.16, 0.24), (0.0, 0.26)], 14, "gold", M=M)


def bucket_plastic(b):
    k = b.k("Body")
    k.lathe([(0.0, 0.0), (0.5, 0.0), (0.53, 0.05), (0.66, 1.1), (0.74, 1.12), (0.75, 1.2), (0.7, 1.24), (0.62, 1.24),
             (0.6, 1.14), (0.47, 0.1), (0.0, 0.1)], 20, "plastic_red", caps=False)
    for z, r in ((0.82, 0.632), (0.95, 0.648)):
        k.lathe([(r - 0.03, 0.0), (r + 0.04, 0.02), (r + 0.045, 0.06), (r - 0.02, 0.08)], 20, "plastic_red", at=(0, 0, z), closed=True)
    for s in (-1, 1):
        k.box((0.12, 0.24, 0.26), (s * 0.73, 0, 1.03), "plastic_red", 0.03)
    arc = [(0.77 * math.cos(math.pi * i / 12), 0, 1.05 + 0.95 * math.sin(math.pi * i / 12)) for i in range(13)]
    k.tube(arc, 0.032, "metal", sides=6)
    k.cyl(0.085, 0.5, (-0.25, 0, 2.0), "trim_white", sides=8, axis="X")


def k_shaft(N, c0, c1):
    """Stone that fades to black going down, so a shallow well reads as a deep one."""
    stone = B.k_stone(N, c0, c1, mortar=(120, 110, 100))
    return N.mix(N.maprange(N.z, 2.75, 3.4), (0.0, 0.0, 0.0, 1.0), stone)


def k_black(N):
    return N.mix(0.0, (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, 1.0))


B.KINDS.update(shaft=k_shaft, black=k_black)
B.PAINTS.update({"shaft": ("shaft", dict(c0=(130, 116, 98), c1=(168, 152, 128))), "black": ("black", {})})
B.FINISH.update({"shaft": dict(edge_amt=0.0, top=0.0), "black": dict(ao_amt=0.0, edge_amt=0.0, top=0.0)})


def well_farm(b):
    """The hole is a black disc 2.6 studs up: above any ground that rises inside the ring."""
    k = b.k("Body")
    n = 20
    rot = math.pi / n
    # stepped footing, drum and coping
    k.lathe([(1.5, 0.0), (2.34, 0.0), (2.34, 0.5), (2.12, 0.62), (2.08, 2.98), (2.3, 3.06), (2.3, 3.5), (1.5, 3.5), (1.5, 3.3)], n,
            "stone_warm", closed=True, rot=rot)
    k.lathe([(1.5, 3.34), (1.47, 3.34), (1.44, 2.55), (1.5, 2.55)], n, "shaft", closed=True, rot=rot)
    k.lathe([(0.0, 2.5), (1.5, 2.5), (1.5, 2.6), (0.0, 2.6)], n, "black", rot=rot)
    for s in (-1, 1):
        k.box((0.48, 0.48, 5.4), (s * 1.92, 0, 3.3 + 2.7), "timber_v", 0.07)
        k.box((0.66, 0.95, 0.32), (s * 1.92, 0, 3.62), "timber", 0.05)
        for t in (-1, 1):
            k.beam((s * 1.92, t * 0.15, 7.7), (s * 1.92, t * 1.05, 8.55), 0.24, 0.24, (1, 0, 0), "timber", 0.04)
    k.box((4.9, 0.42, 0.42), (0, 0, 8.6), "timber", 0.07)
    # windlass with a wound rope, crank and an empty hook for the player's bucket
    k.cyl(0.25, 3.6, (-1.8, 0, 6.4), "oak", sides=10, axis="X")
    k.cyl(0.4, 1.3, (-0.65, 0, 6.4), "rope", sides=12, axis="X")
    k.tube([(1.9, 0, 6.4), (2.45, 0, 6.4), (2.45, 0, 5.6), (2.75, 0, 5.6)], 0.07, "metal", sides=6)
    k.cyl(0.05, 1.8, (0.2, -0.38, 4.5), "rope", sides=6)
    k.tube([(0.2, -0.38, 4.52), (0.2, -0.38, 4.35), (0.32, -0.38, 4.22), (0.2, -0.38, 4.1), (0.09, -0.38, 4.2)], 0.045, "metal", sides=5)
    # barn-red gable ends under a shingle roof
    for s in (-1, 1):
        k.prism([(-1.35, 8.7), (1.35, 8.7), (0.0, 10.1)], s * 2.15 - 0.09, s * 2.15 + 0.09, "planks_red", axis="X")
    B.roof_gable(b, "Body", "shingle", "X", 1.45, -2.6, 2.6, 8.65, 1.55, 0.45, 3, thick=0.2, barge="trim_cream", kit_wood="Body")


# name: (builder, texture size)
ASSETS = {
    "Trough_Plastic": (trough_plastic, 512),
    "Trough_Wooden": (trough_wooden, 1024),
    "Trough_Aluminum": (trough_aluminum, 512),
    "Trough_Concrete": (trough_concrete, 1024),
    "Trough_Gilded": (trough_gilded, 1024),
    "Trough_Marble": (trough_marble, 1024),
    "Bucket_Plastic": (bucket_plastic, 512),
    "Well_Farm": (well_farm, 1024),
}
TROUGHS = [n for n in ASSETS if n.startswith("Trough_")]


def build(name):
    fn, size = ASSETS[name]
    SA.clear_scene()
    b = B.Building(name)
    fn(b)
    o = b.kits["Body"].to_object("Body")
    lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
    o.data.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    B.bake_object(o, "water_" + name.lower(), 256 if B.FAST else size, [o])
    return SA.export_asset(name, [o], OUT_DIR)


def place(name, x, y, yaw=0.0, z=0.0, scale=1.0, water=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, name + ".glb"))
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(scale, 4)
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
    if water:                                                    # preview of the surface the game adds
        L, W, r, h = water
        k = B.Kit("Water")
        k.loft([rrect(L, W, r, h - 0.05, 8), rrect(L, W, r, h, 8)], "surface")
        k.to_object("Water").matrix_world = M  # plain colour, as in the game


# (length, width, corner radius, height) of a full trough's surface; keep in step with Water.luau
BASINS = {
    "Trough_Plastic": (5.3, 2.4, 0.55, 1.85),
    "Trough_Wooden": (6.7, 2.5, 0.05, 2.15),
    "Trough_Aluminum": (9.4, 3.8, 1.9, 2.25),
    "Trough_Concrete": (10.5, 3.5, 0.45, 2.45),
    "Trough_Gilded": (11.2, 3.4, 0.3, 2.9),
    "Trough_Marble": (13.1, 4.1, 0.7, 3.3),
}


def previews(which=("troughs", "well")):
    if "troughs" in which:
        preview_troughs()
    if "well" in which:
        preview_well()


def preview_troughs():
    SA.clear_scene()
    SA.setup_preview_scene((1500, 750), 16)
    bpy.context.scene.render.threads = 4
    spots = [(-10.5, 0), (-1.5, 0), (9.0, 0), (-14.5, 9.5), (0.5, 9.5), (16.5, 9.5)]
    for n, (x, y) in zip(TROUGHS, spots):
        place(n, x, y, water=BASINS[n])
    B.figure(-17.0, 0)
    SA.render(os.path.join(SA.PREV, "troughs_lineup.png"), (1.0, -32, 17), (1.0, 5.0, 0.6), 30)


def preview_well():
    SA.clear_scene()
    SA.setup_preview_scene((1200, 700), 16)
    bpy.context.scene.render.threads = 4
    place("Well_Farm", -2.5, 0, yaw=0.35)
    place("Bucket_Plastic", 3.0, -3.0, yaw=0.4, scale=1.0)
    B.figure(4.6, 0.5)
    SA.render(os.path.join(SA.PREV, "well_bucket.png"), (3.5, -19, 12.0), (1.2, 0, 4.6), 30)


def main():
    args = sys.argv[1:]
    names = list(ASSETS)
    if "--only" in args:
        names = args[args.index("--only") + 1].split(",")
    if "--no-export" not in args:
        for n in names:
            print("exported", build(n))
    if "--no-verify" not in args:
        B.OUT_DIR = OUT_DIR
        B.verify(names)
    if "--no-preview" not in args:
        previews([w for w in ("troughs", "well") if any(w.rstrip("s") in n.lower() or (w == "well" and "Bucket" in n) for n in names)])


if __name__ == "__main__":
    main()
