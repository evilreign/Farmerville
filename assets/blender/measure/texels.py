import numpy as np
from glb import GLB

def head_texels(g, m, img, wmin=0.5, joints=("Head",)):
    H, W_, _ = img.shape
    ji = [m["jn"].index(n) for n in joints if n in m["jn"]]
    hw = np.zeros(len(m["P"]))
    for k in range(4):
        hw += np.where(np.isin(m["J"][:, k], ji), m["W"][:, k], 0)
    tri = m["I"][hw[m["I"]].mean(1) > wmin]
    pts, cols, pix = [], [], []
    for t in tri:
        uv = m["UV"][t] * [W_, H]  # pixel coords (x, y), y down
        lo = np.floor(uv.min(0)).astype(int); hi = np.ceil(uv.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        c = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        a, b, cc = uv
        T = np.array([b - a, cc - a]).T
        if abs(np.linalg.det(T)) < 1e-9: continue
        l = np.linalg.solve(T, (c - a).T).T
        bary = np.column_stack([1 - l.sum(1), l])
        ok = (bary >= -1e-6).all(1)
        if not ok.any(): continue
        bary = bary[ok]; c = c[ok]
        pts.append(bary @ m["P"][t])
        px = np.clip(c.astype(int), 0, [W_ - 1, H - 1])
        cols.append(img[px[:, 1], px[:, 0]]); pix.append(px)
    return np.concatenate(pts), np.concatenate(cols), hw, np.concatenate(pix)
