"""Where a rider sits on an animal's back (Shared/Config/AnimalSeats.luau).

    cd assets/blender/measure
    python3 seat.py            # prints one line per species, to paste in there
    python3 seat.py -v Horse   # its back, stud by stud

The seat is the top of the back, over the spine, SHARE of the way from the hips to where the
neck (or the head) begins. Its height is the middle of what it does in the gait that holds it lowest, and
`bob` what each gait does from there: `up` higher, and up and down `times` a loop, `studs` either way, starting
at `phase`. The rider's root is fixed to the animal and doesn't move with it, so Mount_Lift and Mount_Bob
do (assets/animation/mount_r15.py). All in studs at size 1, from the pivot Animals.build gives it: the middle
of its footprint, on the ground, -Z ahead.

`behind` has the same for three places further back, up to the last one a passenger can sit on (REAR).

`fits` is the size up to which a rider's legs go round it in Mount_Close, Mount_Round and Mount_Broad:
the middle of a leg may go SINK studs under its skin, no more. Any bigger, and it takes Mount_Front.
"""
import base64
import glob
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'animation'))
import numpy as np
import mount_r15 as mount
from glb import GLB, quat_mat

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
FILES = os.path.join(ROOT, 'assets', 'Animals', 'Combined')
CLIPS = os.path.join(ROOT, 'src', 'server', 'AnimalClipData')
SHARE = 0.5
GAITS = ('Idle', 'Walk', 'Run', 'Flee')
SINK = 0.05  # the middle of a leg 1 stud thick, under its skin
SMALLEST = 0.1  # size to look at
REAR = 1.4  # the last place on its back, times the way from the seat to the hips
WIDEST = 2.2  # studs, half an animal that anybody can straddle
SHARES = dict.fromkeys(['Baboon', 'Chicken', 'Emu', 'Flamingo', 'Gazelle', 'Macaque', 'Turkey', 'Vulture'], 0.3)  # or the rider sits on the neck
SKIP = {'BabyCrocodile', 'Anaconda', 'KingCobra'}  # not in the game, and no back to sit on


def mat(v):
    m = np.eye(4)
    q = np.array(v[3:7], float)
    m[:3, :3] = quat_mat(q / np.linalg.norm(q))
    m[:3, 3] = v[:3]
    return m


def clip(species, name):
    """-> per frame { bone: what it does to the skin at rest }"""
    b = base64.b64decode(open(os.path.join(CLIPS, species, name + '.txt')).read())
    fps, frames, _, count = struct.unpack_from('<HHBB', b, 4)
    o, bones = 10, []
    for _ in range(count):
        n = b[o]; nm = b[o + 1:o + 1 + n].decode(); o += 1 + n
        parent = struct.unpack_from('<b', b, o)[0]; o += 1
        rest = mat(struct.unpack_from('<7f', b, o)); o += 28
        bones.append((nm, parent, rest, b[o])); o += 1
    top = mat(struct.unpack_from('<7f', b, o)); o += 28
    out = []
    for _ in range(frames):
        world = []
        for nm, parent, rest, moves in bones:
            m = rest
            if moves:
                v = struct.unpack_from('<7h', b, o); o += 14
                m = mat([x / 1000 for x in v[:3]] + [x / 32767 for x in v[3:]])
            world.append((world[parent] if parent >= 0 else top) @ m)
        out.append({bones[i][0]: w for i, w in enumerate(world)})
    # What each bone did from its own rest: like Roblox (Shared/AnimalClipBuilder), whatever
    # way the bones of a newer .glb are turned.
    rest = []
    for nm, parent, r, moves in bones:
        rest.append((rest[parent] if parent >= 0 else top) @ r)
    back = {bones[i][0]: np.linalg.inv(r) for i, r in enumerate(rest)}
    return [{n: w @ back[n] for n, w in f.items()} for f in out], fps


class Animal:
    def __init__(self, name):
        self.name, self.species = name, name.split('_')[0]
        g = self.g = GLB(os.path.join(FILES, name + '.glb'))
        m = self.m = g.mesh()
        self.joint = {n: g.world[g.node(n)] for n in m['jn']}
        P = m['P']
        ahead = self.joint['Head'][2, 3] - self.joint['Hips'][2, 3]
        lo, hi = P.min(0), P.max(0)
        # to the game's axes: -z ahead, pivot under the middle
        s = -np.sign(ahead)
        self.to = np.diag([s, 1, s, 1.0])
        self.to[:3, 3] = [-s * (lo[0] + hi[0]) / 2, -lo[1], -s * (lo[2] + hi[2]) / 2]
        self.size = hi - lo
        self.rest = self.game(P)

    def game(self, P):
        return P @ self.to[:3, :3].T + self.to[:3, 3]

    def at(self, bone):
        return (self.to @ self.joint[bone])[:3, 3]

    def posed(self, world):  # one frame of clip()
        m, out = self.m, np.zeros_like(self.m['P'])
        P = np.c_[m['P'], np.ones(len(m['P']))]
        skin = np.array([world[n] for n in m['jn']])
        for k in range(m['J'].shape[1]):
            out += m['W'][:, k:k + 1] * np.einsum('nij,nj->ni', skin[m['J'][:, k]], P)[:, :3]
        return self.game(out)

    def seat(self):
        """-> z, height at rest, vertex indices round the seat"""
        hips, front = self.at('Hips')[2], self.at('Neck' if 'Neck' in self.joint else 'Head')[2]
        z = hips + (front - hips) * SHARES.get(self.name, SHARES.get(self.species, SHARE))
        return z, self.height(self.rest, z)

    def height(self, P, z):
        """Top of the back at z: triangles cut by the vertical line x = 0, averaged over a rider's seat."""
        out = []
        for dz in (-0.25, 0, 0.25):
            t = self.top(P, 0.0, z + dz)
            if t is not None:
                out.append(t)
        return float(np.mean(out)) if out else float('nan')

    def top(self, P, x, z):
        T = P[self.m['I']]
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        d = np.where(abs(d) < 1e-12, np.nan, d)
        u = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
        v = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
        w = 1 - u - v
        ok = (u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6)
        return float((u * a[:, 1] + v * b[:, 1] + w * c[:, 1])[ok].max()) if ok.any() else None

    def half_width(self, z, y):
        """Half its width at z, from y down to a leg's length under it."""
        P = self.rest
        near = (abs(P[:, 2] - z) < 0.12 * self.size[2]) & (P[:, 1] < y) & (P[:, 1] > y - 1.6)
        return float(abs(P[near, 0]).max()) if near.any() else 0.0

    def side(self, z, y):
        """How far its body goes out to the side at this height and place."""
        T = self.rest[self.m['I']].reshape(-1, 3, 3)
        A = np.concatenate([T[:, 0], T[:, 1], T[:, 2]])
        B = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
        cut = (A[:, 2] - z) * (B[:, 2] - z) < 0
        t = (z - A[cut, 2]) / (B[cut, 2] - A[cut, 2])
        p = (A[cut] + t[:, None] * (B[cut] - A[cut]))[:, :2]  # two ends for each triangle cut
        n = len(T)
        of = np.nonzero(cut)[0] % n
        p = p[np.argsort(of, kind='stable')].reshape(-1, 2, 2)
        a, b = p[:, 0], p[:, 1]
        hit = (a[:, 1] - y) * (b[:, 1] - y) < 0
        a, b = a[hit], b[hit]
        x = a[:, 0] + (y - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
        return float(abs(x).max()) if len(x) else 0.0

    def fits(self, legs, z, top):
        """The biggest size a rider's legs still go round it, posed as mount.LEGS[legs]."""
        knee, ankle = (np.array(v) - (0, 2, 0) for v in mount.leg(legs))
        hip = np.array([0.5, 0, 0])
        points = [hip + (knee - hip) * t for t in (0.7, 1)] + [knee + (ankle - knee) * t for t in (0.25, 0.5, 0.75, 1)]

        def sunk(size):
            worst = -9.0
            for p in points:
                y, at = top + p[1] / size, z + p[2] / size
                over = self.top(self.rest, p[0] / size, at)
                up, out = ((over or 0) - y) * size, self.side(at, y) * size - p[0]
                if up > 0 and out > 0:
                    worst = max(worst, up * out / math.hypot(up, out))  # about how far to the skin
            return worst
        size, biggest = SMALLEST, WIDEST / self.half_width(z, top)
        while size < biggest and sunk(size) <= SINK:
            size *= 1.03
        return size


def wave(h, only=None):
    """The bounce that fits one loop best: h = mid + studs * sin(2 pi (times * t + phase))."""
    n = len(h)
    best = None
    for times in (only,) if only else (1, 2, 3):
        c = np.fft.fft(h)[times] * 2 / n
        studs, angle = abs(c), np.angle(c) + math.pi / 2  # cos -> sin
        if best is None or studs > best[0]:
            best = (studs, times, (angle / (2 * math.pi)) % 1)
    studs, times, phase = best
    fit = np.mean(h) + studs * np.sin(2 * math.pi * (times * np.arange(n) / n + phase))
    return studs, times, phase, float(abs(h - fit).max())


def measure(name):
    a = Animal(name)
    z, rest = a.seat()
    long = (a.at('Hips')[2] - z) * REAR
    places = [z + long * k / 3 for k in range(4)]
    gaits = [{} for _ in places]
    for c in GAITS:
        frames, _ = clip(a.species, c)
        posed = [a.posed(f) for f in frames[:-1]]  # the last one is the first again
        for g, at in zip(gaits, places):
            h = np.array([a.height(p, at) for p in posed])
            # All of its back at one beat, so that the game can take what is between two places.
            g[c] = wave(h, gaits[0][c][1] if g is not gaits[0] else None) + (float(np.mean(h)),)
    out = []
    for g, at in zip(gaits, places):
        top = a.height(a.rest, at)
        fits = [a.fits(legs, at, top) for legs in mount.LEGS]
        out.append((at, min(w[4] for w in g.values()), g, [max(fits[:i + 1]) for i in range(3)]))
    return a, z, rest, out[0][1], a.half_width(z, rest), gaits[0], out[0][3], out[1:]


def row(z, low, gaits, fits, half=None):
    moves = ', '.join(f'{c} = {{ up = {w[4] - low:.3f}, studs = {w[0]:.3f}, times = {w[1]}, phase = {w[2]:.2f} }}' for c, w in gaits.items())
    sizes = ', '.join(f'{f:.2f}' for f in fits)
    wide = f'half = {half:.2f}, ' if half is not None else ''
    return f'height = {low:.3f}, z = {z:.2f}, {wide}fits = {{ {sizes} }}, bob = {{ {moves} }}'


if __name__ == '__main__':
    args = sys.argv[1:]
    verbose = '-v' in args
    names = [x for x in args if x != '-v'] or sorted(os.path.basename(p)[:-4] for p in glob.glob(FILES + '/*.glb'))
    for name in names:
        if name.split('_')[0] in SKIP:
            continue
        a, z, rest, low, half, gaits, fits, behind = measure(name)
        print(f'\t{name} = {{ {row(z, low, gaits, fits, half)}, behind = {{')
        for at, height, g, sizes in behind:
            print(f'\t\t{{ {row(at, height, g, sizes)} }},')
        print('\t} },')
        if verbose:
            print(f"   rest {rest:.2f}, off by " + ', '.join(f'{c} {w[3]:.2f} (mid {w[4]:.2f})' for c, w in gaits.items())
                  + f" | tall {a.size[1]:.1f} long {a.size[2]:.1f} hips {a.at('Hips')[2]:.2f} head {a.at('Head')[2]:.2f}")
            for q in np.linspace(a.rest[:, 2].min(), a.rest[:, 2].max(), 24) if len(names) == 1 else ():
                t = a.top(a.rest, 0.0, q)
                print(f'   {q:6.2f} {t if t is None else round(t, 2)}')
