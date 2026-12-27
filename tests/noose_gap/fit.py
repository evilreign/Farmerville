"""Refit every noose in src/shared/Animals.luau so it lies on the neck.

For each species: the ellipse (half-axis `noose` along the neck's up, `wide`
times that across, or the other way round with `across`) whose outline is
outside the neck's surface at 90% of the cut's points (the other 10%: a fold
the rope sinks into), with the smallest median gap. Round (wide 1) unless an
oval halves the gap: a round noose keeps the loop piece with its knot. Never
looser than before. The game adds half the rope's thickness on top (Lasso,
LeadRopes), so the rope's inside then touches the neck at any size.

    python3 tests/noose_gap/fit.py       rewrites the nooses, prints old -> new
"""
import os, re
import numpy as np
from gap import measure, necks, REPO, ellipse

KEPT = {'Elephant', 'Lion', 'Iguana', 'Warthog'}  # the cut takes in more than the neck (check.py)
PATH = os.path.join(REPO, 'src', 'shared', 'Animals.luau')
src = open(PATH).read()


def fit_k(e1, r, stat):
    lo, hi = 0.02, 5.0
    for _ in range(60):
        k = (lo + hi) / 2
        if stat(k * e1 - r) > 0:
            hi = k
        else:
            lo = k
    return hi


def set_field(t, key, value):
    if value is None:
        return re.sub(r',\s*' + key + r' = [\w.]+', '', t)
    if re.search(r'\b' + key + r' = ', t):
        return re.sub(r'\b' + key + r' = [\w.]+', f'{key} = {value}', t, count=1)
    return re.sub(r'(\bnoose = [\d.]+)', r'\1, ' + f'{key} = {value}', t, count=1)


p10 = lambda x: np.percentile(x, 10)
for sp, t in necks(src).items():
    f = measure([sp]).get(sp)
    if not f or sp in KEPT:
        continue
    # back to the cut's own angles (gap.py turned them for `across`)
    across0 = ('across = true' in (re.search(r'base = \{(.*?)\}\s*$', t).group(1) if f.kind == 'base' else t.partition('base = {')[0]))
    th0 = f.th + (np.pi / 2 if across0 else 0)
    best = None
    for across in (False, True):
        th = th0 - (np.pi / 2 if across else 0)
        for wide in [1.0] + [round(w, 2) for w in np.arange(0.80, 0.49, -0.05)]:  # 0.85 and up count as round (Lasso)
            e1 = ellipse(th, 1.0, wide)
            k = fit_k(e1, f.r, p10)
            med = float(np.median(k * e1 - f.r))
            cand = (med, k, wide, across)
            if wide == 1.0 and not across:
                round_ = cand
            if best is None or med < best[0]:
                best = cand
    pick = best if best[0] < round_[0] * 0.5 else round_
    if f.wide < 1:
        # Already an oval, fitted by eye on renders (PR 315, the base-of-neck
        # ovals): keep its shape, only its size is refitted.
        th = th0 - (np.pi / 2 if across0 else 0)
        e1 = ellipse(th, 1.0, f.wide)
        k = fit_k(e1, f.r, p10)
        pick = (float(np.median(k * e1 - f.r)), k, f.wide, across0)
    med, k, wide, across = pick
    if wide == (f.wide if f.wide < 1 else 1.0) and across == (across0 and f.wide < 1):
        k = min(k, f.noose)  # the same shape: never looser
    if np.median(f.out) < 0:  # mostly inside the neck now (the baboon): out onto it
        th = th0 - (np.pi / 2 if across else 0)
        k = max(k, fit_k(ellipse(th, 1.0, wide), f.r, p10))
    new = round(k, 3)
    w = None if wide >= 1 else f'{wide:.2f}'
    a = 'true' if across else None
    if f.kind == 'base':
        bt = re.search(r'base = \{(.*?)\}\s*$', t).group(1)
        nbt = set_field(set_field(set_field(bt, 'noose', f'{new:.3f}'), 'wide', w), 'across', a)
        nt = t.replace(bt, nbt)
    else:
        head, sep, rest = t.partition('base = {')
        nt = set_field(set_field(set_field(head, 'noose', f'{new:.3f}'), 'wide', w), 'across', a) + sep + rest
    i = src.find('\n\t' + sp + ' = {')
    j = src.find(t, i)
    src = src[:j] + nt + src[j + len(t):]
    print(f'{sp:14s} {f.kind:6s} {f.noose:.3f} wide {f.wide:.2f}{" across" if across0 else ""} -> {new:.3f} wide {wide:.2f}{" across" if across else ""}')
open(PATH, 'w').write(src)
