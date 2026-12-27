"""The lasso's noose lies on the neck, not floating off it, for every species
at the smallest and biggest sizes (Alex, 27 Dec: "the lasso is kind of
floating around the zebra's neck. It's a big zebra.").

Uses the game's own sizing: Lasso.neckOf's radius (noose x size x the
species' scale, at least MIN_NOOSE), the rope's thickness (Lasso: 0.06 + 0.1 x
radius, 0.08..MAX_THICK; the lead rope: 0.2), and half of it added to both
half-axes (Lasso snugR / LeadRopes ROPE_HALF). Checks the gap between the
rope's inside and the neck's surface (tests/noose_gap/gap.py):
  the median gap at most 12% of the neck's radius + 0.03 studs (floating:
  necks aren't ellipses, so some of the outline always stands off),
  the 10th percentile at least -(6% + 0.03) (cutting in),
except where MIN_NOOSE holds a small neck's loop open on purpose, and for
the necks whose cut takes in more than the neck (KEPT below).

    python3 tests/noose_gap/check.py
"""
import os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gap import measure, ellipse, REPO

lasso = open(os.path.join(REPO, 'src', 'client', 'Chase', 'Lasso.luau')).read()
MIN_NOOSE = float(re.search(r'MIN_NOOSE = ([\d.]+)', lasso).group(1))
MAX_THICK = float(re.search(r'MAX_THICK = ([\d.]+)', lasso).group(1))
assert 'local snugR = neckRadius + thick * 0.5' in lasso, 'Lasso.luau sizes the snug noose differently now: update this check'
lead = open(os.path.join(REPO, 'src', 'client', 'Chase', 'LeadRopes.luau')).read()
assert 'd.radius + ROPE_HALF' in lead, 'LeadRopes.luau sizes the noose differently now: update this check'
# The cut takes in more than the neck here, so their hand-set nooses stay:
# the elephant's ears and trunk, the lion's mane, the iguana's dewlap, the
# warthog's cheeks.
KEPT = {'Elephant', 'Lion', 'Iguana', 'Warthog'}
SIZES = (1.0, 12.0)  # an ordinary animal, and the biggest (AnimalInfo.SIZE_ODDS)

failed = 0
rows = []
for sp, f in sorted(measure().items()):
    for size in SIZES:
        s = size * f.scale
        R = max(f.noose * s, MIN_NOOSE)
        for who, thick in (('chase', min(max(0.06 + R * 0.1, 0.08), MAX_THICK)), ('lead', 0.2)):
            A, B = R + thick / 2, R * f.wide + thick / 2
            inner = ellipse(f.th, A, B) - f.r * s - thick / 2
            med, p10 = float(np.median(inner)), float(np.percentile(inner, 10))
            neckR = float(np.median(f.r)) * s
            limit = 0.06 * neckR + 0.03
            loose = 0.12 * neckR + 0.03
            held = f.noose * s < MIN_NOOSE
            bad = []
            if med > loose and not held and sp not in KEPT:
                bad.append(f'floats {med:.2f} > {loose:.2f}')
            if p10 < -limit and sp not in KEPT:
                bad.append(f'cuts in {p10:.2f} < {-limit:.2f}')
            rows.append((sp, size, who, med, p10, limit, held, bad))
            if bad:
                failed += 1
for sp, size, who, med, p10, limit, held, bad in rows:
    if who == 'chase':
        note = ' (MIN_NOOSE)' if held else (' (kept)' if sp in KEPT else '')
        print(f"{'FAIL' if bad else 'ok  '}  {sp:14s} x{size:<4g} gap median {med:+.3f}  p10 {p10:+.3f}  (limit {limit:.3f}){note}  {'; '.join(bad)}")
for sp, size, who, med, p10, limit, held, bad in rows:
    if who == 'lead' and bad:
        print(f"FAIL  {sp:14s} x{size:<4g} lead rope: {'; '.join(bad)}")
print('all ok' if failed == 0 else f'{failed} failed')
sys.exit(1 if failed else 0)
