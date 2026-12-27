"""The four of Diana's crates that have no pack of decorations of their own yet: Rustic, Leisure, Whimsy and Grand Festival.

    python assets/blender/crates.py            # bake, export, check, preview
    python assets/blender/crates.py --draft    # a small quick bake into /tmp/decor_draft

Writes assets/Decor/FarmPack_Crates.glb and assets/textures/crates.png. The box itself is decor_pack.crate; here are the colours,
the sign on the front and what lies on the lid of each: 0.39 high at most, only the crown stands taller.
"""
import math

import bpy  # noqa: F401  (bpy first, or mathutils isn't found)
from mathutils import Matrix, Vector

import decor_pack as D
from decor_pack import TAU, ball, blades, circle, leaf, rect, rounded, sheet, slab, sol


def planks(c0, c1, gap, v="v", w=9.0, grain=0.9):
    return ("planks", dict(c0=c0, c1=c1, w=w, mode=v, gap=gap, grain=grain))


D.B.PAINTS.update({
    # Rustic: barn red with cream corners
    "cr_barn_w": planks((176, 62, 46), (208, 88, 64), (96, 36, 32), "h"),
    "cr_cream_v": planks((222, 200, 164), (246, 230, 200), (160, 134, 104), "v"), "cr_cream_t": planks((222, 200, 164), (246, 230, 200), (160, 134, 104), "y"),
    "cr_straw": sol((240, 186, 70), (255, 216, 112), 1.4), "cr_straw_d": sol((214, 154, 54), (240, 186, 82), 1.4), "cr_straw_bed": sol((226, 170, 66), (250, 204, 100), 2.0),
    "cr_wheat": sol((244, 176, 50), (255, 208, 92), 1.4), "cr_apple": sol((206, 34, 38), (240, 74, 56), 1.0), "cr_apple_g": sol((142, 184, 62), (186, 214, 92), 1.0),
    "cr_dusk": sol((250, 206, 138), (255, 230, 178), 0.9), "cr_field": sol((222, 160, 62), (246, 196, 96), 0.9), "cr_field2": sol((196, 130, 52), (224, 162, 74), 0.9),
    "cr_wheel": sol((112, 70, 46), (148, 98, 64), 0.9),
    # Leisure: coral and white
    "cr_coral_w": planks((232, 118, 96), (250, 148, 122), (166, 74, 64), "h"),
    "cr_white_v": planks((236, 232, 222), (255, 252, 246), (190, 180, 168), "v"), "cr_white_t": planks((236, 232, 222), (255, 252, 246), (190, 180, 168), "y"),
    "cr_check_a": sol((222, 60, 58), (244, 92, 82), 1.2), "cr_check_b": sol((244, 164, 156), (252, 190, 180), 1.2), "cr_check_c": sol((250, 242, 230), (255, 252, 244), 1.2),
    "cr_ray": sol((255, 176, 64), (255, 206, 104), 0.9), "cr_sea": sol((78, 172, 196), (120, 208, 218), 0.9), "cr_sand": sol((244, 218, 168), (255, 238, 200), 0.9),
    "cr_melon": sol((236, 62, 76), (252, 104, 104), 1.0), "cr_melon_w": sol((226, 240, 200), (244, 252, 224), 1.0), "cr_melon_g": sol((52, 138, 72), (88, 170, 92), 1.0),
    "cr_hat": sol((232, 194, 126), (252, 222, 162), 1.2), "cr_ribbon": sol((60, 142, 190), (102, 180, 218), 1.0),
    # Whimsy: violet and teal, by night
    "cr_violet_w": planks((132, 88, 196), (166, 122, 224), (82, 52, 132), "h"),
    "cr_teal_v": planks((66, 158, 162), (104, 194, 190), (40, 104, 112), "v"), "cr_teal_t": planks((66, 158, 162), (104, 194, 190), (40, 104, 112), "y"),
    "cr_night": sol((58, 44, 118), (92, 70, 160), 0.9), "cr_night2": sol((96, 66, 162), (134, 98, 200), 0.9), "cr_moon": sol((255, 232, 158), (255, 246, 208), 0.9), "cr_star": sol((255, 206, 82), (255, 232, 140), 0.9),
    "cr_cap_r": sol((224, 44, 72), (250, 88, 104), 1.0), "cr_cap_p": sol((150, 80, 212), (190, 126, 240), 1.0), "cr_cap_t": sol((48, 170, 178), (102, 212, 206), 1.0), "cr_stalk": sol((250, 236, 214), (255, 250, 238), 1.0),
    "cr_moss": sol((66, 150, 108), (106, 190, 134), 1.4), "cr_moss_l": sol((112, 198, 132), (166, 228, 152), 1.2),
    # Grand Festival: royal red and gold
    "cr_royal_w": planks((142, 24, 48), (180, 40, 64), (78, 12, 32), "h"),
    "cr_gold_v": planks((226, 162, 48), (255, 208, 98), (170, 106, 32), "v", grain=0.4), "cr_gold_t": planks((226, 162, 48), (255, 208, 98), (170, 106, 32), "y", grain=0.4),
    "cr_gilt": sol((238, 176, 60), (255, 218, 118), 0.8), "cr_velvet": sol((158, 18, 50), (202, 44, 76), 0.8), "cr_velvet_b": sol((44, 62, 160), (76, 100, 204), 0.9), "cr_velvet_l": sol((78, 104, 206), (116, 146, 236), 0.9),
    "cr_gem_g": sol((34, 158, 98), (88, 206, 140), 0.5), "cr_gem_b": sol((48, 114, 220), (106, 166, 250), 0.5), "cr_gem_r": sol((214, 30, 62), (250, 84, 104), 0.5), "cr_pearl": sol((246, 238, 226), (255, 252, 246), 0.6),
})
for _k in ("cr_straw_bed", "cr_moss", "cr_straw", "cr_straw_d", "cr_wheat"):   # not black under what lies on them
    D.B.FINISH[_k] = dict(ao_dist=0.25, ao_amt=0.4, edge_amt=0.0, top=0.0)
UP = Vector((0, 0, 1))


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def RZ(a):
    return Matrix.Rotation(a, 4, "Z")


def ground(f, inner=0.965):
    """The part of the round sign under the line y = f(x)."""
    xs = [x for x in [-inner + 2 * inner * i / 60 for i in range(61)] if f(x) > -math.sqrt(max(inner ** 2 - x * x, 0)) + 0.01]
    low = [(x, -math.sqrt(max(inner ** 2 - x * x, 0))) for x in xs[::3] + xs[-1:]]
    return D.tidy(low + [(x, min(f(x), math.sqrt(max(inner ** 2 - x * x, 0)))) for x in (xs[::3] + xs[-1:])[::-1]], 1e-3)


def star(cx, cy, r, inner=0.45, n=5, turn=math.pi / 2):
    return [(cx + (r if i % 2 == 0 else r * inner) * math.cos(turn + math.pi * i / n), cy + (r if i % 2 == 0 else r * inner) * math.sin(turn + math.pi * i / n)) for i in range(2 * n)]


def ring(plate, cx, cy, r0, r1, z, key, n=16):
    """A flat ring, in two halves."""
    for h in (0, 1):
        t = [math.pi * (h + i / n) for i in range(n + 1)]
        plate([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)) for a in t] + [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)) for a in t[::-1]], z, key)


# ---------------------------------------------------------------------------
# Rustic
# ---------------------------------------------------------------------------
def rustic_sign(plate, disc, below):
    """A wagon wheel standing in a wheat field at dusk."""
    plate(disc, 0.045, "cr_dusk", 0.045)
    plate(circle(-0.56, 0.42, 0.2, 18), 0.058, "sign_sun")
    plate(ground(lambda x: 0.02 + 0.1 * math.sin(2.4 * x + 1.2)), 0.07, "cr_field")
    ring(plate, 0.06, -0.02, 0.5, 0.64, 0.125, "cr_wheel")
    for i in range(4):
        a = math.pi * i / 4 + 0.2
        c, s = math.cos(a), math.sin(a)
        plate([(0.06 + 0.54 * c * q - s * w, -0.02 + 0.54 * s * q + c * w) for q, w in ((-1, -0.045), (1, -0.045), (1, 0.045), (-1, 0.045))], 0.105 + 0.002 * i, "cr_wheel")
    plate(circle(0.06, -0.02, 0.17, 16), 0.14, "cr_wheel")
    plate(circle(0.06, -0.02, 0.085, 12), 0.155, "brass_l")
    plate(ground(lambda x: -0.58 + 0.05 * math.sin(3.4 * x + 0.6)), 0.16, "cr_field2")


def rustic_top(lid, z, rng):
    """Loose straw with a sheaf of wheat, a horseshoe and apples."""
    f = z + 0.3
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), f, "cr_straw_bed")
    for _ in range(170):
        a, l = rng.uniform(0, TAU), rng.uniform(0.3, 0.62)
        x, y = rng.uniform(-1.38, 1.38), rng.uniform(-1.38, 1.38)
        h = f + rng.uniform(0.02, 0.12)
        dx, dy = l / 2 * math.cos(a), l / 2 * math.sin(a)
        lid.tube([(x - dx, y - dy, h), (x, y, h + rng.uniform(0.02, 0.07)), (x + dx, y + dy, h - 0.02)], 0.024, rng.choice(("cr_straw", "cr_straw", "cr_straw_d")), 3)
    # the sheaf, across the lid
    M = T(-0.1, 0.42, f + 0.17) @ RZ(math.radians(14))
    for i in range(24):
        a, r = TAU * i * 0.381966, 0.2 * math.sqrt((i + 0.5) / 24)
        cy, cz = r * math.cos(a), r * math.sin(a) * 0.62
        end = Vector((1.02 + 0.16 * math.sin(i * 2.3), cy * 2.5, max(cz * 1.7, -0.1)))
        lid.tube([M @ Vector((-1.25 + 0.1 * math.sin(i * 1.7), cy * 1.9, max(cz * 1.3, -0.11))), M @ Vector((-0.15, cy * 0.72, cz * 0.8)), M @ end], 0.028, "cr_straw" if i % 3 else "cr_straw_d", 4)
        n = (M.to_3x3() @ (end - Vector((-0.15, cy * 0.72, cz * 0.8)))).normalized()
        for q in range(3):                                        # an ear: grains in pairs
            for s in (-1, 1):
                side = n.cross(UP).normalized()
                ball(lid, (M @ end) + n * (0.075 * q) + side * s * 0.036, 0.06 - 0.007 * q, "cr_wheat", 5, 3, 1.0)
    lid.lathe([(0.17, -0.09), (0.2, -0.05), (0.2, 0.05), (0.17, 0.09)], 14, "rope", M=M @ T(-0.15, 0, 0) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Diagonal((0.72, 1.0, 1.0, 1.0)), caps=False)
    # a horseshoe
    H = T(0.72, -0.85, f + 0.15) @ RZ(math.radians(-24)) @ Matrix.Rotation(math.radians(7), 4, "X")
    shoe = [(0.45 * math.sin(math.radians(a)) * (1.0 if abs(a) < 100 else 0.93), 0.52 * math.cos(math.radians(a))) for a in range(-148, 149, 12)]
    for r, key, up in ((0.1, "crate_iron", 0.0),):
        lid.tube([H @ Vector((x, y, up)) for x, y in shoe], r, key, 8)
    for i in (4, 7, 17, 20):
        x, y = shoe[i]
        lid.lathe([(0.035, 0.0), (0.025, 0.02), (0.0, 0.025)], 6, "brass_l", M=H @ T(x, y, 0.09), caps=False)
    for x, y, key, a in ((-0.95, -0.7, "cr_apple", 0.4), (-0.5, -1.02, "cr_apple_g", 2.0), (-1.15, -1.18, "cr_apple", 4.2)):
        lid.lathe([(0.0, -0.02), (0.1, -0.05), (0.2, 0.06), (0.225, 0.17), (0.19, 0.265), (0.1, 0.3), (0.03, 0.27), (0.0, 0.255)], 16, key, at=(x, y, f + 0.03), caps=False)
        lid.tube([(x, y, f + 0.27), (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), f + 0.36)], 0.017, "trunk_d", 5)
        leaf(lid, Vector((x, y, f + 0.33)), UP, Vector((math.cos(a), math.sin(a), 0)), 0.2, 0.11, "lf_b", 0.05)


def crate_rustic(s, rng):
    D.crate(s, rng, rustic_sign, rustic_top, wood=("cr_barn_w", "cr_cream_v", "cr_cream_t"))


# ---------------------------------------------------------------------------
# Leisure
# ---------------------------------------------------------------------------
def leisure_sign(plate, disc, below):
    """The sun going down over the water, behind a parasol on the sand."""
    plate(disc, 0.045, "sign_sky", 0.045)
    cx, cy = 0.12, 0.2
    for i in range(12):
        a = TAU * i / 12 + 0.13
        plate([(cx + 0.46 * math.cos(a - 0.14), cy + 0.46 * math.sin(a - 0.14)), (cx + 0.7 * math.cos(a), cy + 0.7 * math.sin(a)), (cx + 0.46 * math.cos(a + 0.14), cy + 0.46 * math.sin(a + 0.14))], 0.06, "cr_ray")
    plate(circle(cx, cy, 0.41, 24), 0.075, "sign_sun")
    plate(ground(lambda x: -0.2 + 0.03 * math.sin(9 * x)), 0.09, "cr_sea")
    plate(ground(lambda x: -0.5 + 0.08 * math.sin(2.2 * x + 0.9)), 0.105, "cr_sand")
    M = Matrix.Translation((-0.36, -0.12, 0)) @ RZ(0.28)          # the parasol
    def at(x, y):
        v = M @ Vector((x, y, 0))
        return (v.x, v.y)
    plate([at(-0.022, -0.5), at(0.022, -0.5), at(0.022, 0.4), at(-0.022, 0.4)], 0.12, "cr_white_v")
    n = 5
    rim = [(-0.46 + 0.92 * i / n, 0.1) for i in range(n + 1)]
    def dome(x):
        return 0.1 + 0.36 * math.sqrt(max(1 - (x / 0.46) ** 2, 0))
    for i in range(n):
        x0, x1 = rim[i][0], rim[i + 1][0]
        top = [(x1 + (x0 - x1) * q / 5) for q in range(6)]
        plate([at(x0, 0.1), at((x0 + x1) / 2, 0.055), at(x1, 0.1)] + [at(x, dome(x)) for x in top if dome(x) > 0.105], 0.14 + 0.002 * (i % 2), ("cr_check_a", "cr_check_c")[i % 2])


def leisure_top(lid, z, rng):
    """A gingham blanket with a straw hat, watermelon and a daisy or two."""
    f = z + 0.3
    n = 8
    w = 3.24 / n
    for i in range(n):
        for j in range(n):
            a, b = i % 2, j % 2
            key = "cr_check_a" if a and b else "cr_check_c" if not a and not b else "cr_check_b"
            x, y = -1.62 + w * i, -1.62 + w * j
            lid.box((w + 0.004, w + 0.004, 0.06), (x + w / 2, y + w / 2, f + 0.03 + 0.012 * math.sin(i * 1.1) * math.cos(j * 0.9)), key, 0.0)
    # the hat
    H = T(0.45, 0.42, f + 0.05) @ Matrix.Rotation(math.radians(4), 4, "Y")
    lid.lathe([(0.0, 0.0), (0.96, 0.03), (1.0, 0.06), (0.97, 0.08), (0.62, 0.06), (0.5, 0.07), (0.49, 0.2), (0.44, 0.29), (0.3, 0.325), (0.0, 0.33)], 36, "cr_hat", M=H, caps=False)
    for r in (0.66, 0.78, 0.9):                                   # the weave
        lid.tube([H @ Vector((r * math.cos(TAU * i / 40), r * math.sin(TAU * i / 40), 0.062 + 0.02 * (r - 0.62))) for i in range(40)], 0.018, "cr_hat", 4, closed=True)
    lid.lathe([(0.502, 0.075), (0.516, 0.08), (0.512, 0.17), (0.496, 0.175)], 36, "cr_ribbon", M=H, caps=False)
    for a, l in ((-0.6, 0.42), (-0.95, 0.36)):
        p, d = H @ Vector((0.5 * math.cos(-0.8), 0.5 * math.sin(-0.8), 0.12)), Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0)) * 0.07
        D.fin(lid, [p - side, p + side, p + d * l + side + UP * -0.03, p + d * l * 0.86 + UP * -0.03, p + d * l - side + UP * -0.03], "cr_ribbon", 0.03)
    ball(lid, H @ Vector((0.52 * math.cos(-0.8), 0.52 * math.sin(-0.8), 0.13)), 0.075, "cr_ribbon", 10, 6)
    # slices of melon, lying on the blanket
    for x, y, a in ((-0.95, -0.62, 0.35), (-0.3, -1.12, -0.5)):
        M = T(x, y, f + 0.06) @ RZ(a)
        def wedge(r, z0, z1, key):
            slab(lid, [tuple((M @ Vector((r * math.cos(t), r * math.sin(t) - 0.2, 0)))[:2]) for t in [math.pi * i / 16 for i in range(17)]], z0, z1, key, 0.012)
        wedge(0.62, f + 0.06, f + 0.19, "cr_melon_g")
        wedge(0.565, f + 0.07, f + 0.2, "cr_melon_w")
        wedge(0.52, f + 0.08, f + 0.212, "cr_melon")
        for t, r in ((0.55, 0.36), (1.1, 0.24), (1.57, 0.38), (2.1, 0.22), (2.6, 0.35)):
            c = M @ Vector((r * math.cos(t), r * math.sin(t) - 0.2, 0))
            ball(lid, (c.x, c.y, f + 0.212), 0.03, "bead", 6, 4, 0.6)
    for x, y, r, key in ((-1.2, 1.15, 0.27, "daisy"), (-0.72, 1.32, 0.2, "daisy"), (1.25, -1.1, 0.25, "daisy")):
        for q in range(2):
            leaf(lid, Vector((x, y, f + 0.08)), UP, Vector((math.cos(q * 2.4 + x), math.sin(q * 2.4 + x), 0)), 0.34, 0.15, "lf_b", 0.12)
        D.bloom(lid, (x, y, f + 0.15), (0.05, -0.1, 1), r, key, "lily_heart", 9, 0.15)


def crate_leisure(s, rng):
    D.crate(s, rng, leisure_sign, leisure_top, wood=("cr_coral_w", "cr_white_v", "cr_white_t"))


# ---------------------------------------------------------------------------
# Whimsy
# ---------------------------------------------------------------------------
def whimsy_sign(plate, disc, below):
    """A moon and a shooting star over the hills at night."""
    plate(disc, 0.045, "cr_night", 0.045)
    c, r = (-0.26, 0.18), 0.5                                     # a crescent
    a0 = 0.95
    out = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t)) for t in [a0 + (TAU - 2 * a0) * i / 26 for i in range(27)]]
    hx = c[0] + r * math.cos(a0) + 0.12
    hr = math.hypot(out[0][0] - hx, out[0][1] - c[1])
    b0 = math.atan2(out[0][1] - c[1], out[0][0] - hx)
    inn = [(hx + hr * math.cos(t), c[1] + hr * math.sin(t)) for t in [b0 + (TAU - 2 * b0) * i / 22 for i in range(23)]]
    plate(D.tidy(out + inn[1:-1][::-1], 1e-3), 0.08, "cr_moon")
    for q, w in ((-0.09, 0.035), (0.0, 0.05), (0.09, 0.035)):      # the star and its tail
        plate([(0.42 - q * 0.7, 0.42 + q), (0.05 - q * 0.7 - 0.2, 0.66 + q + 0.1), (0.42 - q * 0.7 + w * 0.7, 0.42 + q + w)][::-1], 0.07, "cr_night2")
    plate(star(0.44, 0.36, 0.27), 0.1, "cr_star")
    for x, y, r in ((0.12, -0.12, 0.09), (0.66, -0.08, 0.08), (-0.04, 0.78, 0.08)):
        plate(star(x, y, r, 0.35, 4), 0.075, "cr_moon")
    plate(ground(lambda x: -0.42 + 0.14 * math.sin(2.6 * x + 0.4)), 0.11, "cr_night2")
    plate(ground(lambda x: -0.62 + 0.1 * math.sin(2.8 * x - 1.6)), 0.125, "cr_moss")


def toadstool(k, x, y, f, h, r, key, turn=0.0):
    k.lathe([(r * 0.42, 0.0), (r * 0.3, h * 0.35), (r * 0.26, h * 0.7), (r * 0.3, h * 0.8)], 12, "cr_stalk", at=(x, y, f), caps=False)
    k.lathe([(0.0, h * 0.66), (r * 0.82, h * 0.6), (r, h * 0.62), (r * 0.97, h * 0.74), (r * 0.72, h * 0.92), (r * 0.36, h), (0.0, h * 1.02)], 20, key, at=(x, y, f), caps=False)
    for i, (a, q, d) in enumerate(((0.4, 0.62, 0.17), (2.3, 0.55, 0.2), (4.3, 0.66, 0.16))):
        a += turn
        top = h * (0.95 if q < 0.6 else 0.9)
        ball(k, (x + r * q * math.cos(a), y + r * q * math.sin(a), f + top - 0.01), r * d, "cr_stalk", 9, 5, 0.42)


def whimsy_top(lid, z, rng):
    """Toadstools and fallen stars on moss."""
    f = z + 0.3
    sheet(lid, rect(-1.63, -1.63, 1.63, 1.63), f, "cr_moss")
    for _ in range(95):
        x, y = rng.uniform(-1.45, 1.45), rng.uniform(-1.45, 1.45)
        blades(lid, rng, x, y, f, rng.choice(("cr_moss_l", "cr_moss", "turf_l")), 5, 0.17, f + 0.24)
    toadstool(lid, -0.62, 0.5, f, 0.39, 0.62, "cr_cap_r", 0.2)
    toadstool(lid, 0.72, 0.82, f, 0.33, 0.46, "cr_cap_p", 1.1)
    toadstool(lid, 0.98, -0.12, f, 0.27, 0.34, "cr_cap_t", 2.0)
    toadstool(lid, -1.18, -0.42, f, 0.27, 0.34, "cr_cap_t", 0.7)
    toadstool(lid, -0.62, -1.16, f, 0.31, 0.4, "cr_cap_p", 2.9)
    for x, y, r, a in ((0.24, -0.62, 0.42, 0.3), (1.1, -1.08, 0.3, 1.0), (0.12, 1.3, 0.24, 0.7)):      # stars, puffed up in the middle
        P = star(x, y, r, 0.5, 5, a)
        lay = [lid.bm.verts.new((px, py, f + 0.12)) for px, py in P]
        low = [lid.bm.verts.new((px, py, f + 0.02)) for px, py in P]
        top = lid.bm.verts.new((x, y, f + 0.12 + r * 0.5))
        for i in range(10):
            lid.bm.faces.new((lay[i], lay[(i + 1) % 10], top)).material_index = lid.mi("cr_star" if i % 2 else "cr_moon")
            lid.bm.faces.new((low[i], low[(i + 1) % 10], lay[(i + 1) % 10], lay[i])).material_index = lid.mi("cr_star")


def crate_whimsy(s, rng):
    D.crate(s, rng, whimsy_sign, whimsy_top, wood=("cr_violet_w", "cr_teal_v", "cr_teal_t"))


# ---------------------------------------------------------------------------
# Grand Festival
# ---------------------------------------------------------------------------
def grand_sign(plate, disc, below):
    """A crown before rays of light, on royal blue."""
    plate(disc, 0.045, "cr_velvet_b", 0.045)
    for i in range(12):
        a = TAU * i / 12 + TAU / 24
        plate([(0.1 * math.cos(a - 0.5), 0.1 * math.sin(a - 0.5)), (0.95 * math.cos(a - 0.13), 0.95 * math.sin(a - 0.13)), (0.95 * math.cos(a + 0.13), 0.95 * math.sin(a + 0.13)), (0.1 * math.cos(a + 0.5), 0.1 * math.sin(a + 0.5))], 0.06, "cr_velvet_l")
    base, tips = -0.34, ((-0.66, 0.3), (-0.34, 0.42), (0, 0.6), (0.34, 0.42), (0.66, 0.3))
    for i, (x, y) in enumerate(tips):                             # one point of the crown after the other
        w = 0.21
        lean = x * 0.72
        plate([(lean - w, base), (lean + w, base), (x + 0.04, y), (x - 0.04, y)], 0.1 + 0.004 * (i % 2), "cr_gilt")
        plate(circle(x, y + 0.05, 0.085, 14), 0.135, ("cr_gem_r", "cr_pearl", "cr_gem_b", "cr_pearl", "cr_gem_r")[i])
    plate(rounded([(-0.7, -0.56), (0.7, -0.56), (0.7, -0.3), (-0.7, -0.3)], 0.05), 0.13, "cr_gilt")
    for x, key in ((-0.46, "cr_gem_g"), (0.0, "cr_gem_r"), (0.46, "cr_gem_g")):
        plate([(x - 0.12, -0.43), (x, -0.52), (x + 0.12, -0.43), (x, -0.34)], 0.155, key)


def grand_top(lid, z, rng):
    """A crown on a buttoned velvet cushion, with gold coins in the corners."""
    f = z + 0.3
    n, half = 26, 1.6
    def high(x, y):                                               # pillowed squares with a button at their corners
        u, v = x / 0.8, y / 0.8
        edge = min(1.0, (half - max(abs(x), abs(y))) / 0.28)
        return f - 0.02 + (0.06 + 0.075 * (abs(math.sin(math.pi * u)) * abs(math.sin(math.pi * v))) ** 0.55) * max(edge, 0.0) ** 0.5
    V = [[lid.bm.verts.new((-half + 2 * half * i / n, -half + 2 * half * j / n, high(-half + 2 * half * i / n, -half + 2 * half * j / n))) for j in range(n + 1)] for i in range(n + 1)]
    for i in range(n):
        for j in range(n):
            face = lid.bm.faces.new((V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]))
            face.material_index, face.smooth = lid.mi("cr_velvet"), True
    for x in (-0.8, 0.0, 0.8):
        for y in (-0.8, 0.0, 0.8):
            if abs(x) + abs(y) > 1:
                ball(lid, (x, y, f + 0.06), 0.065, "cr_gilt", 10, 5, 0.7)
    # the crown
    b, R = f + 0.1, 0.9
    lid.lathe([(R - 0.05, 0.0), (R + 0.05, 0.0), (R + 0.06, 0.03), (R + 0.03, 0.05), (R + 0.03, 0.09), (R + 0.06, 0.11), (R + 0.04, 0.13), (R - 0.05, 0.13)], 40, "cr_gilt", at=(0, 0, b), closed=True)
    for i in range(8):
        a = TAU * i / 8 + math.pi / 8
        tall = 0.62 if i % 2 == 0 else 0.46
        def p(da, r, h):
            return (r * math.cos(a + da), r * math.sin(a + da), b + h)
        for r0, r1, flip in ((R + 0.03, R + 0.12, False), (R - 0.03, R + 0.05, True)):
            pts = [p(-0.39, r0, 0.1), p(0.0, r0, 0.1), p(0.39, r0, 0.1), p(0.2, (r0 + r1) / 2, 0.24), p(0.045, r1, tall), p(-0.045, r1, tall), p(-0.2, (r0 + r1) / 2, 0.24)]
            vs = [lid.bm.verts.new(q) for q in (pts[::-1] if flip else pts)]
            lid.bm.faces.new(vs).material_index = lid.mi("cr_gilt")
        c = p(0, R + 0.085, tall + 0.03)
        ball(lid, c, 0.075, "cr_pearl" if i % 2 else "cr_gem_r", 8, 6)
        g = p(0, R + 0.055, 0.07)
        ball(lid, g, 0.065, ("cr_gem_b", "cr_gem_g")[i % 2], 8, 5)
    ball(lid, (0, 0, f + 0.12), 0.74, "cr_velvet", 22, 10, 0.5)
    # coins
    for cx, cy in ((-1.2, -1.15), (1.22, -1.18), (1.18, 1.2), (-1.18, 1.22)):
        for q in range(5):
            a = q * 2.4 + cx
            r = 0.0 if q == 4 else 0.17
            M = T(cx + r * math.cos(a), cy + r * math.sin(a), f + 0.1 + (0.06 if q == 4 else 0.012 * q)) @ Matrix.Rotation(rng.uniform(-0.2, 0.2), 4, "X") @ Matrix.Rotation(rng.uniform(-0.2, 0.2), 4, "Y")
            lid.lathe([(0.0, 0.0), (0.17, 0.0), (0.18, 0.015), (0.18, 0.04), (0.165, 0.052), (0.13, 0.052), (0.125, 0.04), (0.0, 0.042)], 18, "cr_gilt", M=M, caps=False)


def crate_grand(s, rng):
    D.crate(s, rng, grand_sign, grand_top, wood=("cr_royal_w", "cr_gold_v", "cr_gold_t"), iron="cr_gilt")


CRATES = {f.__name__: f for f in (crate_rustic, crate_leisure, crate_whimsy, crate_grand)}
JOINTS = {"CrateBody": (0, 0, 0), "CrateLid": (0, 1.9, 3.3)}
PACK = D.Pack("Crates", {"crates": CRATES}, {n: (4.1, 4.1, 4.5 if n == "crate_grand" else 4) for n in CRATES}, JOINTS, {"CrateGlow": (255, 222, 140)}, hang={"CrateLid": "CrateBody", "CrateGlow": "CrateBody"}, more=1.6)


def previews(pack):
    D.scene((1800, 900))
    pack.load({n: (-8.1 + 5.4 * i, 0, math.radians(-24)) for i, n in enumerate(("crate_rustic", "crate_leisure", "crate_whimsy", "crate_grand"))})
    D.shot("crates", (0, -27, 13), (0, 0, 1.8), 45)


if __name__ == "__main__":
    PACK.main(previews)
