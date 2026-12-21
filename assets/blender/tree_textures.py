"""Procedural hand-painted textures for Farmerville trees and bushes.

Pure PIL + numpy (no bpy), so it can run in any Python:

    python assets/blender/tree_textures.py            # writes assets/textures/*.png

Leaf atlas layout (1024 x 1024, 3 x 3 cells of ~341 px):

    row 0  = LIGHT clusters (sunlit canopy tops)      3 variants
    row 1  = MID clusters (canopy sides)              3 variants
    row 2  = DEEP clusters (undersides / interior)    3 variants

Every cluster is drawn as a clump of overlapping painted leaves with a
two-tone (lit / shaded half) cel look, a soft light-top / dark-bottom wash and
a solid painted centre. The middle ~35% of every cell is fully opaque, which
the generator uses for the solid inner "core" clumps of each canopy.

Bark textures are 256 x 512, tile in both directions, soft vertical strokes.
"""

from __future__ import annotations

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ATLAS = 1024
GRID = 3
CELL = ATLAS / GRID  # 341.33
SS = 2  # supersampling factor

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.normpath(os.path.join(HERE, "..", "textures"))

# Palettes: per row (light, mid, deep) base colours, plus options.
PALETTES = {
	"green": {
		"rows": [(168, 226, 78), (124, 196, 66), (76, 152, 58)],
		"leaf_len": (0.12, 0.18), "leaf_w": (0.50, 0.62), "count": 130,
	},
	"oak": {
		"rows": [(150, 214, 76), (106, 178, 62), (64, 134, 54)],
		"leaf_len": (0.11, 0.17), "leaf_w": (0.55, 0.68), "count": 135, "lobed": True,
	},
	"birch": {
		"rows": [(196, 234, 96), (156, 208, 76), (106, 164, 62)],
		"leaf_len": (0.09, 0.13), "leaf_w": (0.55, 0.66), "count": 180,
	},
	"autumn": {
		"rows": [(255, 162, 50), (248, 128, 38), (232, 100, 30)],
		"leaf_len": (0.12, 0.18), "leaf_w": (0.50, 0.62), "count": 130, "warm": 0.35,
	},
	"blossom": {
		"rows": [(255, 184, 200), (252, 152, 176), (242, 124, 150)],
		"leaf_len": (0.09, 0.13), "leaf_w": (0.70, 0.85), "count": 150,
		"green_mix": 0.12, "green_rows": [(150, 205, 90), (110, 170, 70), (70, 128, 58)],
	},
	"flower_pink": {
		"rows": [(160, 222, 76), (116, 188, 64), (72, 144, 56)],
		"leaf_len": (0.11, 0.17), "leaf_w": (0.50, 0.62), "count": 130,
		"flowers": ((246, 150, 190), (255, 214, 230)), "flower_count": (22, 14, 6),
	},
	"flower_white": {
		"rows": [(160, 222, 76), (116, 188, 64), (72, 144, 56)],
		"leaf_len": (0.11, 0.17), "leaf_w": (0.50, 0.62), "count": 130,
		"flowers": ((246, 244, 236), (255, 255, 250)), "flower_count": (22, 14, 6),
	},
}


def _clamp(c):
	return tuple(int(max(0, min(255, v))) for v in c)


def _mix(a, b, t):
	return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _scale(c, f, warm=0.0):
	# Brighten/darken; warm > 0 pushes toward yellow (sunlit look).
	r, g, b = c[0] * f, c[1] * f, c[2] * f
	r += 26 * warm
	g += 14 * warm
	b -= 18 * warm
	return _clamp((r, g, b))


def _leaf_outline(L, W, lobed, rng):
	"""Leaf outline along +x (base at 0, tip at L). Returns (upper, lower) point
	lists from base to tip, in local coords."""
	n = 9
	up, lo = [], []
	asym = rng.uniform(0.85, 1.15)
	for i in range(n + 1):
		t = i / n
		w = W * (math.sin(math.pi * min(1.0, t ** 0.85)) ** 0.85)
		if lobed:
			w *= 0.82 + 0.18 * abs(math.sin(t * math.pi * 3.0))
		x = L * t
		up.append((x, w * 0.5 * asym))
		lo.append((x, -w * 0.5 / asym))
	return up, lo


def _xf(pts, ox, oy, ang):
	c, s = math.cos(ang), math.sin(ang)
	return [(ox + x * c - y * s, oy + x * s + y * c) for x, y in pts]


def paint_cluster(size, row, pal, rng):
	"""Paints one leaf cluster into an RGBA image of `size` px (supersampled)."""
	S = size
	img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	d = ImageDraw.Draw(img)
	base = pal["rows"][row]
	deep = pal["rows"][2]
	cx = cy = S / 2

	# Solid painted centre (keeps the inner region opaque for core clumps).
	core_r = 0.30 * S
	for _ in range(26):
		a = rng.uniform(0, math.tau)
		rr = rng.uniform(0, core_r * 0.55)
		r2 = rng.uniform(core_r * 0.45, core_r * 0.75)
		x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
		col = _scale(_mix(deep, base, 0.35), rng.uniform(0.78, 0.92))
		d.ellipse((x - r2, y - r2, x + r2, y + r2), fill=col + (255,))

	leaves = []
	n = int(pal["count"] * rng.uniform(0.9, 1.1))
	l0, l1 = pal["leaf_len"]
	w0, w1 = pal["leaf_w"]
	for _ in range(n):
		# Leaf base inside a disc, biased outward so the silhouette is leafy.
		rr = (rng.random() ** 0.55) * 0.32 * S
		a = rng.uniform(0, math.tau)
		bx, by = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.92
		L = rng.uniform(l0, l1) * S
		W = L * rng.uniform(w0, w1)
		# Point outward, with a gentle droop and jitter.
		if rr < 0.15 * S and rng.random() < 0.5:
			ang = rng.uniform(0, math.tau)  # inner leaves lie every which way
		else:
			ang = a + rng.uniform(-0.9, 0.9)
		ang += 0.18 * math.cos(ang)  # droop toward the bottom a little
		# Clamp tips inside the cell.
		tipx, tipy = bx + math.cos(ang) * L, by + math.sin(ang) * L
		m = 0.03 * S
		if not (m < tipx < S - m and m < tipy < S - m):
			L *= 0.6
		leaves.append((by + rng.uniform(-0.08, 0.08) * S, bx, by, L, W, ang))

	# Bottom leaves first, top leaves last (they overlap like a real clump).
	leaves.sort(key=lambda t: -t[0])
	green_mix = pal.get("green_mix", 0.0)
	lobed = pal.get("lobed", False)
	for _, bx, by, L, W, ang in leaves:
		yn = by / S  # 0 = top, 1 = bottom
		f = 1.16 - 0.42 * yn + rng.uniform(-0.06, 0.06)
		colbase = base
		if green_mix and rng.random() < green_mix:
			colbase = pal["green_rows"][row]
		# Slight hue jitter between leaves.
		hj = rng.uniform(-1, 1)
		colbase = (colbase[0] + 8 * hj, colbase[1] + 4 * hj, colbase[2] - 4 * hj)
		up, lo = _leaf_outline(L, W, lobed, rng)
		# Which half faces the light (upwards in the image)?
		lit_is_up = math.sin(ang) > 0  # in image coords +y is down
		full = _xf(up + lo[::-1], bx, by, ang)
		half = _xf((up if not lit_is_up else lo) + [(L, 0), (0, 0)], bx, by, ang)
		shade = _scale(colbase, f * 0.9)
		lit = _scale(colbase, f * 1.05, warm=max(0.0, 0.75 - yn) * pal.get("warm", 1.2))
		d.polygon(full, fill=shade + (255,))
		d.polygon(half, fill=lit + (255,))
		# Midrib: a thin darker stroke from base to ~80%.
		rib = _xf([(L * 0.05, 0), (L * 0.8, 0)], bx, by, ang)
		d.line(rib, fill=_scale(colbase, f * 0.74) + (255,), width=max(1, int(S * 0.004)))
		# A soft highlight dab near the tip on sunlit leaves.
		if yn < 0.55 and rng.random() < 0.5:
			hp = _xf([(L * 0.35, 0), (L * 0.7, 0)], bx, by, ang)
			off = (1 if not lit_is_up else -1) * W * 0.18
			hp = _xf([(L * 0.35, off), (L * 0.68, off * 0.7)], bx, by, ang)
			d.line(hp, fill=_scale(colbase, f * 1.2, warm=0.8) + (255,), width=max(1, int(S * 0.006)))

	# Flowers (flowering bushes).
	if "flowers" in pal:
		fc, fl = pal["flowers"]
		cnt = pal["flower_count"][row]
		for _ in range(int(cnt * rng.uniform(0.8, 1.2))):
			a = rng.uniform(0, math.tau)
			rr = (rng.random() ** 0.5) * 0.36 * S
			x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
			pr = rng.uniform(0.016, 0.024) * S
			rot = rng.uniform(0, math.tau)
			yn = y / S
			pcol = _scale(_mix(fc, fl, max(0, 0.8 - yn)), [1.05, 0.95, 0.85][row])
			for k in range(5):
				pa = rot + k * math.tau / 5
				px, py = x + math.cos(pa) * pr, y + math.sin(pa) * pr
				d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=pcol + (255,))
			cr = pr * 0.55
			d.ellipse((x - cr, y - cr, x + cr, y + cr), fill=(250, 210, 90, 255))

	# Soft lighting wash over the clump: lighter / warmer at the top, cooler and
	# darker toward the bottom, a little darker in the lower centre.
	arr = np.asarray(img).astype(np.float32)
	yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
	wash = 1.14 - 0.34 * yy
	dist = np.sqrt((xx - 0.5) ** 2 + (yy - 0.6) ** 2)
	wash *= 1.0 - 0.10 * np.clip(1.0 - dist / 0.3, 0, 1)
	arr[..., 0] *= wash
	arr[..., 1] *= wash
	arr[..., 2] *= wash * (0.96 + 0.08 * yy)  # bottoms slightly cooler
	arr[..., :3] = np.clip(arr[..., :3], 0, 255)
	return Image.fromarray(arr.astype(np.uint8), "RGBA")


def pad_transparent(img: Image.Image, iterations=8) -> Image.Image:
	"""Bleeds colour into fully transparent pixels so mip-maps/filtering don't
	show dark fringes around the alpha cut-out."""
	arr = np.asarray(img).astype(np.float32)
	rgb = arr[..., :3]
	a = (arr[..., 3] > 8).astype(np.float32)
	acc_rgb = rgb * a[..., None]
	acc_a = a.copy()
	filled = a.copy()
	cur_rgb, cur_a = acc_rgb, acc_a
	out = rgb.copy()
	for it in range(iterations):
		r = 2 ** it
		# Box blur via cumulative shifts.
		br = np.zeros_like(cur_rgb)
		ba = np.zeros_like(cur_a)
		for dx in (-r, 0, r):
			for dy in (-r, 0, r):
				br += np.roll(np.roll(cur_rgb, dx, 1), dy, 0)
				ba += np.roll(np.roll(cur_a, dx, 1), dy, 0)
		newmask = (ba > 0) & (filled == 0)
		out[newmask] = br[newmask] / ba[newmask][:, None]
		filled[newmask] = 1
		cur_rgb = out * filled[..., None]
		cur_a = filled.copy()
		if filled.all():
			break
	res = np.concatenate([np.clip(out, 0, 255), arr[..., 3:4]], axis=2)
	return Image.fromarray(res.astype(np.uint8), "RGBA")


def make_leaf_atlas(name: str, seed: int = 1) -> str:
	pal = PALETTES[name]
	rng = random.Random(sum(ord(c) * (i + 1) for i, c in enumerate(name)) + seed * 7919)
	atlas = Image.new("RGBA", (ATLAS, ATLAS), (0, 0, 0, 0))
	for row in range(GRID):
		for col in range(GRID):
			x0 = int(round(col * CELL))
			y0 = int(round(row * CELL))
			x1 = int(round((col + 1) * CELL))
			y1 = int(round((row + 1) * CELL))
			w = x1 - x0
			big = paint_cluster(w * SS, row, pal, rng)
			small = big.resize((w, w), Image.LANCZOS)
			atlas.alpha_composite(small.crop((0, 0, w, y1 - y0)), (x0, y0))
	atlas = pad_transparent(atlas)
	os.makedirs(TEX_DIR, exist_ok=True)
	path = os.path.join(TEX_DIR, f"Leaves_{name}.png")
	atlas.save(path, optimize=True)
	return path


def make_bark(name: str, base, stroke_light, stroke_dark, birch=False, seed=3) -> str:
	W, H = 256, 512
	rng = random.Random(seed)
	S = SS
	img = Image.new("RGBA", (W * S, H * S), base + (255,))
	layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
	d = ImageDraw.Draw(layer)

	def wrap_ellipse(x, y, rx, ry, col):
		for ox in (-W * S, 0, W * S):
			for oy in (-H * S, 0, H * S):
				d.ellipse((x + ox - rx, y + oy - ry, x + ox + rx, y + oy + ry), fill=col)

	if not birch:
		# Long soft vertical strokes.
		for _ in range(260):
			x, y = rng.uniform(0, W * S), rng.uniform(0, H * S)
			rx = rng.uniform(2, 6) * S
			ry = rng.uniform(25, 80) * S
			col = stroke_light if rng.random() < 0.5 else stroke_dark
			wrap_ellipse(x, y, rx, ry, col + (rng.randint(40, 90),))
	else:
		for _ in range(70):
			x, y = rng.uniform(0, W * S), rng.uniform(0, H * S)
			rx = rng.uniform(8, 30) * S
			ry = rng.uniform(1.5, 4) * S
			wrap_ellipse(x, y, rx, ry, stroke_dark + (rng.randint(150, 230),))
		for _ in range(120):
			x, y = rng.uniform(0, W * S), rng.uniform(0, H * S)
			wrap_ellipse(x, y, rng.uniform(3, 8) * S, rng.uniform(20, 60) * S, stroke_light + (rng.randint(30, 70),))
	layer = layer.filter(ImageFilter.GaussianBlur(1.2 * S))
	img.alpha_composite(layer)
	img = img.resize((W, H), Image.LANCZOS).convert("RGB")
	path = os.path.join(TEX_DIR, f"Bark_{name}.png")
	img.save(path, optimize=True)
	return path


def make_all() -> dict:
	os.makedirs(TEX_DIR, exist_ok=True)
	out = {}
	for name in PALETTES:
		out["Leaves_" + name] = make_leaf_atlas(name)
	out["Bark_brown"] = make_bark("brown", (116, 88, 72), (150, 122, 104), (84, 62, 52))
	out["Bark_birch"] = make_bark("birch", (232, 228, 218), (255, 255, 250), (70, 64, 62), birch=True)
	return out


def cell_rect(row: int, col: int, inset: float = 0.0):
	"""UV rectangle (u0, v0, u1, v1) of an atlas cell, in glTF/Blender UV space
	(v = 0 at the bottom of the image). `inset` shrinks it (fraction of cell)."""
	x0 = col * CELL + inset * CELL
	x1 = (col + 1) * CELL - inset * CELL
	y0 = row * CELL + inset * CELL
	y1 = (row + 1) * CELL - inset * CELL
	return (x0 / ATLAS, 1 - y1 / ATLAS, x1 / ATLAS, 1 - y0 / ATLAS)


if __name__ == "__main__":
	for k, v in make_all().items():
		print(k, v)
