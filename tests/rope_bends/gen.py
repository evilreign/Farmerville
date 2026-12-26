"""Scenarios for the rope bend check (run.sh): every animal, sizes 1 and 2.65, the
player 6 and 12 studs away, in front (0 and 50 degrees off the nose: the tug
turn) and behind (the animal pulling away; skipped where that would put the
player under it), at rest, head hung (Exhausted) and
head tossed (Struggle). Geometry from assets/Animals/*.glb and the neck data in
src/shared/Animals.luau; the rope is shaped by the game's own RopeShape (check.luau)."""
import sys, os, re, json, glob, math
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'assets', 'blender', 'measure'))
import numpy as np
from glb import GLB

src = open(os.path.join(ROOT, 'src', 'shared', 'Animals.luau')).read()
def vec(txt, key):
    m = re.search(r'\b' + key + r' = Vector3\.new\(([^)]*)\)', txt)
    return np.array([float(x) for x in m.group(1).split(',')]) if m else None
def num(txt, key):
    m = re.search(r'\b' + key + r' = ([\d.]+)', txt)
    return float(m.group(1)) if m else None
necks = {}
for m in re.finditer(r'\n\t(\w+) = \{\n.*?\n\t\tneck = \{([^\n]*)\},\n', src, re.S):
    necks.setdefault(m.group(1), m.group(2))
for m in re.finditer(r'\n\t(\w+) = \{ centre = ([^\n]*)\},\n', src):
    necks[m.group(1)] = 'centre = ' + m.group(2)

BODY = dict(W=0.9, H=0.65, L=0.85, DROP=0.1)
def rot_about(p, pivot, axis, ang):
    axis = axis / np.linalg.norm(axis); v = p - pivot
    c, s = math.cos(ang), math.sin(ang)
    return pivot + v * c + np.cross(axis, v) * s + axis * (axis @ v) * (1 - c)

files = sorted(glob.glob(os.path.join(ROOT, 'assets', 'Animals', '*.glb')))
picked = {}
for f in files:
    b = os.path.basename(f)[:-4]; sp = b.split('_')[0]
    picked.setdefault(sp, b)
for v in ('Cow_Bull', 'Pig_Hog', 'Lion_Lioness'):
    if os.path.exists(os.path.join(ROOT, 'assets', 'Animals', v + '.glb')): picked[v] = v
out = []
for sp, b in picked.items():
    txt = necks.get(sp)
    if not txt: continue
    g = GLB(os.path.join(ROOT, 'assets', 'Animals', b + '.glb')); m = g.mesh(); P = m['P']
    names = g.names
    if 'Head' not in names: continue
    J = lambda n: g.world[g.node(n)][:3, 3]
    hj = np.array([n in ('Head', 'Jaw') for n in m['jn']])
    hw = (m['W'] * hj[m['J']]).sum(1)
    nose = P[hw > 0.5][:, 2].min() if (hw > 0.5).any() else P[:, 2].min()
    lo, hi = P.min(0), P.max(0)
    bc = (lo + hi) / 2; half = (hi - lo) / 2
    bc = bc - np.array([0, (hi - lo)[1] * BODY['DROP'], 0])
    radii = half * np.array([BODY['W'], BODY['H'], BODY['L']])
    base = re.search(r'base = \{(.*?)\}\s*$', txt)
    if base:
        bt = base.group(1)
        bone = re.search(r'bone = "(\w+)"', bt).group(1)
        C = J(bone) + vec(bt, 'restCentre'); ax = vec(bt, 'restAxis'); R = num(bt, 'noose'); wide = num(bt, 'wide') or 1
        if wide >= 0.85: wide = 1
        across = 'across = true' in bt
        hb = vec(bt, 'head'); head = J('Head') + hb if hb is not None else None; headR = num(bt, 'headRadius') or 0
        follows = 'neck'
    else:
        C = J('Head') + vec(txt, 'restCentre'); ax = vec(txt, 'restAxis'); R = num(txt, 'noose') or num(txt, 'radius') * 1.1
        wide, across, head, headR, follows = 1, False, None, 0, 'head'
    ax = ax / np.linalg.norm(ax)
    neckJ = J('Neck') if 'Neck' in names else J('Head')
    lat = np.array([1., 0, 0])
    for pose, pitch, yaw in (('rest', 0, 0), ('exhausted', -45, 0), ('struggle', 25, 20)):
        def move(p):
            q = rot_about(p, neckJ, lat, math.radians(pitch))
            return rot_about(q, neckJ, np.array([0, 1., 0]), math.radians(yaw))
        Cp, axp = move(C), move(C + ax) - move(C)
        hp_ = move(head) if head is not None else None
        for size in (1.0, 2.65):
            for dist in (6, 12):
                for side, ang in (('front', 0), ('front', 50), ('behind', 0), ('behind', 50)):
                    a = math.radians(ang)
                    if side == 'front':
                        d = np.array([math.sin(a), 0, -math.cos(a)])
                        start = np.array([0, 0, nose * size])
                    else:
                        d = np.array([math.sin(a), 0, math.cos(a)])
                        start = np.array([Cp[0] * size, 0, Cp[2] * size])
                    hand = start + d * dist; hand[1] = 3.0
                    lb = (hand - bc * size) / (radii * size)
                    if side == 'behind' and lb[0] ** 2 + lb[2] ** 2 < 1.4 ** 2:
                        continue  # the player would be standing under the animal
                    out.append(dict(animal=sp, pose=pose, size=size, dist=dist, side=side, angle=ang,
                        hand=hand.tolist(), centre=(Cp * size).tolist(), axis=axp.tolist(), noose=R * size, wide=wide, across=across,
                        head=(hp_ * size).tolist() if hp_ is not None else None, headR=headR * size,
                        body=(bc * size).tolist(), radii=(radii * size).tolist(), base=bool(base)))
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else '/tmp/rope_scenarios.json', 'w'))
print(len(out), 'scenarios,', len(picked), 'animals')
