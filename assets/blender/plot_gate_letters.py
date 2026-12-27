"""Outlines of the carved letters on the plot signs, drawn from the typeface Rye (Nicole Fally, SIL Open Font License).

    python assets/blender/plot_gate_letters.py Rye-Regular.ttf     # needs fonttools and shapely; writes plot_gate_letters.json

Rye has a thin line and a little hole cut into every stroke. Both are filled here: from down the path they would only be clutter, and
Alex has trypophobia. What is left is one bold western shape per letter, one unit tall from the line it stands on to its top.
{character: {"w": how far to the next letter, "rings": [[outline, hole, hole...], ...]}}
"""
import json
import os
import sys

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'"
COUNTERS = {"A": [(0.37, 0.4), (0.57, 0.4), (0.465, 0.72)], "4": [(0.19, 0.42), (0.45, 0.42), (0.45, 0.78)]}      # these fill up too, so they are cut again
TALL = 1550.0
SMALL = 18000                                                      # a hole smaller than this isn't part of the letter


class Rings(BasePen):
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.rings = []

    def _moveTo(self, p):
        self.rings.append([p])

    def _lineTo(self, p):
        self.rings[-1].append(p)

    def _qCurveToOne(self, a, b):
        p = self.rings[-1][-1]
        for i in range(1, 7):
            k = i / 6
            self.rings[-1].append(tuple((1 - k) ** 2 * p[j] + 2 * k * (1 - k) * a[j] + k * k * b[j] for j in (0, 1)))


def shape(font, ch):
    glyphs = font.getGlyphSet()
    name = font.getBestCmap()[ord(ch)]
    pen = Rings(glyphs)
    glyphs[name].draw(pen)
    out = Polygon()
    for q in sorted((q for q in pen.rings if len(q) > 3), key=lambda q: -Polygon(q).area):
        turn = sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q)))
        solid = Polygon(q).buffer(0)
        out = out.union(solid) if turn < 0 else out.difference(solid)
    out = out.buffer(45).buffer(-54).buffer(9)                     # fill the thin lines, then take off the paper-torn wobble
    if ch in COUNTERS:
        out = out.difference(Polygon([(x * TALL, y * TALL) for x, y in COUNTERS[ch]]))
    parts = []
    for p in out.geoms if out.geom_type == "MultiPolygon" else [out]:
        if p.area > SMALL:
            p = orient(Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > SMALL]).simplify(11))
            parts.append([[(round(x / TALL, 4), round(y / TALL, 4)) for x, y in ring.coords[:-1]] for ring in (p.exterior, *p.interiors)])
    return {"w": round(glyphs[name].width / TALL, 4), "rings": parts}


if __name__ == "__main__":
    font = TTFont(sys.argv[1])
    letters = {ch: shape(font, ch) for ch in CHARS}
    letters["_"] = {"w": 0.62, "rings": [[[(0.04, 0.0), (0.58, 0.0), (0.58, 0.13), (0.04, 0.13)]]]}
    # the tapered bar with a diamond that stands on either side of FARM
    letters["~"] = {"w": 2.3, "rings": [[[(0.1, 0.5), (0.86, 0.43), (0.95, 0.43), (1.15, 0.22), (1.35, 0.43), (1.44, 0.43), (2.2, 0.5), (1.44, 0.57), (1.35, 0.57), (1.15, 0.78), (0.95, 0.57), (0.86, 0.57)]]]}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plot_gate_letters.json")
    with open(path, "w") as f:
        json.dump(letters, f, separators=(",", ":"))
    print("%d letters, %d points" % (len(letters), sum(len(r) for l in letters.values() for p in l["rings"] for r in p)))
