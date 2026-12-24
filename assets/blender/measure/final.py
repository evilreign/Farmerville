from prof import *
import json
WIN = {"Horse":(0.26,0.36),"Cow":(0.06,0.06),"Cow_Bull":(0.05,0.05),"Sheep":(0.12,0.25),"Goat":(0.05,0.15),
 "Pig":(0.0,0.0),"Pig_Hog":(0.05,0.05),"Buffalo":(-0.05,0.10),"Donkey":(0.37,0.47),"Llama":(0.36,0.45),
 "Chicken":(0.12,0.25),"Duck":(0.12,0.25),"Turkey":(0.02,0.02),"Ostrich":(0.10,0.20),"Emu":(0.18,0.28),
 "Rabbit":(0.35,0.35),"Frog":(1.2,1.4),"Vulture":(0.1,0.3)}
def filt_radius(lp, C, u, v, nb=72, win=5):
    pts = lp.reshape(-1, 3) - C
    # densify segments
    a, b = lp[:, 0] - C, lp[:, 1] - C
    s = np.linspace(0, 1, 6)[:, None, None]
    pts = (a[None] + s * (b - a)[None]).reshape(-1, 3)
    th = np.arctan2(pts @ v, pts @ u); r = np.linalg.norm(pts, axis=1)
    k = ((th + np.pi) / (2*np.pi) * nb).astype(int) % nb
    prof = np.zeros(nb)
    for i in range(nb):
        if (k == i).any(): prof[i] = r[k == i].max()
    # circular median filter
    ext = np.concatenate([prof[-win:], prof, prof[:win]])
    med = np.array([np.median(ext[i:i+2*win+1]) for i in range(nb)])
    return med.max(), prof.max()
def evaluate(sp, var=None):
    var = var if var is not None else SP[sp]
    lo, hi = WIN[sp]
    ts = np.round(np.arange(lo, hi + 1e-9, 0.01), 3)
    SPv = dict(SP); SPv[sp] = var
    import prof as PR; PR.SP[sp] = var
    g, m, hn, nk, L, hr, res = prof(sp, var, ts)
    req = np.array([r['req'] if r else 9 for r in res])
    sm = np.convolve(np.pad(req, 1, mode='edge'), np.ones(3)/3, 'valid')
    r = res[int(np.argmin(sm))]
    C, ax, lp = r['C'], r['ax'], r['lp']
    u, v = basis(ax)
    rf, rraw = filt_radius(lp, C, u, v)
    pts = lp.reshape(-1, 3); dist = np.linalg.norm(pts - C, axis=1)
    R = rf * 1.03
    # clearance: other loops in the plane
    P = m['P']; wid = weld(P); o = C
    others = []
    for l2 in section(P, m['I'], wid, C, ax):
        if l2.shape == lp.shape and np.allclose(l2, lp): continue
        q = l2.reshape(-1, 3); rr = np.linalg.norm(q - C, axis=1)
        others.append((rr.min(), rr.max(), len(l2)))
    # vertices near the ring torus: within tube 0.08R of circle, which bones
    jn = m['jn']; dom = np.array([jn[j] for j in m['J'][np.arange(len(P)), m['W'].argmax(1)]])
    dd = (P - C) @ ax; rad = np.linalg.norm((P - C) - np.outer(dd, ax), axis=1)
    tube = np.hypot(dd, rad - R) < 0.10 * R
    bones = {b: int((dom[tube] == b).sum()) for b in set(dom[tube])}
    # poke-through: vertices whose radial > R within thin slab
    slab = np.abs(dd) < 0.04 * R
    poke = {b: int(((dom == b) & slab & (rad > R) & (rad < 1.5*R)).sum()) for b in set(dom[slab & (rad > R) & (rad < 1.5*R)])}
    H = g.world[g.node('Head')]; inv = np.linalg.inv(H)
    cl = (inv @ np.append(C, 1))[:3]; al = inv[:3, :3] @ ax; al /= np.linalg.norm(al)
    # jaw clearance: distance from ring plane to Jaw joint, and jaw-dominant vertices within ring radius
    jawp = g.world[g.node('Jaw')][:3, 3]
    jaw_in = int(((dom == 'Jaw') & (np.abs(dd) < 0.1*R) & (rad < 1.1*R)).sum())
    return dict(sp=sp, var=var, t=r['t'], s=r['t']*L, L=L, hr=hr, C=C, ax=ax, R=R, Rfull=rraw*1.03, rmean=dist.mean(),
                hn=hn, cl=cl, al=al, others=others, tube=bones, poke=poke, jaw_in=jaw_in, Hscale=np.linalg.norm(H[:3,0]),
                jaw_off=(jawp - C) @ ax)
if __name__ == '__main__':
    out = {}; rows = []
    for sp in WIN:
        e = evaluate(sp); rows.append(e)
        rd = lambda a: [round(float(x), 3) for x in a]
        out[sp] = {"centre": rd(e['cl']), "axis": rd(e['al']), "radius": round(float(e['R']), 3),
                   "radiusMean": round(float(e['rmean']), 3), "restCentre": rd(e['C'] - e['hn']), "restAxis": rd(e['ax']),
                   "radiusFull": round(float(e['Rfull']), 3)}
    json.dump(out, open('/tmp/neck.json', 'w'), indent=1)
    for e in rows:
        print(f"{e['sp']:9s} t={e['t']:+.2f} dist={e['s']:.3f} L={e['L']:.2f} headR={e['hr']:.2f} R={e['R']:.3f} Rfull={e['Rfull']:.3f} rmean={e['rmean']:.3f} R/headR={e['R']/e['hr']:.2f} jawAhead={e['jaw_off']:+.3f} jawIn={e['jaw_in']} others={[(round(a,2),round(b,2)) for a,b,_ in e['others']]} poke={e['poke']} tube={e['tube']} Hs={e['Hscale']:.3f}")
