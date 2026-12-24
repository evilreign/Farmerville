import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice import *
import numpy as np
def load(f):
    g = GLB(f); m = g.mesh()
    names = g.names
    necks = [n for n in ('Neck3','Neck2','Neck') if n in names]
    hn = g.world[g.node('Head')][:3,3]; nk = g.world[g.node(necks[0])][:3,3]
    return g, m, hn, nk, necks
def scan(f, ts=np.linspace(-0.3, 0.9, 25), verbose=True):
    g, m, hn, nk, necks = load(f)
    P, I = m['P'], m['I']; wid = weld(P)
    ax = hn - nk; L = np.linalg.norm(ax); ax /= L
    u, v = basis(ax)
    out = []
    for t in ts:
        o = hn - t * L * ax
        loops = section(P, I, wid, o, ax)
        enc = []
        for lp in loops:
            if contains(lp, o, u, v):
                ar, c = area_centroid(lp, o, u, v)
                enc.append((ar, c, lp))
        if not enc:
            out.append((t, None)); continue
        ar, c, lp = max(enc, key=lambda e: e[0])
        C = o + c[0] * u + c[1] * v
        pts = lp.reshape(-1, 3)
        r = np.linalg.norm(pts - C, axis=1)
        # extents in plane: up-ish (v) and side (u)
        out.append((t, dict(C=C, rmax=r.max(), rmean=r.mean(), area=ar, n=len(lp), nloops=len(loops), nenc=len(enc), req=np.sqrt(ar/np.pi))))
        if verbose:
            print(f" t={t:+.2f} loops={len(loops)} enc={len(enc)} area={ar:.3f} req={np.sqrt(ar/np.pi):.3f} rmax={r.max():.3f} rmean={r.mean():.3f} C-o(u,v)={np.round(c,3)}")
    return g, m, hn, nk, L, ax, out
if __name__ == '__main__':
    for f in sys.argv[1:]:
        print(f)
        scan(f)
