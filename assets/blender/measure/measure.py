import json, numpy as np
from PIL import Image
from glb import GLB
from texels import head_texels
A = "/home/user/Farmerville/assets/Animals/"
SEEDS = {
 "Horse": ("Grey", (0.493, 6.40, -4.915)),
 "Cow": ("Brown", (0.462, 4.056, -3.899)),
 "Sheep": ("White", (0.181, 2.399, -2.0)),
 "Goat": ("White", (0.15, 2.77, -1.793)),
 "Pig": ("Pink", (0.296, 2.121, -1.997)),
 "Buffalo": ("Tan", (0.642, 3.255, -4.744)),
 "Donkey": ("Grey", (0.395, 4.163, -3.354)),
 "Llama": ("White", (0.319, 5.937, -2.573)),
 "Chicken": ("White", (0.103, 1.608, -0.472)),
 "Duck": ("White", (0.108, 1.467, -0.497)),
 "Turkey": ("White", (0.104, 2.637, -0.80)),
 "Ostrich": ("White", (0.181, 7.656, -1.636)),
 "Emu": ("Pale", (0.148, 5.285, -1.276)),
 "Rabbit": ("Grey", (0.21, 1.07, -0.724)),
 "Frog": ("Green", (0.296, 0.836, -0.525)),
 "Vulture": ("White", (0.17, 2.98, -1.24)),
}
def measure(sp, frac=0.5, win=None, verbose=True, WIN=1.5):
    var, seed = SEEDS[sp]
    g = GLB(A + f"{sp}_{var}.glb"); m = g.mesh(); img = g.image()
    P, C, hw, pix = head_texels(g, m, img, wmin=0.3)
    L = C @ [.3, .59, .11]
    res = {}
    for side, sx in (("pos", 1), ("neg", -1)):
        sd = np.array(seed) * [sx, 1, 1]
        dist = np.linalg.norm(P - sd, axis=1)
        # dark core
        core = (dist < 0.5 * abs(seed[0])) & (L < 0.15)
        rc = max(np.percentile(np.linalg.norm(P[core] - P[core].mean(0), axis=1), 95), 0.01)
        c0 = P[core].mean(0)
        dist = np.linalg.norm(P - c0, axis=1)
        W = win or 2.6 * rc
        ring = (dist > 0.75 * W) & (dist < W * 1.1)
        skin = np.median(C[ring], 0)
        eyec = np.median(C[core], 0)
        dc = np.linalg.norm(C - skin, axis=1)
        thr = frac * np.linalg.norm(eyec - skin)
        mask = (dist < WIN * rc) & (dc > thr)
        Q = P[mask]
        mu = Q.mean(0)
        U, S, Vt = np.linalg.svd(Q - mu, full_matrices=False)
        pr = (Q - mu) @ Vt.T
        lo, hi = np.percentile(pr, 1, 0), np.percentile(pr, 99, 0)
        ctr_plane = mu + ((lo + hi) / 2)[:2] @ Vt[:2]
        # project onto the surface: average texels near the in-plane centre
        d2 = np.linalg.norm(((P - ctr_plane) @ Vt[:2].T), axis=1)
        near = (d2 < 0.15 * (hi - lo)[0] / 2) & (dist < WIN * rc)
        ctr = ctr_plane + ((P[near] - ctr_plane) @ Vt[2]).mean() * Vt[2]
        semi = (hi - lo)[:2] / 2
        semi_sv = 2 * np.sqrt(S[:2] ** 2 / len(Q))
        res[side] = dict(ctr=ctr, semi=semi, semi_sv=semi_sv, n=len(Q), core=c0, rc=rc, mask=mask, axes=Vt)
        if verbose:
            print(f"{sp:8s} {side} ctr={np.round(ctr,3)} core={np.round(c0,3)} semi={np.round(semi,3)} sv={np.round(semi_sv,3)} n={len(Q)} skin={np.round(skin,2)} eye={np.round(eyec,2)}")
    return g, m, img, P, pix, res
PARAMS = {"Goat": (0.3, 2.3), "Chicken": (0.22, 2.3), "Duck": (0.3, 2.0), "Turkey": (0.3, 2.0), "Emu": (0.3, 2.3), "Ostrich": (0.3, 2.0)}
_m = measure
def measure(sp, verbose=True, **kw):
    f, w = PARAMS.get(sp, (0.5, 1.5))
    return _m(sp, frac=f, WIN=w, verbose=verbose)
