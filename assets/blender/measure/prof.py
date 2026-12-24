import os
ANIMALS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Animals"))
from scan import *
from side import SP
import numpy as np
HEADJ = ('Head','Jaw','EarL','EarR','EarL2','EarR2')
def prof(sp, var, ts):
    f = os.path.join(ANIMALS, f"{sp}_{var}.glb" if var else f"{sp}.glb")
    g, m, hn, nk, necks = load(f)
    P, I = m['P'], m['I']; wid = weld(P)
    jn = m['jn']; hj = np.array([n in HEADJ for n in jn])
    hwv = (m['W'] * hj[m['J']]).sum(1)
    ax = hn - nk; L = np.linalg.norm(ax); ax /= L; u, v = basis(ax)
    hr = np.linalg.norm(P[hwv > .5] - hn, axis=1).max()
    res = []
    for t in ts:
        o = hn - t * L * ax
        d = (P - o) @ ax
        best = None
        for lp in section(P, I, wid, o, ax):
            if contains(lp, o, u, v):
                ar, c = area_centroid(lp, o, u, v)
                if best is None or ar > best[0]: best = (ar, c, lp)
        if best is None: res.append(None); continue
        ar, c, lp = best
        C = o + c[0]*u + c[1]*v
        pts = lp.reshape(-1, 3); r = np.linalg.norm(pts - C, axis=1)
        # head weight of nearby verts on plane
        near = np.abs(d) < 0.03 * hr
        res.append(dict(t=t, s=t*L/hr, C=C, ax=ax, rmax=r.max(), rmean=r.mean(), req=np.sqrt(ar/np.pi), hw=hwv[near].mean() if near.any() else np.nan, lp=lp))
    return g, m, hn, nk, L, hr, res
if __name__ == '__main__':
    import sys
    for sp in (sys.argv[1:] or SP):
        g, m, hn, nk, L, hr, res = prof(sp, SP[sp], np.round(np.arange(-0.3, 0.71, 0.05), 3))
        print(sp, f"L={L:.2f} headR={hr:.2f}")
        print('  ' + ' '.join(f"{r['t']:+.2f}:{r['rmax']:.2f}/h{r['hw']:.1f}" for r in res if r))
