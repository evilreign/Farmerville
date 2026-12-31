"""Example words for the preview of leaderboards.py, laid out as src/client/UI/BoardText.luau does. Not used in the game.
Needs Pillow, and Merriweather (from github.com/google/fonts) as /tmp/fonts/m.ttf."""
import os

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, TOP, ROW, MEDAL_X, FACE, S = 770, 790, 12, 66, 50, 50, 2
INK = (64, 36, 14, 255)
NAMES = ["SunnyAcres", "BarnBoss", "MilkMaven", "HayDayHero", "PlowPal", "CluckNorris", "TractorTina", "OldMacD", "GoldenGoat", "PumpkinPete"]
BOARDS = (
    ("money", (146, 84, 8, 255), ["48.2B", "31.7B", "12.9B", "8.4B", "2.1B", "940M", "612M", "88.5M", "24M", "9,750,300"], ("#37", "412,880")),
    ("earned", (38, 96, 40, 255), ["1.3T", "902B", "417B", "96.2B", "54B", "17.8B", "5.5B", "2.2B", "760M", "301M"], ("#52", "3,204,150")),
    ("level", (28, 74, 134, 255), ["Level %s" % n for n in ("1,000", "850", "700", "575", "575", "450", "350", "338", "250", "175")], ("#41", "Level 62")),
)


def draw():
    out = []
    for b, (name, colour, scores, mine) in enumerate(BOARDS):
        im = Image.new("RGBA", (WIDTH * S, HEIGHT * S), (245, 215, 170, 0))
        d = ImageDraw.Draw(im)

        def text(x, y, words, size, fill, anchor):
            font = ImageFont.truetype("/tmp/fonts/m.ttf", size * S)
            try:
                font.set_variation_by_name("Bold")
            except OSError:
                pass
            d.text((x * S, y * S), words, font=font, fill=fill, anchor=anchor)

        def line(y, height, rank, who, score, back, i):
            m = y + height / 2
            if back:
                d.rounded_rectangle([8 * S, y * S, (WIDTH - 8) * S, (y + height) * S], 0, fill=back)
            text(MEDAL_X, m, rank, 30, INK, "mm")
            skin = ((236, 190, 150), (170, 116, 80), (250, 214, 180))[i % 3]
            hat = ((196, 82, 64), (70, 130, 190), (110, 160, 80), (226, 170, 60))[i % 4]
            box = lambda x0, y0, x1, y1: [(92 + x0 * FACE) * S, (m + (y0 - 0.5) * FACE) * S, (92 + x1 * FACE) * S, (m + (y1 - 0.5) * FACE) * S]
            d.ellipse(box(0, 0, 1, 1), fill=(232, 208, 164, 255))
            d.ellipse(box(0.24, 0.28, 0.76, 0.86), fill=skin + (255,))
            d.pieslice(box(0.2, 0.12, 0.8, 0.72), 180, 360, fill=hat + (255,))
            text(156, m, who, 38, INK, "lm")
            text(WIDTH - 22, m, score, 40, colour, "rm")

        for i in range(10):
            line(TOP + i * ROW, ROW, str(i + 1), NAMES[(i * 3 + b * 4) % 10], scores[i], (64, 36, 14, 16) if i % 2 else None, i + b)
        under = TOP + 10 * ROW + 10
        line(under, HEIGHT - under - 8, mine[0], "You", mine[1], (255, 224, 130, 165), 7)
        path = "/tmp/leaderboard_%s.png" % name
        im.save(path)
        out.append(path)
    return out


if __name__ == "__main__":
    print(draw(), os.getcwd())
