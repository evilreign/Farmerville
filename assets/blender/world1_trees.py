"""World 1's own trees, low plants and flowers (the meshes in W1Pack_Trees).

They share w1_foliage.png, w1_bark.png and w1_flowers.png (world1_textures.py). Where the farm
world's trees are bursts of big pointed leaves, these are built from smooth, rounded clouds of small leaves,
hanging curtains, tiers and pads, so each kind has a silhouette of its own.

Every function returns {"Trunk": MeshBuilder, "Leaves": MeshBuilder} (or "Petals"), ready for world1_packs.py.
"""
import math
import random

from mathutils import Matrix, Vector

import trees as T
import world1_textures as WT

UP = Vector((0, 0, 1))
V = lambda *a: Vector(a)


class Plant:
    def __init__(self, seed, art=WT):
        self.art = art                                       # the sheets it is painted from: world1_textures or the jungle's
        self.rng = random.Random(seed)
        self.trunk, self.leaves = T.MeshBuilder(), T.MeshBuilder()
        self.puffs = []

    # -- wood ---------------------------------------------------------------
    def limb(self, pts, radii, bark="brown", sides=8, flare=0.0, smooth=3):
        """A smooth tapering limb through pts; flare widens its foot."""
        pts = [Vector(p) for p in pts]
        P, R = [], []
        n = len(pts)
        for i in range(n - 1):
            a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
            for k in range(smooth):
                t = k / smooth
                P.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                R.append(radii[i] + (radii[i + 1] - radii[i]) * t)
        P.append(pts[-1])
        R.append(radii[-1])
        if flare:
            z0 = P[0].z
            R = [r * (1 + flare * max(0, 1 - (p.z - z0) / (radii[0] * 3.2)) ** 2) for p, r in zip(P, R)]
        f0 = len(self.trunk.faces)
        T.add_tube(self.trunk, P, R, sides, v_scale=9.0)
        # fold the tube's u range into this bark's column
        col = self.art.BARKS[bark]
        us = [u[0] for f in self.trunk.uvs[f0:] for u in f]
        top = max(us) or 1
        for f in range(f0, len(self.trunk.uvs)):
            self.trunk.uvs[f] = [((col + 0.03 + 0.94 * u / top) / 4, v) for u, v in self.trunk.uvs[f]]

    def roots(self, r, n, length, bark="brown", z=1.6):
        a0 = self.rng.uniform(0, 6)
        for i in range(n):
            a = a0 + i * math.tau / n + self.rng.uniform(-0.25, 0.25)
            d = V(math.cos(a), math.sin(a), 0)
            L = length * self.rng.uniform(0.8, 1.15)
            self.limb([d * r * 0.3 + UP * z * 1.5, d * (r * 1.05) + UP * z * 0.6, d * (r + L * 0.5) + UP * 0.25, d * (r + L) - UP * 0.25],
                      [r * 0.42, r * 0.38, r * 0.26, r * 0.1], bark, 6, smooth=2)

    # -- leaves -------------------------------------------------------------
    def quad(self, p, uv, n, double=True):
        """p, uv: 4 corners (counter-clockwise from the front); n: one normal or four."""
        ns = n if isinstance(n, (list, tuple)) else [n] * 4
        m = self.leaves
        m.face([m.v(q) for q in p], uv, ns)
        if double:
            fn = (p[1] - p[0]).cross(p[3] - p[0])
            fn = fn.normalized() if fn.length > 1e-9 else UP
            m.face([m.v(q - fn * 0.016) for q in reversed(p)], list(reversed(uv)), list(reversed(ns)))

    def card(self, c, m, size, cell, canopy, spin=None, double=False, cup=0.17):
        """A leaf-cluster card at c facing m; split across the middle and cupped so it hugs the canopy."""
        rng = self.rng
        up = UP - m * UP.dot(m)
        if up.length < 0.25:
            a = rng.uniform(0, 6.28)
            up = V(math.cos(a), math.sin(a), 0)
            up -= m * up.dot(m)
        up.normalize()
        up = Matrix.Rotation(rng.uniform(-0.6, 0.6) if spin is None else spin, 3, m) @ up
        right = up.cross(m).normalized()
        u0, v0, u1, v1 = self.art.rect(cell)
        if rng.random() < 0.5:
            u0, u1 = u1, u0
        h = size / 2
        P = lambda x, y: c + right * x * h + up * y * h - m * (abs(x) * cup * size)
        U = lambda x, y: (u0 + (x + 1) / 2 * (u1 - u0), v0 + (y + 1) / 2 * (v1 - v0))
        for x0, x1 in ((-1, 0), (0, 1)):
            q = [(x0, -1), (x1, -1), (x1, 1), (x0, 1)]
            pts = [P(*k) for k in q]
            self.quad(pts, [U(*k) for k in q], [canopy.normal(p) for p in pts], double)

    def puff(self, c, r, size=5.0, density=1.0, cells=("puff_l", "puff_m", "puff_d"), sub=2, zmin=-0.75, inner=0.86, rim=0.35):
        """Queues one leafy ball; bake_puffs() builds them all once every ball is known."""
        r = Vector(r) if not isinstance(r, (int, float)) else V(r, r, r * 0.86)
        self.puffs.append(dict(e=T.Canopy(Vector(c), r), size=size, density=density, cells=cells, sub=sub, zmin=zmin, inner=inner, rim=rim))

    def bake_puffs(self, crown=None):
        import bmesh
        rng = self.rng
        if not self.puffs:
            return
        ps = [p["e"] for p in self.puffs]
        lo = min(e.c.z - e.r.z for e in ps)
        hi = max(e.c.z + e.r.z for e in ps)
        cx = sum((e.c * e.r.x for e in ps), V(0, 0, 0)) / sum(e.r.x for e in ps)
        R = max((V(e.c.x - cx.x, e.c.y - cx.y, 0).length + e.r.x) for e in ps)
        whole = T.Canopy(V(cx.x, cx.y, (lo + hi) / 2), V(R, R, max((hi - lo) / 2, 1)))
        lc = T.LobedCanopy(whole, ps)

        def tone(p, e, cells):
            z = 0.62 * e.zn(p) + 0.38 * whole.zn(p) + rng.uniform(-0.16, 0.16)
            return cells[0] if z > 0.22 else cells[1] if z > -0.38 else cells[2]
        for q in self.puffs:
            e = q["e"]
            # the solid ball under the cards
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=q["sub"], radius=1.0)
            ph = rng.uniform(0, 6)
            for v in bm.verts:
                d = v.co
                k = q["inner"] * (1 + 0.05 * math.sin(d.x * 5 + ph) * math.sin(d.y * 5 - ph) + 0.03 * math.sin(d.z * 7 + ph))
                v.co = e.c + V(d.x * e.r.x, d.y * e.r.y, d.z * e.r.z) * k
            for f in bm.faces:
                mid = f.calc_center_median()
                if any(o is not e and o.ndist(mid) < 0.74 for o in ps):
                    continue
                u0, v0, u1, v1 = self.art.rect(tone(mid, e, q["cells"]))
                uc, vc, s = (u0 + u1) / 2 + rng.uniform(-0.03, 0.03), (v0 + v1) / 2 + rng.uniform(-0.03, 0.03), (u1 - u0) * 0.24
                a = rng.uniform(0, 6.28)
                uv = [(uc + math.cos(a + 2.094 * i) * s, vc + math.sin(a + 2.094 * i) * s) for i in range(3)]
                self.leaves.face([self.leaves.v(v.co) for v in f.verts], uv, [lc.normal(v.co) for v in f.verts])
            bm.free()
            area = 4.2 * (e.r.x * e.r.y + e.r.y * e.r.z + e.r.x * e.r.z)
            n = max(8, int(area / (q["size"] ** 2) * 3.6 * q["density"]))
            for i in range(n):
                z = 1 - 2 * (i + 0.5) / n
                if z < q["zmin"]:
                    continue
                a = i * 2.39996 + rng.uniform(-0.35, 0.35)
                h = math.sqrt(1 - z * z)
                d = V(h * math.cos(a), h * math.sin(a), z)
                p = e.c + V(d.x * e.r.x, d.y * e.r.y, d.z * e.r.z) * rng.uniform(0.9, 1.0)
                if any(o is not e and o.ndist(p) < 0.84 for o in ps):
                    continue
                m = (e.normal(p) - UP * 0.25)
                t = m.orthogonal().normalized()
                t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m.normalized()) @ t
                m = (m.normalized() + t * rng.uniform(0.0, q["rim"])).normalized()
                self.card(p, m, q["size"] * rng.uniform(0.74, 1.0), tone(p, e, q["cells"]), lc, double=True)
        self.canopy = lc

    def ribbon(self, pts, width, cell, side, normal=None, fold=0.0, taper=(1, 1), segs_uv=None, flip=False):
        """A bending strip with one cell of the sheet along it. pts[0] is the TOP of the cell (flip: the bottom)."""
        u0, v0, u1, v1 = self.art.rect(cell, 0.004)
        if self.rng.random() < 0.5:
            u0, u1 = u1, u0
        n = len(pts) - 1
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            va, vb = (v1 + (v0 - v1) * t0, v1 + (v0 - v1) * t1) if not flip else (v0 + (v1 - v0) * t0, v0 + (v1 - v0) * t1)
            w0, w1 = width * (taper[0] + (taper[1] - taper[0]) * t0) / 2, width * (taper[0] + (taper[1] - taper[0]) * t1) / 2
            s0 = side[i] if isinstance(side, list) else side
            s1 = side[i + 1] if isinstance(side, list) else side
            halves = ((-1, 0), (0, 1)) if fold else ((-1, 1),)
            for a, b in halves:
                f = lambda x: -UP * abs(x) * fold * width
                p = [pts[i + 1] + s1 * w1 * a + f(a), pts[i + 1] + s1 * w1 * b + f(b), pts[i] + s0 * w0 * b + f(b), pts[i] + s0 * w0 * a + f(a)]
                U = lambda x: u0 + (x + 1) / 2 * (u1 - u0)
                uv = [(U(a), vb), (U(b), vb), (U(b), va), (U(a), va)]
                nr = [normal(q) for q in p] if normal else UP
                self.quad(p, uv, nr)

    def out(self):
        self.trunk.clamp_ground(0.0)
        self.leaves.clamp_ground(0.0)
        return {k: m for k, m in (("Trunk", self.trunk), ("Leaves", self.leaves)) if m.faces}


# ---------------------------------------------------------------------------
# Zone 1: round, friendly trees
# ---------------------------------------------------------------------------

def clover_a():
    p = Plant(1)
    p.limb([(0, 0, -0.3), (0.3, 0, 4), (-0.2, 0.2, 8.5), (0, 0, 13)], [1.35, 1.1, 1.0, 0.7], flare=0.7)
    for a in (0.3, 2.3, 4.4):
        p.limb([(0, 0, 8), (math.cos(a) * 3, math.sin(a) * 3, 11), (math.cos(a) * 6, math.sin(a) * 6, 14)], [0.6, 0.45, 0.25], sides=6)
    p.puff((0, 0, 17.6), (8.4, 8.4, 8.0))
    for i in range(6):
        a = i * math.tau / 6 + 0.2
        p.puff((math.cos(a) * 6.2, math.sin(a) * 6.2, 14.6 + (i % 2) * 1.8), 4.9 + (i % 3) * 0.3)
    p.puff((1.8, -1.0, 22.4), 4.4)
    p.bake_puffs()
    return p.out()


def clover_b():
    """Three stacked clouds on a leaning trunk."""
    p = Plant(2)
    p.limb([(0, 0, -0.3), (0.9, 0.2, 6), (-0.6, 0, 13), (0.4, 0, 20), (0, 0, 26)], [1.25, 1.0, 0.85, 0.6, 0.3], flare=0.7)
    p.limb([(0.6, 0.1, 7.5), (3.2, -0.6, 9.5), (6, -1, 12)], [0.55, 0.45, 0.3], sides=6)
    p.limb([(-0.5, 0, 11), (-3.4, 0.8, 13.5), (-5.6, 1, 16)], [0.5, 0.4, 0.25], sides=6)
    p.puff((6.2, -1, 13.6), (5.2, 5.0, 4.0))
    p.puff((-5.6, 1.0, 17.8), (5.6, 5.4, 4.5))
    p.puff((0.6, 0.4, 25.0), (7.2, 7.0, 6.0))
    p.puff((3.4, -2.6, 22.0), 3.8)
    p.puff((-3.0, 2.4, 28.0), 3.6)
    p.bake_puffs()
    return p.out()


def apple():
    p = Plant(3)
    p.limb([(0, 0, -0.3), (-0.5, 0.2, 2.4), (0.3, 0, 5.2)], [1.15, 0.9, 0.8], flare=0.6)
    for a in (0.5, 1.9, 3.3, 5.0):
        c, s = math.cos(a), math.sin(a)
        p.limb([(0.2, 0, 4.6), (c * 2.2, s * 2.2, 6.6), (c * 4.8, s * 4.8, 9)], [0.55, 0.42, 0.22], sides=6)
        p.puff((c * 5.0, s * 5.0, 10.4), (4.3, 4.3, 3.7), 4.2, cells=("apple", "apple", "puff_d"))
    p.puff((0, 0, 12.8), (5.4, 5.4, 4.7), 4.4, cells=("puff_l", "apple", "puff_d"))
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Zone 2: by the water
# ---------------------------------------------------------------------------

def willow():
    p = Plant(4)
    rng = p.rng
    p.limb([(0, 0, -0.3), (0.8, 0, 5), (0.2, 0.4, 10), (0, 0, 16)], [1.9, 1.5, 1.3, 0.8], flare=0.8, sides=9)
    p.roots(1.8, 5, 2.6)
    for i in range(6):
        a = i * math.tau / 6 + 0.4
        c, s = math.cos(a), math.sin(a)
        p.limb([(0.2, 0.2, 9.5), (c * 4, s * 4, 15.5), (c * 8.5, s * 8.5, 18.5)], [0.75, 0.55, 0.25], sides=6)
    p.puff((0, 0, 20.6), (9.4, 9.4, 6.6), 5.2, cells=("puff_l", "puff_m", "puff_d"), zmin=-0.3)
    for i in range(6):
        a = i * math.tau / 6 + 0.4
        p.puff((math.cos(a) * 8.0, math.sin(a) * 8.0, 18.6), (4.8, 4.8, 3.9), 4.6, zmin=-0.3)
    p.bake_puffs()
    whole = T.Canopy(V(0, 0, 14), V(15, 15, 14))
    # curtains: they start at different heights on the crown and pour over its edge
    for ring, n, r0, r1, z0, zlo in ((0, 26, 9.6, 14.4, 21.6, 2.4), (1, 22, 6.6, 12.6, 24.2, 6.0), (2, 14, 3.6, 10.4, 26.4, 11.5), (3, 16, 7.0, 9.0, 19.0, 5.0)):
        for i in range(n):
            a = (i + 0.5 * (ring % 2)) * math.tau / n + rng.uniform(-0.1, 0.1)
            d, s = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
            k = rng.uniform(0.92, 1.06)
            z = z0 + rng.uniform(-1.2, 1.0)
            zb = zlo + abs(math.sin(i * 1.9)) * 4.5 + rng.uniform(0, 1.8)
            pts = []
            for j in range(6):
                t = j / 5
                pts.append(d * (r0 + (r1 - r0) * math.sin(min(1, t * 1.7) * math.pi / 2)) * k + UP * (z - (z - zb) * t ** 1.5))
            s = (s + d * rng.uniform(-0.35, 0.35)).normalized()
            cell = "willow_d" if ring == 3 or rng.random() < 0.3 else "willow_l"
            p.ribbon(pts, rng.uniform(3.2, 4.2), cell, s, whole.normal, taper=(0.85, 1.0))
    return p.out()


def alder():
    """Three slim silver stems with small clouds all the way up."""
    p = Plant(5)
    rng = p.rng
    for i, (a, lean, h) in enumerate(((0.3, 2.2, 31), (2.5, 2.8, 26), (4.5, 2.6, 22))):
        c, s = math.cos(a), math.sin(a)
        P = lambda t: V(c * (0.6 + lean * t ** 1.4), s * (0.6 + lean * t ** 1.4), h * t)
        p.limb([P(0) - UP * 0.3, P(0.33), P(0.66), P(0.97)], [0.62, 0.5, 0.36, 0.14], "silver", 7, flare=0.5)
        n = 5 - (i > 0)
        for k in range(n):
            t = 0.42 + 0.55 * k / (n - 1)
            b = a + k * 2.3
            q = P(t) + V(math.cos(b), math.sin(b), 0) * (2.0 * (1.1 - t))
            r = 3.7 * (1.12 - 0.5 * t)
            p.puff(q, (r, r, r * 0.95), 3.7, cells=("puff_l", "puff_m", "sage_d"))
            p.limb([P(t - 0.08), q], [0.24, 0.1], "silver", 5, smooth=2)
    p.bake_puffs()
    return p.out()


def fern_tree():
    p = Plant(6)
    rng = p.rng
    p.limb([(0, 0, -0.3), (0.5, 0, 3), (0.3, 0.2, 6.5), (0, 0, 9.6)], [0.95, 0.72, 0.68, 0.8], "mossy", 8, flare=0.5)
    whole = T.Canopy(V(0, 0, 7), V(9, 9, 7))
    for ring, n, L, up, dr in ((0, 11, 9.4, 0.42, 0.68), (1, 9, 8.0, 0.95, 0.75), (2, 6, 5.4, 1.9, 0.6)):
        for i in range(n):
            a = (i + ring * 0.5) * math.tau / n + rng.uniform(-0.12, 0.12)
            d = V(math.cos(a), math.sin(a), 0)
            v = (d + UP * up).normalized()
            pts = [V(0, 0, 9.5) + d * 0.5 + v * L * t - UP * dr * L * t * t for t in [k / 5 for k in range(6)]]
            p.ribbon(pts, 3.6 - ring * 0.5, "fern", V(-d.y, d.x, 0), whole.normal, fold=0.12, flip=True)
    return p.out()


# ---------------------------------------------------------------------------
# Zone 3: old trees
# ---------------------------------------------------------------------------
SAGE = ("sage_l", "sage_l", "sage_d")


def vines(p, spots, cell="willow_d"):
    whole = T.Canopy(V(0, 0, 14), V(18, 18, 16))
    for x, y, z, L, w in spots:
        a = p.rng.uniform(0, 3.14)
        s = V(math.cos(a), math.sin(a), 0)
        p.ribbon([V(x, y, z), V(x + 0.2, y, z - L * 0.5), V(x, y + 0.1, z - L)], w, cell, s, whole.normal)


def ancient():
    """A broad old oak: a fat split trunk, heavy limbs, wide pads of dusky leaves."""
    p = Plant(7)
    p.limb([(0, 0, -0.3), (0.6, 0.2, 4), (-0.4, 0, 9), (0.4, 0, 13)], [3.0, 2.3, 2.1, 1.5], "mossy", 10, flare=0.55)
    p.roots(2.8, 7, 4.2, "mossy", 2.2)
    limbs = ((0.2, 13.5, 20, 6.6), (1.5, 11, 24, 6.0), (2.7, 13.5, 18.5, 6.4), (3.9, 11.5, 23, 6.0), (5.2, 12.5, 19.5, 6.4))
    for a, L, z, r in limbs:
        c, s = math.cos(a), math.sin(a)
        p.limb([(0, 0, 9), (c * L * 0.35, s * L * 0.35, 13), (c * L * 0.7, s * L * 0.7, z - 4.5), (c * L, s * L, z - 1)],
               [1.35, 1.05, 0.75, 0.35], "mossy", 7)
        p.puff((c * L, s * L, z + 1.2), (r, r, r * 0.62), 6.0, 0.85, SAGE)
    p.limb([(0.3, 0, 12), (0, 0.5, 18), (0.5, 0, 25)], [1.2, 0.8, 0.3], "mossy", 7)
    p.puff((0.4, 0, 27.5), (8.6, 8.4, 5.6), 6.2, 0.85, SAGE)
    p.puff((-3.5, -5.2, 24.0), (5.0, 5.0, 3.6), 5.8, 0.85, SAGE)
    p.bake_puffs()
    rng = p.rng
    sp = []
    for a, L, z, r in limbs:
        for _ in range(4):
            b, k = rng.uniform(0, 6.28), rng.uniform(0.35, 0.8) * r
            sp.append((math.cos(a) * L + math.cos(b) * k, math.sin(a) * L + math.sin(b) * k, z - 0.8, rng.uniform(3.5, 7.0), 2.6))
    vines(p, sp)
    return p.out()


def cypress():
    p = Plant(8)
    rng = p.rng
    p.limb([(0, 0, -0.3), (0, 0, 3), (0, 0, 9)], [0.85, 0.65, 0.5], flare=0.6)
    n = 9
    for i in range(n):
        t = i / (n - 1)
        r = 3.9 * (math.sin(math.pi * (0.2 + 0.76 * t)) ** 0.75) * (1 - 0.32 * t)
        p.puff((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), 5.4 + 28.6 * t), (r, r, 3.7), 3.5, 0.95, ("sage_l", "sage_d", "sage_d"))
    p.bake_puffs()
    return p.out()


def twisted():
    p = Plant(9)
    p.limb([(0, 0, -0.3), (1.8, 0.2, 3), (-1.4, 0.4, 7), (1.6, -0.2, 11.5), (0.2, 0, 16)], [1.35, 1.1, 0.95, 0.75, 0.35], "mossy", 9, flare=0.7, smooth=4)
    p.roots(1.25, 5, 2.4, "mossy", 1.2)
    p.limb([(-1.2, 0.4, 6.6), (-4.2, 0.6, 8.4), (-6.6, 0.4, 10.4)], [0.65, 0.5, 0.25], "mossy", 6)
    p.limb([(1.3, 0, 10.4), (4.6, -0.5, 11.2), (7.0, -0.8, 13.2)], [0.6, 0.45, 0.22], "mossy", 6)
    p.puff((-6.6, 0.4, 11.6), (4.6, 4.2, 2.5), 4.0, 1.0, SAGE)
    p.puff((7.0, -0.8, 14.4), (4.4, 4.0, 2.5), 4.0, 1.0, SAGE)
    p.puff((0.2, 0, 18.4), (6.0, 5.6, 3.6), 4.4, 1.0, SAGE)
    p.puff((-2.2, -3.0, 15.2), (3.2, 3.0, 1.9), 3.8, 1.0, SAGE)
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Zone 4: the highlands
# ---------------------------------------------------------------------------

def pine_a():
    """A tall tiered pine with drooping boughs."""
    p = Plant(10)
    rng = p.rng
    p.limb([(0, 0, -0.3), (0.1, 0, 8), (0, 0, 24), (0, 0, 44)], [1.25, 1.0, 0.7, 0.15], flare=0.6)
    tiers = 10
    for t in range(tiers):
        k = t / (tiers - 1)
        z, R = 9.0 + 33 * k ** 0.95, 9.8 * (1 - k) ** 0.85 + 1.5
        n = max(6, round(14 - 7 * k))
        cell = "pine_l" if t % 2 else "pine_d"
        whole = T.Canopy(V(0, 0, z - 3), V(R, R, 5))
        for i in range(n):
            for lay, (rr, dz, cl) in enumerate(((1.0, 0, cell), (0.72, 1.5, "pine_l"))):
                a = (i + 0.5 * lay + t * 0.37) * math.tau / n + rng.uniform(-0.08, 0.08)
                d = V(math.cos(a), math.sin(a), 0)
                L = R * rr * rng.uniform(0.9, 1.08)
                pts = [d * 0.2 + UP * (z + dz + L * 0.10), d * L * 0.55 + UP * (z + dz - L * 0.06), d * L + UP * (z + dz - L * 0.36)]
                p.ribbon(pts, L * 0.78 + 0.6, cl, V(-d.y, d.x, 0), whole.normal, fold=0.09)
    for i in range(4):                                       # the leader
        a = i * math.pi / 4
        s = V(math.cos(a), math.sin(a), 0)
        p.ribbon([V(0, 0, 41.5), V(0, 0, 43.8), V(0, 0, 46.2)], 1.8, "pine_l", s, lambda q: UP, flip=True, taper=(1, 0.5))
    return p.out()



def pads(p, items, size=4.4, bark="red"):
    for q, r, root, w in items:
        q = Vector(q)
        p.limb([root, (Vector(root) + q) / 2 + UP * 0.6, q - UP * r[2] * 0.4], [w, w * 0.75, w * 0.35], bark, 6)
        p.puff(q, r, size, 1.0, ("needles", "needles", "sage_d"))
    p.bake_puffs()


def pine_b():
    """A bare red trunk with flat clouds of needles near the top."""
    p = Plant(11)
    p.limb([(0, 0, -0.3), (0.9, 0, 10), (-0.5, 0.3, 21), (0.4, 0, 33)], [1.15, 0.95, 0.75, 0.35], "red", 9, flare=0.6)
    pads(p, [((6.6, -1, 24.5), (4.8, 4.4, 2.3), (-0.3, 0.2, 20), 0.45), ((-6.2, 2, 27.8), (5.0, 4.6, 2.4), (-0.3, 0.3, 23), 0.45),
             ((2.2, 5.6, 31), (4.4, 4.2, 2.2), (0, 0.2, 26), 0.38), ((-1.6, -5.4, 31.4), (4.6, 4.2, 2.2), (0, 0.1, 27), 0.38),
             ((0.6, 0, 36.6), (6.4, 6.0, 3.2), (0.2, 0.1, 30), 0.4), ((-5.6, -1.2, 18.0), (2.8, 2.6, 1.5), (-0.1, 0.2, 16), 0.3)])
    return p.out()


def windswept():
    """Combed sideways by the wind (towards +X)."""
    p = Plant(12)
    p.limb([(-6, 0, -0.3), (-5.4, 0, 4), (-2.6, 0.2, 9), (2.4, 0, 13), (6, 0, 14.6)], [1.2, 0.95, 0.8, 0.55, 0.25], "silver", 8, flare=0.7)
    pads(p, [((8.4, 0, 15.4), (5.4, 3.8, 1.9), (3, 0, 13.2), 0.3), ((2.2, -2.8, 15.6), (5.6, 3.8, 2.1), (-0.6, 0.1, 11), 0.35),
             ((1.4, 3.0, 16.6), (5.2, 3.6, 2.0), (-0.4, 0.2, 11.2), 0.35), ((3.4, 0, 18.4), (4.8, 3.6, 1.7), (1, 0, 12.4), 0.28),
             ((0.6, 0.2, 9.6), (3.4, 2.6, 1.3), (-3.2, 0.1, 8), 0.28)], 4.0, "silver")
    return p.out()


def sapling():
    p = Plant(13)
    p.limb([(0, 0, -0.2), (0.2, 0, 2.5), (0, 0, 6)], [0.32, 0.24, 0.14], sides=6, flare=0.5)
    p.puff((0, 0, 7.0), (2.6, 2.6, 2.7), 2.7)
    p.puff((1.3, 0.4, 5.2), 1.7, 2.4)
    p.puff((-1.2, -0.5, 5.8), 1.6, 2.4)
    p.bake_puffs()
    return p.out()


# ---------------------------------------------------------------------------
# Low plants
# ---------------------------------------------------------------------------

def mound(seed, cells, spots, size=2.5):
    p = Plant(seed)
    for x, y, r, h in spots:
        p.puff((x, y, h * 0.36), (r, r, h * 0.64), size, 1.15, cells, zmin=-0.2)
    p.bake_puffs()
    return p.out()


def bush_clover():
    return mound(20, ("clover", "clover", "puff_d"), ((0, 0, 2.3, 4.0), (1.7, 0.4, 1.6, 2.9), (-1.6, -0.5, 1.7, 2.6), (0.2, -1.6, 1.4, 2.0)))


def bush_ivy():
    return mound(21, ("ivy", "ivy", "sage_d"), ((0, 0, 2.2, 4.4), (1.9, -0.4, 1.6, 2.6), (-1.7, 0.5, 1.7, 3.2), (-0.4, -1.8, 1.3, 1.9)), 2.6)


def bush_juniper():
    return mound(22, ("needles", "needles", "sage_d"), ((0, 0, 2.2, 3.0), (2.4, 0.3, 1.8, 2.2), (-2.3, -0.4, 1.9, 2.5), (0.4, 1.7, 1.6, 2.0)), 2.6)


def fronds(p, at, n, L, w, up=1.0, droop=0.62):
    """A fern: arching fronds round a crown, the inner ones steeper."""
    whole = T.Canopy(Vector(at), V(L, L, L))
    a0 = p.rng.uniform(0, 6)
    for i in range(n):
        a = a0 + i * math.tau / n + p.rng.uniform(-0.2, 0.2)
        d = V(math.cos(a), math.sin(a), 0)
        u = up * (1.0 if i % 2 else 1.9) * p.rng.uniform(0.9, 1.2)
        l = L * p.rng.uniform(0.85, 1.1)
        v = (d + UP * u).normalized()
        pts = [Vector(at) + v * l * t - UP * droop * l * t * t * 0.7 for t in (0, 0.3, 0.6, 0.85, 1.0)]
        for q in pts:
            q.z = max(q.z, 0.08)
        p.ribbon(pts, w, "fern", V(-d.y, d.x, 0), whole.normal, fold=0.1, flip=True)


def bush_fern():
    p = Plant(23)
    fronds(p, (0, 0, 0), 11, 5.0, 2.0, 1.1)
    fronds(p, (0, 0, 0.1), 7, 4.8, 1.8, 2.6, 0.55)
    return p.out()


def upright(p, cell, spots):
    """Crossed upright cards; leans outward a little."""
    whole = lambda q: (UP * 0.85 + V(q.x, q.y, 0) * 0.08).normalized()
    for x, y, h, w, n in spots:
        a0 = p.rng.uniform(0, 3)
        for i in range(n):
            a = a0 + i * math.pi / n
            s = V(math.cos(a), math.sin(a), 0)
            o = V(-s.y, s.x, 0) * (0.14 * h * (1 if i % 2 else -1))
            p.ribbon([V(x, y, 0), V(x, y, h * 0.5) + o * 0.3, V(x, y, h) + o], w, cell, s, whole, flip=True)


def reeds():
    p = Plant(24)
    upright(p, "reeds", ((0, 0, 5.6, 3.6, 4), (1.7, 0.7, 4.4, 2.8, 3), (-1.6, -0.6, 4.8, 3.0, 3), (0.3, -1.7, 3.6, 2.4, 2)))
    return p.out()


def tall_grass():
    p = Plant(25)
    upright(p, "grass", ((0, 0, 3.6, 3.2, 4), (1.8, 0.5, 2.8, 2.4, 3), (-1.7, 0.6, 3.0, 2.6, 3), (0.2, -1.8, 2.4, 2.2, 3)))
    return p.out()


def clover_patch():
    """Low ground cover: overlapping clumps lying almost flat."""
    p = Plant(26)
    dome = T.Canopy(V(0, 0, -3), V(6, 6, 4))
    for i in range(15):
        r, a = 2.3 * math.sqrt(i / 14), i * 2.4
        c = V(math.cos(a) * r, math.sin(a) * r, 0.52 - 0.12 * r + p.rng.uniform(0, 0.1))
        m = (UP + V(math.cos(a), math.sin(a), 0) * 0.16 * r + V(p.rng.uniform(-0.15, 0.15), p.rng.uniform(-0.15, 0.15), 0)).normalized()
        p.card(c, m, 1.9, "clover", dome, spin=p.rng.uniform(0, 6), double=True, cup=0.1)
    return p.out()


# ---------------------------------------------------------------------------
# Flowers: crossed plants from the side, with real blooms facing the sky
# ---------------------------------------------------------------------------
FLOWER = {  # height, width, clumps [(x, y, scale)], blooms on top, bloom size
    "Sunflower": (7.0, 5.0, ((0, 0, 1),), 0, 0), "CloverBloom": (1.7, 1.7, ((0, 0, 1), (1.2, 0.5, 0.85), (-1.1, 0.7, 0.9), (0.2, -1.2, 0.8)), 7, 0.5),
    "Iris": (3.9, 3.1, ((0, 0, 1), (0.9, -0.6, 0.75)), 4, 0.8), "Marigold": (1.6, 1.8, ((0, 0, 1), (1.2, -0.5, 0.9), (-1.1, -0.6, 0.85), (0, 1.2, 0.9)), 7, 0.55),
    "Foxglove": (5.4, 3.6, ((0, 0, 1), (1.0, 0.7, 0.75)), 0, 0), "Windflower": (1.7, 1.8, ((0, 0, 1), (1.2, 0.6, 0.85), (-1.2, 0.4, 0.9), (0.1, -1.2, 0.85)), 7, 0.55),
    "Heather": (2.2, 2.8, ((0, 0, 1), (1.5, 0.3, 0.8), (-1.4, 0.5, 0.85), (0.2, -1.4, 0.75)), 0, 0),
    "Thistle": (3.5, 2.8, ((0, 0, 1), (0.9, 0.7, 0.75)), 5, 0.62),
}


def flower(kind):
    H, W, clumps, blooms, size = FLOWER[kind]
    p = Plant(40 + WT.FLOWERS.index(kind))
    rng = p.rng
    u0, v0, u1, v1 = WT.flower_rect(kind)
    nr = lambda q: (UP * 0.85 + V(q.x, q.y, 0) * 0.12).normalized()
    for x, y, k in clumps:
        a0 = rng.uniform(0, 3)
        n = 3
        for i in range(n):
            a = a0 + i * math.pi / n
            s = V(math.cos(a), math.sin(a), 0) * (W * k / 2)
            c = V(x, y, 0)
            q = [c - s, c + s, c + s + UP * H * k, c - s + UP * H * k]
            p.quad(q, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [nr(t) for t in q])
    u0, v0, u1, v1 = WT.flower_rect(kind, top=True)
    for i in range(blooms):
        x, y, k = clumps[i % len(clumps)]
        a, r = rng.uniform(0, 6.28), rng.uniform(0.1, 0.36) * W * k
        c = V(x + math.cos(a) * r, y + math.sin(a) * r, H * k * rng.uniform(0.72, 0.92))
        m = (UP + V(math.cos(a), math.sin(a), 0) * rng.uniform(0.2, 0.6)).normalized()
        t = Matrix.Rotation(rng.uniform(0, 6.28), 3, m) @ m.orthogonal().normalized() * size / 2
        b = m.cross(t)
        p.quad([c - t - b, c + t - b, c + t + b, c - t + b], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], nr(c))
    return {"Petals": p.leaves}


PLANTS = {
    "W1_Tree_Clover_A": clover_a, "W1_Tree_Clover_B": clover_b, "W1_Tree_Apple": apple,
    "W1_Tree_Willow": willow, "W1_Tree_Alder": alder, "W1_Tree_Fern": fern_tree,
    "W1_Tree_Ancient": ancient, "W1_Tree_Cypress": cypress, "W1_Tree_Twisted": twisted,
    "W1_Tree_Pine_A": pine_a, "W1_Tree_Pine_B": pine_b, "W1_Tree_Windswept": windswept, "W1_Tree_Sapling": sapling,
    "W1_Bush_Clover": bush_clover, "W1_Bush_Fern": bush_fern, "W1_Bush_Ivy": bush_ivy, "W1_Bush_Juniper": bush_juniper,
    "W1_CloverPatch": clover_patch, "W1_Reeds": reeds, "W1_TallGrass": tall_grass,
}
for _k in WT.FLOWERS:
    PLANTS["W1_Flowers_" + _k] = (lambda k: lambda: flower(k))(_k)
