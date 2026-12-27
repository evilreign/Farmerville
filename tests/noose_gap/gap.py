"""How the lasso's noose lies on each animal's neck.

For every species in src/shared/Animals.luau, cut its .glb (rest pose) across
the neck where the noose sits (neck.base when there is one, else the throat)
and compare the cut's outline with the noose: an ellipse `noose` along the
neck's up direction and `noose * wide` across (swapped when `across`).

    python3 tests/noose_gap/gap.py            print the table
    from gap import measure                  {species: Fit} for check.py / fitting

Fit.out[i] is, for outline point i, how far the noose's ellipse (size 1, no
rope thickness) lies outside the neck's surface in that direction, in studs
(negative: inside it), with Fit.r[i] the surface's distance from the centre
and Fit.th[i] its angle from the noose's long axis.
"""
import os, re, sys, glob
import numpy as np

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'assets', 'blender', 'measure'))
from glb import GLB  # noqa: E402
from slice import weld, section, basis, contains, area_centroid  # noqa: E402


def _vec(t, k):
    m = re.search(r'\b' + k + r' = Vector3\.new\(([^)]*)\)', t)
    return np.array([float(x) for x in m.group(1).split(',')]) if m else None


def _num(t, k):
    m = re.search(r'\b' + k + r' = ([\d.]+)', t)
    return float(m.group(1)) if m else None


def necks(src=None):
    src = src or open(os.path.join(REPO, 'src', 'shared', 'Animals.luau')).read()
    out = {}
    for m in re.finditer(r'\n\t(\w+) = \{\n.*?\n\t\tneck = \{([^\n]*)\},\n', src, re.S):
        out.setdefault(m.group(1), m.group(2))
    return out


def scales(src=None):
    src = src or open(os.path.join(REPO, 'src', 'shared', 'Animals.luau')).read()
    out = {}
    for m in re.finditer(r'\n\t(\w+) = \{\n(.*?)\n\t\}', src, re.S):
        s = re.search(r'\n\t\tscale = ([\d.]+)', m.group(2))
        if s:
            out.setdefault(m.group(1), float(s.group(1)))
    return out


class Fit:
    pass


def measure(only=None):
    res = {}
    sc = scales()
    for sp, t in necks().items():
        if only and sp not in only:
            continue
        fs = sorted(glob.glob(os.path.join(REPO, 'assets', 'Animals', sp + '_*.glb')))
        if not fs:
            continue
        g = GLB(fs[0]); m = g.mesh(); P, I = m['P'], m['I']; wid = weld(P)
        base = re.search(r'base = \{(.*?)\}\s*$', t)
        f = Fit(); f.species = sp; f.scale = sc.get(sp, 1.0)
        if base:
            bt = base.group(1); bone = re.search(r'bone = "(\w+)"', bt).group(1)
            c = g.world[g.node(bone)][:3, 3] + _vec(bt, 'restCentre'); ax = _vec(bt, 'restAxis')
            f.noose = _num(bt, 'noose'); f.wide = _num(bt, 'wide') or 1; across = 'across = true' in bt; f.kind = 'base'
        else:
            c = g.world[g.node('Head')][:3, 3] + _vec(t, 'restCentre'); ax = _vec(t, 'restAxis')
            f.noose = _num(t, 'noose'); f.wide = _num(t, 'wide') or 1; across = 'across = true' in t; f.kind = 'throat'
        if f.wide >= 0.85:
            f.wide = 1.0  # as Lasso.neckOf rounds it
        ax = ax / np.linalg.norm(ax)
        u, v = basis(ax); best = None
        for lp in section(P, I, wid, c, ax):
            if contains(lp, c, u, v):
                ar, _ = area_centroid(lp, c, u, v)
                if best is None or ar > best[0]:
                    best = (ar, lp)
        if best is None:
            continue
        q = best[1].reshape(-1, 3) - c
        up = np.array([0, 1., 0]); up = up - ax * (up @ ax); up /= np.linalg.norm(up); ac = np.cross(ax, up)
        if across:
            up, ac = ac, up
        a, b = q @ up, q @ ac
        f.r = np.hypot(a, b); f.th = np.arctan2(b, a)
        f.out = ellipse(f.th, f.noose, f.noose * f.wide) - f.r
        res[sp] = f
    return res


def ellipse(th, A, B):
    return 1 / np.sqrt((np.cos(th) / A) ** 2 + (np.sin(th) / B) ** 2)


if __name__ == '__main__':
    for sp, f in sorted(measure().items()):
        print(f"{sp:14s} {f.kind:6s} noose {f.noose:.3f} wide {f.wide:.2f}  outside by: p10 {np.percentile(f.out, 10):+.3f} median {np.median(f.out):+.3f}")
