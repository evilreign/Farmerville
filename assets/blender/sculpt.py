"""Sculpting in code: smooth blends of tubes and lumps, bark cut into them, and the detail baked down onto a light mesh.

    s = Clay((-7, -7, -0.3), (7, 7, 14), 0.07)
    s.tube(points, radii, blend=0.3)       adds a limb that flows into what is there; dig=True cuts instead
    s.lump(centre, (rx, ry, rz), turn, blend)
    verts, faces = s.mesh()

It needs numpy, scipy and scikit-image besides bpy:
    pip install --target /tmp/sculptlibs --python-version 3.11 --only-binary=:all: --no-deps scikit-image scipy lazy_loader packaging
and PYTHONPATH=/tmp/sculptlibs.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix


# ---------------------------------------------------------------------------
# Noise
# ---------------------------------------------------------------------------
def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF).astype(np.float32) / 0xFFFFFF


def noise(p, seed=0):
    """Smooth noise from -1 to 1 at points (n, 3)."""
    f = np.floor(p)
    i = f.astype(np.int64)
    t = (p - f).astype(np.float32)
    t = t * t * t * (t * (t * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                out = out + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out * 2 - 1


def fbm(p, octaves=4, seed=0):
    out, a = 0, 0.55
    for o in range(octaves):
        out = out + a * noise(p * 2.03 ** o, seed + o * 17)
        a *= 0.5
    return out


def ridges(p, octaves=3, seed=0):
    """0 in the cracks to 1 on the ridges."""
    out, a, total = 0, 1.0, 0.0
    for o in range(octaves):
        out = out + a * np.minimum(np.abs(noise(p * 2.1 ** o, seed + o * 31)) * 2.4, 1)
        total += a
        a *= 0.45
    return out / total


def ramp(t, *stops):
    """Colours along t: (place, (r, g, b)) with 0 to 255."""
    x = [s[0] for s in stops]
    return np.stack([np.interp(t, x, [s[1][c] / 255 for s in stops]) for c in range(3)], 1).astype(np.float32)


def smooth(t, a, b):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------------------
# Lines
# ---------------------------------------------------------------------------
def through(points, n):
    """n places on a smooth line through the points."""
    P = np.asarray(points, float)
    m = len(P) - 1
    out = []
    for k in range(n):
        x = k / (n - 1) * m
        i = min(int(x), m - 1)
        f = x - i
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, m)]
        out.append(0.5 * ((2 * b) + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - 3 * c + d - a) * f ** 3))
    return np.array(out)


def along(values, n):
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(values)), values)


# ---------------------------------------------------------------------------
# Clay
# ---------------------------------------------------------------------------
class Clay:
    def __init__(self, lo, hi, step):
        self.lo, self.step = np.array(lo, float), step
        self.n = np.ceil((np.array(hi, float) - self.lo) / step).astype(int) + 1
        self.d = np.full(self.n, 9.0, np.float32)
        self.limbs = []                                            # (points, radii) for bark that follows them

    def window(self, lo, hi):
        a = np.clip(np.floor((np.asarray(lo) - self.lo) / self.step).astype(int), 0, self.n - 1)
        b = np.clip(np.ceil((np.asarray(hi) - self.lo) / self.step).astype(int) + 1, 1, self.n)
        s = tuple(slice(i, max(j, i + 1)) for i, j in zip(a, b))
        axes = [self.lo[c] + self.step * np.arange(s[c].start, s[c].stop, dtype=np.float32) for c in range(3)]
        return s, np.meshgrid(*axes, indexing="ij", sparse=True)

    def put(self, s, new, blend, dig=False):
        old = self.d[s]
        if dig:                                                    # smooth difference
            h = np.clip(0.5 - 0.5 * (old + new) / blend, 0, 1)
            self.d[s] = old * (1 - h) - new * h + blend * h * (1 - h)
        else:
            h = np.clip(0.5 + 0.5 * (old - new) / blend, 0, 1)
            self.d[s] = old * (1 - h) + new * h - blend * h * (1 - h)

    def tube(self, points, radii, blend=0.25, dig=False, n=None, bark=True, flat=None):
        """A limb along a smooth line. flat: (direction, factor) squashes it across that direction."""
        n = n or max(8, len(points) * 6)
        P, R = through(points, n), along(radii, n)
        if bark and not dig:
            self.limbs.append((P, R))
        pad = R.max() + blend + 0.35
        s, (X, Y, Z) = self.window(P.min(0) - pad, P.max(0) + pad)
        best = None
        for a, b, ra, rb in zip(P[:-1], P[1:], R[:-1], R[1:]):
            q = b - a
            t = np.clip(((X - a[0]) * q[0] + (Y - a[1]) * q[1] + (Z - a[2]) * q[2]) / max(q @ q, 1e-9), 0, 1)
            dx, dy, dz = X - a[0] - q[0] * t, Y - a[1] - q[1] * t, Z - a[2] - q[2] * t
            if flat is not None:
                f, k = np.asarray(flat[0], float), flat[1]
                along_f = (dx * f[0] + dy * f[1] + dz * f[2]) * (k - 1)
                dx, dy, dz = dx + f[0] * along_f, dy + f[1] * along_f, dz + f[2] * along_f
            d = np.sqrt(dx * dx + dy * dy + dz * dz) - (ra + (rb - ra) * t)
            best = d if best is None else np.minimum(best, d)
        self.put(s, best.astype(np.float32), blend, dig)

    def lump(self, at, size, turn=(0, 0, 0), blend=0.25, dig=False):
        size = np.asarray(size, float)
        pad = size.max() + blend + 0.35
        s, (X, Y, Z) = self.window(np.asarray(at) - pad, np.asarray(at) + pad)
        M = np.array((Matrix.Rotation(math.radians(turn[2]), 3, "Z") @ Matrix.Rotation(math.radians(turn[1]), 3, "Y") @ Matrix.Rotation(math.radians(turn[0]), 3, "X")).transposed())
        x, y, z = X - at[0], Y - at[1], Z - at[2]
        q = [(M[i][0] * x + M[i][1] * y + M[i][2] * z) / size[i] for i in range(3)]
        k0 = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
        k1 = np.sqrt((q[0] / size[0]) ** 2 + (q[1] / size[1]) ** 2 + (q[2] / size[2]) ** 2)
        self.put(s, (k0 * (k0 - 1) / np.maximum(k1, 1e-6)).astype(np.float32), blend, dig)

    def open_(self, P, N):
        """How open each point on the surface lies, 0 to 1: whether there is as much air in front of it as there would be on a ball."""
        from scipy.ndimage import map_coordinates
        out = np.zeros(len(P), np.float32)
        for d, w in ((0.1, 0.3), (0.2, 0.35), (0.34, 0.35)):
            q = ((P + N * d - self.lo) / self.step).T
            out += w * np.clip(map_coordinates(self.d, q, order=1, mode="nearest") / d, 0, 1)
        return out

    def mesh(self):
        from skimage.measure import marching_cubes
        d = self.d.copy()
        d[0], d[-1], d[:, 0], d[:, -1], d[:, :, 0], d[:, :, -1] = 1, 1, 1, 1, 1, 1
        v, f, _, _ = marching_cubes(d, 0.0)
        return v * self.step + self.lo, f                          # they look outwards


# ---------------------------------------------------------------------------
# Meshes
# ---------------------------------------------------------------------------
def to_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", np.asarray(verts, np.float32).ravel())
    me.loops.add(len(faces) * 3)
    me.loops.foreach_set("vertex_index", np.asarray(faces, np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def co(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def normals(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("normal", a)
    return a.reshape(-1, 3)


def finer(o, times=1):
    """Cuts every face in four, `times` times, and gives a copy from before, whose points are the first ones of the finer mesh."""
    before = o.copy()
    before.data = o.data.copy()
    bpy.context.scene.collection.objects.link(before)
    modify(o, "SUBSURF", levels=times, subdivision_type="SIMPLE")
    n = len(before.data.vertices)
    assert np.abs(co(o)[:n] - co(before)).max() < 1e-4
    return before


def eased(o, a, times=4):
    """Values of the vertices, averaged with their neighbours."""
    e = np.empty(len(o.data.edges) * 2, np.int32)
    o.data.edges.foreach_get("vertices", e)
    i, j = e.reshape(-1, 2).T
    n = len(a)
    count = (np.bincount(i, minlength=n) + np.bincount(j, minlength=n) + 1).astype(np.float32)
    for _ in range(times):
        a = np.stack([(a[:, k] + np.bincount(i, a[j, k], n) + np.bincount(j, a[i, k], n)) / count for k in range(a.shape[1])], 1)
    return a.astype(np.float32)


def set_co(o, P):
    o.data.vertices.foreach_set("co", np.asarray(P, np.float32).ravel())
    o.data.update()


def modify(o, kind, **props):
    m = o.modifiers.new("m", kind)
    for k, v in props.items():
        setattr(m, k, v)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="m")


def half(o):
    """Keeps the right side only, cut clean down the middle. Work on it, then `whole` mirrors it, so both sides match exactly."""
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], dist=1e-6, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
    bmesh.ops.triangulate(b, faces=b.faces[:])
    b.to_mesh(o.data)
    b.free()


def whole(o):
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    size = max(o.dimensions)
    for v in b.verts:  # the cut edge back onto the middle, so the two halves close
        if v.is_boundary and abs(v.co.x) < .004 * size:
            v.co.x = 0
    left = {v: v if v.co.x == 0 else b.verts.new((-v.co.x, v.co.y, v.co.z)) for v in b.verts[:]}
    for f in b.faces[:]:  # turned round, so the left side faces outwards too
        q = [left[v] for v in reversed(f.verts)]
        if b.faces.get(q) is None:
            b.faces.new(q)
    b.normal_update()
    b.to_mesh(o.data)
    b.free()
    o.data.update()


def biggest(o):
    """Throws away loose crumbs."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    me = o.data
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    n = len(me.vertices)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)
    keep = lab == np.bincount(lab).argmax()
    f = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", f)
    f = f.reshape(-1, 3)
    f = f[keep[f].all(1)]
    new = np.cumsum(keep) - 1
    P = co(o)[keep]
    bpy.data.objects.remove(o)
    return to_object("clay", P, new[f])


def limb_frame(P, limbs, chunk=120000):
    """For every point: how far along its nearest limb it is, its place across that limb (two distances from its middle), how much
    nearer the nearest limb is than the next (0 in the seam between two), and which limb."""
    from scipy.spatial import cKDTree
    pts, S, idx, U, V, RR = [], [], [], [], [], []
    for i, (L, R) in enumerate(limbs):
        n = max(len(L) * 6, 40)
        fine, r = np.stack([along(L[:, c], n) for c in range(3)], 1), along(R, n)
        T = np.gradient(fine, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
        u = np.cross(T[0], (0.3, 0.9, 0.1))
        u /= np.linalg.norm(u)
        us = []
        for t in T:                                                # carried along without twisting
            u = u - t * (u @ t)
            u = u / (np.linalg.norm(u) + 1e-9)
            us.append(u)
        us = np.array(us)
        pts.append(fine), RR.append(r), U.append(us), V.append(np.cross(T, us))
        S.append(np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]) + i * 7.3)
        idx.append(np.full(n, i))
    pts, S, idx, U, V, RR = (np.concatenate(a) for a in (pts, S, idx, U, V, RR))
    tree = cKDTree(pts)
    k = 60
    s, c, sn, gap, who = (np.empty(len(P), np.float32) for _ in range(5))
    for a in range(0, len(P), chunk):
        p = P[a:a + chunk]
        d, j = tree.query(p, k=k, workers=4)
        surf = d - RR[j]
        b = surf.argmin(1)
        row = np.arange(len(p))
        best = j[row, b]
        other = np.where(idx[j] == idx[best][:, None], 9.0, surf).min(1)
        rel = p - pts[best]
        x, y = (rel * U[best]).sum(1), (rel * V[best]).sum(1)
        sl = slice(a, a + chunk)
        s[sl], c[sl], sn[sl], gap[sl], who[sl] = S[best], x, y, other - surf[row, b], idx[best]
    return s, c, sn, gap, who


# ---------------------------------------------------------------------------
# Baking
# ---------------------------------------------------------------------------
def paint(o, colours, name="paint"):
    a = o.data.attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([colours, np.ones((len(colours), 1), np.float32)], 1).astype(np.float32).ravel())


def painted(name="paint", glow=False):
    m = bpy.data.materials.new("painted")
    nt = m.node_tree
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = name
    out = nt.nodes["Material Output"]
    if glow:
        e = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(at.outputs["Color"], e.inputs["Color"])
        nt.links.new(e.outputs[0], out.inputs[0])
    else:
        nt.links.new(at.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    return m


def painted_values(o, name):
    a = np.empty(len(o.data.vertices) * 4, np.float32)
    o.data.attributes[name].data.foreach_get("color", a)
    return a.reshape(-1, 4)[:, :3]


def bake(high, low, size, ao=0.75):
    """The look of `high` as pictures for the unwrapped, triangulated `low`: colour (with soft shade in the hollows), tangent normals,
    and the glow of its "glow" colours. "shade" is Clay.open_. Each texel takes from the points of `high` next to it that face the same way, so
    that nothing is missed or taken from a neighbour in narrow places, as it is when rays are shot."""
    from scipy.ndimage import distance_transform_edt
    from scipy.spatial import cKDTree
    me = low.data
    me.calc_tangents()
    n = len(me.loops)
    def loops(what, k):
        a = np.empty(n * k, np.float32)
        me.loops.foreach_get(what, a)
        return a.reshape(n, k) if k > 1 else a
    N, T, sign = loops("normal", 3), loops("tangent", 3), loops("bitangent_sign", 1)
    vi = np.empty(n, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    P = co(low)[vi]
    uv = np.empty(n * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(n, 2) * size - 0.5
    tri, bary = np.full((size, size), -1, np.int32), np.zeros((size, size, 3), np.float32)
    for t in range(n // 3):
        a, b, c = uv[3 * t:3 * t + 3]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        x0, y0 = np.maximum(np.floor(uv[3 * t:3 * t + 3].min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(uv[3 * t:3 * t + 3].max(0)).astype(int), size - 1)
        y, x = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        inside = (u > -0.01) & (v > -0.01) & (u + v < 1.01)
        tri[y[inside], x[inside]] = t
        bary[y[inside], x[inside]] = np.stack([u, v, 1 - u - v], -1)[inside]
    ys, xs = np.nonzero(tri >= 0)
    t, w = tri[ys, xs], bary[ys, xs]
    mix = lambda A: (A[3 * t] * w[:, :1] + A[3 * t + 1] * w[:, 1:2] + A[3 * t + 2] * w[:, 2:3])
    p, nn, tt, sg = mix(P), mix(N), mix(T), sign[3 * t][:, None]
    Q, HN = co(high), normals(high)
    light = painted_values(high, "shade")[:, 0] if "shade" in high.data.attributes else np.ones(len(Q), np.float32)
    colour, glow = painted_values(high, "paint"), painted_values(high, "glow")[:, :1]
    colour = np.where(colour <= 0.0031308, colour * 12.92, 1.055 * np.maximum(colour, 0.0031308) ** (1 / 2.4) - 0.055)      # as pictures hold it
    colour = colour * (1 - ao * (1 - light[:, None]) * (1 - np.clip(glow * 1.5, 0, 1)))                                      # what shines has no shade
    tree = cKDTree(Q)
    out = np.zeros((len(p), 7), np.float32)
    for i in range(0, len(p), 400000):
        sl = slice(i, i + 400000)
        far, j = tree.query(p[sl], k=8, workers=4)
        k = (np.maximum((HN[j] * nn[sl][:, None]).sum(2), 0) + 0.02) / (far ** 2 + 2e-5)
        k = (k / k.sum(1, keepdims=True))[:, :, None].astype(np.float32)
        out[sl] = np.concatenate([(colour[j] * k).sum(1), (HN[j] * k).sum(1), (glow[j] * k).sum(1)], 1)
    h = out[:, 3:6] / (np.linalg.norm(out[:, 3:6], axis=1, keepdims=True) + 1e-9)
    bt = np.cross(nn, tt) * sg
    ts = np.stack([(h * tt).sum(1), (h * bt).sum(1), np.maximum((h * nn).sum(1), 0.05)], 1)
    ts /= np.linalg.norm(ts, axis=1, keepdims=True)
    full = np.zeros((size, size, 7), np.float32)
    full[ys, xs] = np.concatenate([out[:, :3], ts * 0.5 + 0.5, out[:, 6:]], 1)
    near = distance_transform_edt(tri < 0, return_distances=False, return_indices=True)       # carried on past the edges
    full = full[near[0], near[1]]
    return full[:, :, :3], full[:, :, 3:6], full[:, :, 6]


def picture(array, path):
    from PIL import Image
    a = (np.clip(array, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]
    Image.fromarray(a).save(path)
    return path


def textured(name, colour, normal=None, alpha=False, rough=0.85, glow=None, shine=1.0):
    """glow: a picture of how much each spot shines, in its own colour, as an emissive mask does in Roblox."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(colour)
    nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
    if glow:
        g = nt.nodes.new("ShaderNodeTexImage")
        g.image = bpy.data.images.load(glow)
        g.image.colorspace_settings.name = "Non-Color"
        k = nt.nodes.new("ShaderNodeMath")
        k.operation, k.inputs[1].default_value = "MULTIPLY", shine
        nt.links.new(g.outputs["Color"], k.inputs[0])
        nt.links.new(k.outputs[0], p.inputs["Emission Strength"])
        nt.links.new(t.outputs["Color"], p.inputs["Emission Color"])
    if normal:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(normal)
        n.image.colorspace_settings.name = "Non-Color"
        k = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n.outputs["Color"], k.inputs["Color"])
        nt.links.new(k.outputs["Normal"], p.inputs["Normal"])
    return m
