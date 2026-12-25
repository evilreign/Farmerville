"""The printed fronts of the six feed bags: stripes, label, emblem and rarity name.

    python assets/blender/feed_labels.py        # any Python with Pillow

Writes assets/textures/feed_print_<rarity>.png, which feed.py projects on to the bags before it
bakes them. One picture covers x = -0.9..0.9 and z = 0..2.5 studs of a bag. Its left and right
edges hold only plain cloth and stripes, because they are stretched round the bag's sides.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

TEX = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textures"))
W, H = 1.8, 2.5         # studs
PX = 400                # pixels per stud in the saved picture
SS = 3                  # drawn this much larger, then shrunk
FONTS = ["/usr/share/fonts/truetype/noto/NotoSerif-Black.ttf", "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]

# cloth, stripe, ribbon and its shadow, emblem colours. The hues follow Config/Rarity.luau.
STYLES = {
    "Common": dict(cloth=(204, 176, 130), stripe=(238, 236, 228), ink=(112, 116, 122), dark=(76, 78, 84)),
    "Uncommon": dict(cloth=(104, 178, 88), stripe=(240, 246, 220), ink=(62, 146, 62), dark=(34, 92, 42)),
    "Rare": dict(cloth=(62, 142, 218), stripe=(232, 244, 252), ink=(38, 112, 196), dark=(22, 66, 128)),
    "Epic": dict(cloth=(142, 82, 212), stripe=(248, 208, 112), ink=(124, 62, 196), dark=(72, 32, 124)),
    "Legendary": dict(cloth=(246, 184, 56), stripe=(150, 64, 38), ink=(196, 116, 20), dark=(120, 60, 24)),
    "Mythic": dict(cloth=(240, 72, 132), stripe=(255, 226, 128), ink=(218, 44, 108), dark=(126, 18, 66)),
}
CREAM = (252, 244, 222)


class Pen:
    """Draws in studs, with z up."""

    def __init__(self, cloth):
        self.s = PX * SS
        self.img = Image.new("RGB", (round(W * self.s), round(H * self.s)), cloth)
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, z):
        return ((x + W / 2) * self.s, (H - z) * self.s)

    def rect(self, x0, z0, x1, z1, fill, r=0.0):
        (a, b), (c, d) = self.p(x0, z1), self.p(x1, z0)
        self.d.rounded_rectangle((a, b, c, d), r * self.s, fill=fill)

    def poly(self, pts, fill):
        self.d.polygon([self.p(*q) for q in pts], fill=fill)

    def disc(self, x, z, r, fill, rz=None):
        (a, b), (c, d) = self.p(x - r, z + (rz or r)), self.p(x + r, z - (rz or r))
        self.d.ellipse((a, b, c, d), fill=fill)

    def line(self, pts, w, fill):
        self.d.line([self.p(*q) for q in pts], fill=fill, width=round(w * self.s), joint="curve")
        for x, z in (pts[0], pts[-1]):
            self.disc(x, z, w / 2, fill)

    def text(self, x, z, s, height, fill, width=None):
        path = next(f for f in FONTS if os.path.exists(f))
        size = height * self.s
        f = ImageFont.truetype(path, round(size))
        if width:
            size *= min(1.0, width * self.s / f.getlength(s))
            f = ImageFont.truetype(path, round(size))
        a, b, c, d = self.d.textbbox((0, 0), s, font=f)
        px, pz = self.p(x, z)
        self.d.text((px - (a + c) / 2, pz - (b + d) / 2), s, font=f, fill=fill)


def drop(x, z, ang, L, w):
    """Pointed oval starting at (x, z), leaning ang degrees from upright."""
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    out = []
    for i in range(24):
        t = 2 * math.pi * i / 24
        v = (1 - math.cos(t)) / 2 * L
        u = math.sin(t) * w / 2 * (1 - 0.25 * math.cos(t))
        out.append((x + u * ca + v * sa, z - u * sa + v * ca))
    return out


def star(x, z, r, k=0.5, rot=0.0):
    return [(x + (r if i % 2 == 0 else r * k) * math.sin(rot + math.pi * i / 5),
             z + (r if i % 2 == 0 else r * k) * math.cos(rot + math.pi * i / 5)) for i in range(10)]


def wheat(p, x, z, c, d):
    p.line([(x, z - 0.3), (x, z + 0.12)], 0.028, d)
    for i in range(4):
        for s in (-1, 1):
            p.poly(drop(x + s * 0.015, z - 0.14 + i * 0.09, s * 42, 0.2, 0.1), c if (i + s) % 2 else d)
    p.poly(drop(x, z + 0.17, 0, 0.2, 0.1), c)


def clover(p, x, z, c, d):
    p.line([(x, z), (x + 0.03, z - 0.18), (x + 0.1, z - 0.3)], 0.04, d)
    for a in (0, 90, 180, 270):
        ca, sa = math.cos(math.radians(a + 45)), math.sin(math.radians(a + 45))
        for s in (-1, 1):
            p.disc(x + ca * 0.18 - s * sa * 0.062, z + 0.02 + sa * 0.18 + s * ca * 0.062, 0.088, c)
        p.poly([(x, z + 0.02), (x + ca * 0.2 - sa * 0.145, z + 0.02 + sa * 0.2 + ca * 0.145),
                (x + ca * 0.2 + sa * 0.145, z + 0.02 + sa * 0.2 - ca * 0.145)], c)
    for a in (45, 135, 225, 315):
        p.line([(x, z + 0.02), (x + 0.17 * math.cos(math.radians(a)), z + 0.02 + 0.17 * math.sin(math.radians(a)))], 0.014, d)


def gem(p, x, z, c, d):
    L = tuple(min(255, v + 70) for v in c)
    t, m, b = z + 0.22, z + 0.07, z - 0.27
    p.poly([(x - 0.18, t), (x + 0.18, t), (x + 0.32, m), (x, b), (x - 0.32, m)], c)
    p.poly([(x - 0.18, t), (x - 0.32, m), (x - 0.12, m)], L)
    p.poly([(x - 0.18, t), (x + 0.0, t), (x - 0.12, m)], c)
    p.poly([(x - 0.12, m), (x + 0.12, m), (x, t)], L)
    p.poly([(x + 0.12, m), (x + 0.32, m), (x, b)], d)
    p.poly([(x - 0.12, m), (x - 0.32, m), (x, b)], L)


def apple(p, x, z, c, d):
    for s in (-1, 1):
        p.disc(x + s * 0.1, z - 0.02, 0.17, c, 0.2)
        p.disc(x + s * 0.065, z - 0.12, 0.13, c, 0.13)
    p.line([(x, z + 0.12), (x + 0.03, z + 0.26)], 0.035, d)
    p.poly(drop(x + 0.03, z + 0.2, 62, 0.2, 0.11), (96, 178, 78))
    p.poly(drop(x - 0.17, z - 0.06, 8, 0.15, 0.06), tuple(min(255, v + 90) for v in c))


def crown(p, x, z, c, d):
    p.poly([(x - 0.27, z - 0.12), (x - 0.34, z + 0.17), (x - 0.15, z + 0.03), (x, z + 0.26), (x + 0.15, z + 0.03),
            (x + 0.34, z + 0.17), (x + 0.27, z - 0.12)], c)
    p.rect(x - 0.27, z - 0.24, x + 0.27, z - 0.13, d, 0.03)
    for dx, dz in ((-0.34, 0.19), (0, 0.28), (0.34, 0.19)):
        p.disc(x + dx, z + dz, 0.045, d)
    for dx in (-0.15, 0, 0.15):
        p.disc(x + dx, z - 0.185, 0.03, CREAM)


def starfruit(p, x, z, c, d):
    p.poly(star(x, z, 0.33, 0.56), d)
    p.poly(star(x, z, 0.275, 0.56), c)
    p.poly(star(x, z, 0.15, 0.5), (255, 226, 128))


EMBLEMS = {"Common": (wheat, (214, 162, 62), (150, 104, 44)), "Uncommon": (clover, (74, 164, 70), (36, 104, 44)),
           "Rare": (gem, (70, 156, 232), (28, 92, 172)), "Epic": (apple, (214, 58, 74), (108, 64, 40)),
           "Legendary": (crown, (242, 176, 40), (176, 62, 36)), "Mythic": (starfruit, (240, 72, 132), (134, 22, 74))}


def draw(name):
    s = STYLES[name]
    p = Pen(s["cloth"])
    e = W / 2 + 0.01
    for z, h in ((0.16, 0.1), (1.76, 0.1)):                      # stripes run all the way round
        p.rect(-e, z, e, z + h, s["stripe"])
    for z in (0.12, 1.89):
        p.rect(-e, z, e, z + 0.022, s["stripe"])
    if name == "Mythic":
        for x, z, r in ((-0.68, 1.5, 0.07), (0.69, 1.32, 0.05), (-0.7, 0.62, 0.05), (0.68, 0.45, 0.07)):
            p.poly(star(x, z, r), s["stripe"])
    # label
    p.rect(-0.62, 0.36, 0.62, 1.66, s["dark"], 0.13)
    p.rect(-0.585, 0.395, 0.585, 1.625, s["stripe"], 0.105)
    p.rect(-0.55, 0.43, 0.55, 1.59, CREAM, 0.08)
    fn, c, d = EMBLEMS[name]
    fn(p, 0.0, 1.25, c, d)
    # ribbon with the rarity
    for q in (-1, 1):
        p.poly([(q * 0.5, 0.63), (q * 0.71, 0.63), (q * 0.65, 0.745), (q * 0.71, 0.86), (q * 0.5, 0.86)], s["dark"])
    p.rect(-0.63, 0.67, 0.63, 0.92, s["ink"], 0.02)
    p.text(0, 0.795, name.upper(), 0.21, (255, 255, 255), 1.16)
    p.text(0, 0.545, "ANIMAL FEED", 0.12, s["dark"], 0.92)
    path = os.path.join(TEX, "feed_print_%s.png" % name.lower())
    p.img.resize((round(W * PX), round(H * PX)), Image.LANCZOS).save(path)
    return path


if __name__ == "__main__":
    for n in STYLES:
        print(draw(n))
