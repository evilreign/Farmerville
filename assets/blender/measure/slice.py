import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from glb import GLB

def weld(P, tol=1e-4):
    key = np.round(P / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    return inv.ravel()

def section(P, I, wid, o, n):
    """cut mesh by plane (o,n). returns list of loops: each = array of points (unordered segments ok)
    Components via welded-edge connectivity."""
    d = (P - o) @ n
    T = wid[I]                       # welded tri indices
    s = d[I] > 0
    cnt = s.sum(1)
    cut = (cnt == 1) | (cnt == 2)
    segs = []; keys = []
    for t in np.nonzero(cut)[0]:
        tri = I[t]; pts = []; ks = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            ia, ib = tri[a], tri[b]
            if (d[ia] > 0) != (d[ib] > 0):
                u = d[ia] / (d[ia] - d[ib])
                pts.append(P[ia] + u * (P[ib] - P[ia]))
                wa, wb = wid[ia], wid[ib]
                ks.append((min(wa, wb), max(wa, wb)))
        if len(pts) == 2:
            fn = np.cross(P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]])
            if np.dot(np.cross(pts[1] - pts[0], n), fn) < 0: pts = pts[::-1]
            segs.append(pts); keys.append(ks)
    if not segs: return []
    # union-find on keys
    par = {}
    def f(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for k1, k2 in keys: par[f(k1)] = f(k2)
    comp = {}
    for i, (k1, k2) in enumerate(keys): comp.setdefault(f(k1), []).append(i)
    segs = np.array(segs)
    return [segs[ix] for ix in comp.values()]

def basis(n):
    a = np.array([1., 0, 0]) if abs(n[0]) < .9 else np.array([0, 1., 0])
    u = np.cross(n, a); u /= np.linalg.norm(u); v = np.cross(n, u)
    return u, v

def contains(seg, o, u, v):
    """ray-cast in plane from o along u: count crossings"""
    A = np.stack([(seg[:, 0] - o) @ u, (seg[:, 0] - o) @ v], 1)
    B = np.stack([(seg[:, 1] - o) @ u, (seg[:, 1] - o) @ v], 1)
    c = 0
    for a, b in zip(A, B):
        if (a[1] > 0) != (b[1] > 0):
            x = a[0] + (0 - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > 0: c += 1
    return c % 2 == 1

def area_centroid(seg, o, u, v):
    """signed-area centroid of closed loop from unordered-but-consistently-oriented segments
    (triangle winding gives consistent orientation)"""
    A = np.stack([(seg[:, 0] - o) @ u, (seg[:, 0] - o) @ v], 1)
    B = np.stack([(seg[:, 1] - o) @ u, (seg[:, 1] - o) @ v], 1)
    cr = A[:, 0] * B[:, 1] - B[:, 0] * A[:, 1]
    ar = cr.sum() / 2
    cx = ((A + B) * cr[:, None]).sum(0) / (6 * ar) if abs(ar) > 1e-9 else A.mean(0)
    return abs(ar), cx
