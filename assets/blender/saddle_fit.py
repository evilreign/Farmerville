"""Fits a saddle to the back of every animal that can be ridden: the shape under it.

saddles.py builds the meshes on what this measures. Everything is in the game's axes (as measure/seat.py):
studs at size 1, from the middle of the animal's footprint on the ground, -Z ahead, +X to its right.

A saddle is one stiff thing. It goes along with the bones under it (`BONES`, weighted as the skin under it is:
client Tack.luau does the same sum), and the skin still swells and folds against it. So its underside isn't the
skin at rest but the furthest that skin comes out, seen from the saddle, in any gait: it never comes through.
"""
import math
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "measure"))
import seat as S  # noqa: E402

BODY = ("Hips", "Spine", "Spine2", "Chest", "Hump", "Tail1", "Tail2")  # what a saddle hangs on
FRAMES = 7  # of each gait
SWELL = 0.16  # of half its width: the skin may push a saddle out this far, no further (a wing, a raised knee)
RAYS = 73  # round the body, from one side of its belly up over the back to the other side
ANGLES = np.linspace(-math.pi, math.pi, RAYS)
STATIONS = 17

FLEX = 0.2  # of half its width: where its back bends further than this from a stiff saddle, there is none for passengers

# What is out of the ordinary. bench: False for no room for passengers. long, wide: times the usual; back, front: at most so many studs from the rider; bones: hangs on only these
# hang: hung on a steep back: how high, how far back, and how many degrees the back leans there
# ridge: its spikes are only along the middle, so the cover gets thinner down the sides
# cover: thick enough to hide spikes that stick out this far, times half its width
SHAPE = {
    "Stegosaurus": {"bench": False}, "Spinosaurus": {"bench": False},  # on their towers
    "Kentrosaurus": {"long": 0.55, "bench": False},  # between two pairs of spikes
    "Ankylosaurus": {"wide": 0.8, "cover": 0.13}, "Giganotosaurus": {"cover": 0.52, "ridge": True},
    "Frog": {"long": 0.8, "back": 0.45, "wide": 0.85}, "TreeFrog": {"long": 0.8, "back": 0.5, "wide": 0.85},
    "Turkey": {"back": 0.32, "front": 0.75, "bones": ("Hips", "Spine")}, "Lemur": {"long": 0.85}, "Rabbit": {"long": 0.85},
    "Chicken": {"back": 0.36, "wide": 0.85}, "Duck": {"back": 0.42, "wide": 0.85}, "Toucan": {"wide": 0.7}, "Pteranodon": {"long": 0.75},
    "Yeti": {"long": 0.5, "wide": 0.62, "hang": (7.75, 1.4, 62)}, "Pulmonoscorpius": {"wide": 0.75}, "Sloth": {"wide": 0.8}, "Iguana": {"wide": 0.8},
}


def rigid(m):
    u, _, vt = np.linalg.svd(m[:3, :3])
    out = m.copy()
    out[:3, :3] = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt
    return out


def blend(mats, weights, at):
    """The bones' moves mixed: turned by the mean turn, with the point `at` where they take it on average."""
    m = sum(w * k for w, k in zip(weights, mats))
    r = rigid(m)
    p = (m @ np.r_[at, 1])[:3]
    r[:3, 3] = p - r[:3, :3] @ at
    return r


def bones_under(a, z, top, only=BODY):
    m, k = a.m, S.patch(a, z, top)
    share = {}
    for j in range(m["J"].shape[1]):
        for b, w in zip(m["J"][k, j], m["W"][k, j]):
            share[m["jn"][b]] = share.get(m["jn"][b], 0) + w
    kept = sorted(((w, b) for b, w in share.items() if b in only), reverse=True)[:3]
    if not kept:
        kept = [(1.0, "Spine")]
    kept = [(w, b) for w, b in kept if w > 0.08 * kept[0][0]]
    total = sum(w for w, _ in kept)
    return [(b, w / total) for w, b in kept]


def slice_radii(A, B, C, z, cy):
    """How far out the skin is at each of ANGLES (0 = up, + = to the right) round (0, cy) at z; nan: nothing there."""
    out = np.full(RAYS, np.nan)
    near = (np.minimum(np.minimum(A[:, 2], B[:, 2]), C[:, 2]) < z) & (np.maximum(np.maximum(A[:, 2], B[:, 2]), C[:, 2]) > z)
    A, B, C = A[near], B[near], C[near]
    pts = []
    for p, q in ((A, B), (B, C), (C, A)):
        cut = (p[:, 2] - z) * (q[:, 2] - z) < 0
        d = np.where(cut, q[:, 2] - p[:, 2], 1.0)
        t = (z - p[:, 2]) / d
        pts.append((cut, p[:, :2] + t[:, None] * (q[:, :2] - p[:, :2])))
    e, f = [], []
    for (c1, p1), (c2, p2) in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[0])):
        both = c1 & c2
        e.append(p1[both])
        f.append(p2[both])
    e, f = np.concatenate(e) - (0, cy), np.concatenate(f) - (0, cy)
    if not len(e):
        return out
    dx, dy = np.sin(ANGLES)[:, None], np.cos(ANGLES)[:, None]
    ce, cf = dx * e[:, 1] - dy * e[:, 0], dx * f[:, 1] - dy * f[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = ce / (ce - cf)
        r = (e[:, 0] + t * (f[:, 0] - e[:, 0])) * dx + (e[:, 1] + t * (f[:, 1] - e[:, 1])) * dy
    r = np.where((ce * cf <= 0) & (r > 0), r, -1.0).max(1)
    return np.where(r > 0, r, np.nan)


def smooth(r, across, along):
    def once(v, axis):
        n = v.shape[axis]
        i = np.arange(n)
        return 0.25 * np.take(v, np.maximum(i - 1, 0), axis) + 0.5 * v + 0.25 * np.take(v, np.minimum(i + 1, n - 1), axis)
    for _ in range(along):
        r = once(r, 0)
    for _ in range(across):
        r = once(r, 1)
    return r


def opened(r, across=5, along=3):
    """Without what is narrow and sticks out: spikes, plates, tufts. Those come through a saddle, they don't lift it."""
    def slide(v, axis, n, best):
        return best([np.take(v, np.clip(np.arange(v.shape[axis]) + d, 0, v.shape[axis] - 1), axis) for d in range(-(n // 2), n // 2 + 1)], axis=0)
    low = r
    for axis, n in ((0, along), (1, across)):
        low = slide(low, axis, n, np.min)
    for axis, n in ((0, along), (1, across)):
        low = slide(low, axis, n, np.max)
    return np.minimum(low, r)


def fill(r):
    """Holes: from the rays beside them, or the stations."""
    r = r.copy()
    for row in r:
        bad = np.isnan(row)
        if bad.any() and not bad.all():
            row[bad] = np.interp(ANGLES[bad], ANGLES[~bad], row[~bad], period=2 * math.pi)
    for i in range(len(r)):
        if np.isnan(r[i]).any():
            good = [k for k in range(len(r)) if not np.isnan(r[k]).any()]
            r[i] = r[min(good, key=lambda k: abs(k - i))]
    return r


class Fit:
    def __init__(self, name):
        a = self.a = S.Animal(name)
        self.name = name
        more = SHAPE.get(name, SHAPE.get(a.species, {}))
        self.more = more
        self.z, self.top = a.seat()
        self.lean = np.eye(4)  # from the animal's axes to those everything here is in: its back is level in them
        if "hang" in more:
            y, z, degrees = more["hang"]
            c, n = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            turn, at = np.array([[1, 0, 0], [0, c, n], [0, -n, c]]), np.array([0, y, z])
            self.lean[:3, :3], self.lean[:3, 3] = turn, at - turn @ at
            a.to = self.lean @ a.to
            a.rest = a.trunk = a.game(a.m["P"])
            self.z, self.top = z, a.height(a.rest, z)
        self.half = a.half_width(self.z, self.top)
        self.wide = self.half * more.get("wide", 1)  # what its width goes by
        self.bones = bones_under(a, self.z, self.top, more.get("bones", BODY))
        self.anchor = np.array([0, self.top, self.z])
        self.extent()
        self.poses = self.seen_from()
        self.end = self.bench()  # of the part for passengers, or `back`
        self.envelope()

    def extent(self):
        """How long it may be: as far as the back goes on without rising into a neck or a plate, or falling away."""
        a, half = self.a, self.half
        # On a small one a rider only gets when it has grown: then its saddle needs less of its back.
        self.long = (0.8 * half + 0.36 / max(1, 2 / self.top)) * self.more.get("long", 1)
        room = 0.3 * half
        def reach(way, most):
            d, good = 0.0, 0.0
            while d < most and d - good < 0.35 * half:  # over a spike and on
                d += 0.05
                h = a.height(a.rest, self.z + way * d)
                if not math.isnan(h) and abs(h - self.top) <= room + 0.25 * d:
                    good = d
            return min(good, most)
        least = 0.62 * self.long
        self.front = self.z - min(max(reach(-1, self.long), least), self.more.get("front", 99))
        self.back = self.z + min(max(reach(1, self.long), least), self.more.get("back", 99))

    def seen_from(self):
        """Its skin in every gait, as the saddle sees it."""
        a = self.a
        to, back, out = a.to, np.linalg.inv(a.to), []
        for c in S.GAITS:
            frames, _ = S.clip(a.species, S.STILL.get(a.species, c) if c == "Idle" else c)
            for i in np.unique(np.linspace(0, len(frames) - 2, FRAMES).astype(int)):
                f = frames[i]
                move = blend([to @ f[b] @ back for b, _ in self.bones], [w for _, w in self.bones], self.anchor)
                out.append((a.posed(f) - move[:3, 3]) @ move[:3, :3])
        return out

    def bench(self):
        """How far back passengers can sit: as far as its back is one (seat.py), and stays put under a stiff saddle."""
        a = self.a
        if "hang" in self.more or not self.more.get("bench", True):
            return self.back
        q, far = self.back, a.rear(self.z) + 0.3
        while q + 0.1 <= far:
            # In the middle and beside it: a crest or a mane that slides past doesn't count.
            level = lambda P: np.array([h if h is not None else np.nan for h in (a.top(P, x * self.half, q + 0.1) for x in (-0.3, 0, 0.3))])  # noqa: E731
            rest = level(a.rest)
            if np.isnan(rest).all() or max(np.nanmedian(abs(level(P) - rest)) for P in self.poses[::2]) > FLEX * self.half:
                break
            q += 0.1
        return q if q - self.back > 0.25 * (self.back - self.front) else self.back

    def envelope(self):
        a, m = self.a, self.a.m
        bone = np.array(m["jn"])[m["J"][np.arange(len(m["J"])), m["W"].argmax(1)]].astype(str)
        limb = np.char.startswith(bone, "Leg") | np.char.startswith(bone, "Wing") | np.char.startswith(bone, "Arm") | np.isin(bone, ("Head", "Jaw"))
        held = [b for b, _ in self.bones]
        for loose in ("Ear", "Tail", "Horn", "Mane", "Sting", "Claw", "Tongue", "Throat"):
            limb |= np.char.startswith(bone, loose) & ~np.isin(bone, held)
        far = np.char.endswith(bone, "Lower") | np.char.endswith(bone, "Foot")
        I = m["I"]
        trunk = I[~limb[I].any(1)]
        whole = I[~(far | (limb & ~np.char.startswith(bone, "Leg") & ~np.char.startswith(bone, "Wing")))[I].any(1)]
        pad = 0.12 * (self.back - self.front)
        self.zs = self.front - pad + (self.back - self.front + 2 * pad) / (STATIONS - 1) * np.arange(STATIONS)
        if self.end > self.back:
            self.zs = np.arange(self.zs[0], self.end + pad + self.zs[1] - self.zs[0], self.zs[1] - self.zs[0])
        tops = np.array([a.height(a.rest, z) for z in self.zs])
        tops = np.where(np.isnan(tops), self.top, tops)
        self.cy = float(np.median(tops)) - 1.0 * self.half  # one line through the middle of its body

        def radii(P, tris):
            near = (P[tris][:, :, 2].max(1) > self.zs[0]) & (P[tris][:, :, 2].min(1) < self.zs[-1])
            T = P[tris[near]]
            return np.array([slice_radii(T[:, 0], T[:, 1], T[:, 2], z, self.cy) for z in self.zs])
        base = radii(a.rest, trunk)
        bare = fill(np.where(np.isnan(base), radii(a.rest, I), base))
        cover = self.more.get("cover", 0) * self.half
        if cover and self.more.get("ridge"):
            cover = cover * np.exp(-(abs(ANGLES) / 0.8) ** 2.5)
        hide = lambda r: smooth(np.maximum(opened(r) + cover, np.minimum(r, opened(r) + 1.6 * cover)), 2, 2) if self.more.get("cover") else opened(r)  # noqa: E731
        rest = hide(bare)
        self.deep = float(np.max(cover))
        self.rest = rest
        seen = [radii(P, whole) for P in self.poses]
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = np.nanpercentile(np.array(seen), 97, axis=0)
        most = np.where(np.isnan(out), bare, out)
        out = hide(most)
        self.pushed = float(np.max((out - rest)[:, 24:49]))
        r = np.clip(out, rest, rest + SWELL * self.half)
        r = np.maximum(smooth(r, 2, 2), smooth(rest, 1, 1))
        # What is rounded off comes back, but for spikes.
        for skin in (bare, most):
            r = np.maximum(r, np.where(skin - r < 0.08 * self.half, skin, r))
        self.r = np.maximum(r, r[:, ::-1])  # a saddle is the same on both sides
        # arc length from the top of the back down the right side
        k = RAYS // 2
        p = self.points(self.r)[:, k:]
        step = np.linalg.norm(np.diff(p[:, :, :2], axis=1), axis=2)
        self.arc = np.concatenate([np.zeros((len(self.zs), 1)), np.cumsum(step, 1)], 1)

    def points(self, r):
        x = r * np.sin(ANGLES)
        y = self.cy + r * np.cos(ANGLES)
        return np.stack([x, y, np.repeat(self.zs[:, None], RAYS, 1)], 2)

    def skin(self, s, z):
        """Points on the underside, s studs of cloth to the right of the spine, at z. Arrays."""
        s, z = np.broadcast_arrays(np.asarray(s, float), np.asarray(z, float))
        i = np.clip(np.searchsorted(self.zs, z) - 1, 0, len(self.zs) - 2)
        t = np.clip((z - self.zs[i]) / (self.zs[i + 1] - self.zs[i]), 0, 1)
        half = RAYS // 2
        P = self.points(self.r)[:, half:]
        out = np.zeros(s.shape + (3,))
        for idx in np.ndindex(s.shape):
            ends = [[np.interp(abs(s[idx]), self.arc[k], P[k, :, c]) for c in (0, 1)] for k in (i[idx], i[idx] + 1)]
            x, y = (ends[0][c] * (1 - t[idx]) + ends[1][c] * t[idx] for c in (0, 1))
            out[idx] = (math.copysign(x, s[idx]) if s[idx] else 0.0, y, z[idx])
        return out

    def normal(self, s, z, e=None):
        e = e or 0.06 * self.half + 0.02
        ds = self.skin(np.asarray(s) + e, z) - self.skin(np.asarray(s) - e, z)
        dz = self.skin(s, np.asarray(z) + e) - self.skin(s, np.asarray(z) - e)
        n = np.cross(dz, ds)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


NAMES = sorted(f[:-4] for f in os.listdir(S.FILES) if f.endswith(".glb") and f[:-4].split("_")[0] not in S.SKIP)

if __name__ == "__main__":
    for n in sys.argv[1:] or NAMES:
        f = Fit(n)
        print(f"{n:18s} half {f.half:.2f} long {f.back - f.front:.2f} of {2 * f.long:.2f} (front {f.z - f.front:.2f} back {f.back - f.z:.2f}) pushed {f.pushed / f.half:.2f} normal {np.round(f.normal(0.0, f.z), 2)} " + ", ".join(f"{b} {w:.2f}" for b, w in f.bones), flush=True)
