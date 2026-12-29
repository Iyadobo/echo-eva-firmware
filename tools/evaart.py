"""Evangelion-inspired artwork for the 480x222 ECHO screen, drawn in code."""
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
W, H, X = 480, 222, 4
BG = (8, 4, 8)
ORANGE, RED, GREEN = (240, 135, 36), (227, 28, 24), (94, 227, 155)
CREAM = (244, 232, 220)
DIM, FAINT = (128, 64, 14), (48, 24, 12)
SEL = (168, 52, 8)       # about as bright as the stock grey bar, so FiiO's text stays readable
DIALOG = (176, 88, 16)   # same idea for pop-up boxes
SQUEEZE = .5
_cache = {}


def font(size, name="texgyreheroscn-bold.otf"):
    return _cache.setdefault((size, name), ImageFont.truetype(str(FONTS / name), round(size * X)))


class Art:
    """A canvas in screen pixels, drawn at 4x and reduced once."""

    def __init__(self, w=W, h=H, bg=BG):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * X, h * X), bg)
        self.d = ImageDraw.Draw(self.im)

    def rect(self, x0, y0, x1, y1, fill=None, line=None, width=1):
        self.d.rectangle([x0 * X, y0 * X, x1 * X - 1, y1 * X - 1], fill, line, round(width * X))

    def poly(self, pts, fill=None, line=None, width=1):
        p = [(x * X, y * X) for x, y in pts]
        if fill:
            self.d.polygon(p, fill)
        if line:
            self.d.line(p + p[:2], line, round(width * X), joint="curve")

    def line(self, pts, fill, width=1):
        self.d.line([(x * X, y * X) for x, y in pts], fill, round(width * X), joint="curve")

    def disc(self, x, y, r, fill=None, line=None, width=1):
        self.d.ellipse([(x - r) * X, (y - r) * X, (x + r) * X, (y + r) * X], fill, line, round(width * X))

    def arc(self, x, y, r, a, b, fill, width):
        self.d.arc([(x - r) * X, (y - r) * X, (x + r) * X, (y + r) * X], a, b, fill, round(width * X))

    def text(self, x, y, s, cap, fill, align="l"):
        """Helvetica Compressed Bold, made from the free condensed cut.

        Each letter is squeezed, then its uprights are thickened again so they stay
        heavier than the crossbars. cap is the height of a capital, y the baseline.
        """
        f = font(cap / .72)
        gap = cap * X * .03
        parts, pen = [], 0.0
        for k, c in enumerate(s):
            box = f.getbbox(c, anchor="ls")
            kern = f.getlength(s[k:k + 2]) - f.getlength(s[k + 1:k + 2]) if k + 1 < len(s) else f.getlength(c)
            # M and W have the least room inside, so they get more width and less weight
            tight = c in "MW"
            bold, squeeze = round(cap * X * (.02 if tight else .065)), SQUEEZE * (1.12 if tight else 1)
            if c != " ":
                mask = Image.new("L", (box[2] - box[0], box[3] - box[1]))
                ImageDraw.Draw(mask).text((-box[0], -box[1]), c, 255, f, "ls")
                mask = mask.resize((max(1, round(mask.width * squeeze)), mask.height), Image.LANCZOS)
                wide = Image.new("L", (mask.width + bold, mask.height))
                for dx in range(bold + 1):
                    layer = Image.new("L", wide.size)
                    layer.paste(mask, (dx, 0))
                    wide = ImageChops.lighter(wide, layer)
                parts.append((pen + box[0] * squeeze, box[1], wide))
            pen += kern * squeeze + bold + gap
        left = parts[0][0]
        width = parts[-1][0] + parts[-1][2].width - left
        start = x * X - left - {"l": 0, "m": width / 2, "r": width}[align]
        for px, top, mask in parts:
            self.im.paste(fill, (round(start + px), round(y * X) + top), mask)

    def kanji(self, x, y, w, h, s, fill):
        """Heavy Mincho squeezed into tall boxes, one w x h box per character."""
        f = font(100, "NotoSerifJP-Black-subset.otf")
        for c in s:
            box = f.getbbox(c, anchor="lt")
            mask = Image.new("L", (box[2] - box[0], box[3] - box[1]))
            ImageDraw.Draw(mask).text((-box[0], -box[1]), c, 255, f, "lt")
            mask = mask.resize((round(w * .94 * X), round(h * X)), Image.LANCZOS)
            self.im.paste(fill, (round((x + w * .03) * X), round(y * X)), mask)
            x += w

    def hexagon(self, x, y, r, fill=None, line=None, width=1, turn=0):
        self.poly([(x + r * math.cos(math.radians(turn + 60 * k)), y + r * math.sin(math.radians(turn + 60 * k)))
                   for k in range(6)], fill, line, width)

    def hazard(self, x0, y0, x1, y1, step=7):
        h = y1 - y0
        tile = Art(x1 - x0, h)
        for x in range(-h - step * 2, x1 - x0 + step, step * 2):
            tile.poly([(x, h), (x + step, h), (x + step + h, 0), (x + h, 0)], ORANGE)
        self.im.paste(tile.im, (x0 * X, y0 * X))

    def done(self):
        return self.im.resize((self.w, self.h), Image.BOX)


MENU = [("FILES", "FILE", "BROWSER", "記録"), ("LIBRARY", "MUSIC", "LIBRARY", "音楽庫"),
        ("PLAYING", "NOW", "PLAYING", "再生"), ("TEXT", "TEXT", "READER", "文書"),
        ("SOUND", "MUSIC", "SETTINGS", "調整"), ("SYSTEM", "SYSTEM", "SETTINGS", "設定")]


LIT, UNLIT = (255, 40, 28), (44, 10, 10)
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg",
            "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}


def countdown(c, w, h, bg=BG):
    """One character of the countdown clock: leaning segments with the unlit ones showing."""
    k = 8                                  # drawn 8x larger, then reduced
    im = Image.new("RGB", (w * k, h * k), bg)
    d = ImageDraw.Draw(im)
    lean = h * .09
    top, bottom, thick = 0, h, max(1.8, w * .2)

    def poly(pts, fill):
        d.polygon([((x + lean * (bottom - y) / (bottom - top)) * k, y * k) for x, y in pts], fill)

    if c == ":":
        for y in (h * .32, h * .68):
            poly([(w * .5 - 1.6, y - 1), (w * .5 + .4, y - 1), (w * .5 + .4, y + 1), (w * .5 - 1.6, y + 1)], LIT)
    elif c == "/":
        d.line([((w - .8) * k, top * k), (.8 * k, bottom * k)], LIT, round(1.2 * k))
    else:
        x0, x1, mid, t, g = .3, w - .5 - lean, h / 2, thick, .22
        shapes = {
            "a": [(x0 + g, top), (x1 - g, top), (x1 - t, top + t), (x0 + t, top + t)],
            "d": [(x0 + t, bottom - t), (x1 - t, bottom - t), (x1 - g, bottom), (x0 + g, bottom)],
            "g": [(x0 + t * .7, mid), (x0 + t * 1.2, mid - t / 2), (x1 - t * 1.2, mid - t / 2), (x1 - t * .7, mid),
                  (x1 - t * 1.2, mid + t / 2), (x0 + t * 1.2, mid + t / 2)]}
        for name, x, inner in (("f", x0, x0 + t), ("b", x1, x1 - t)):
            shapes[name] = [(x, top + g), (inner, top + t + g), (inner, mid - t / 2 - g), (x, mid - g)]
        for name, x, inner in (("e", x0, x0 + t), ("c", x1, x1 - t)):
            shapes[name] = [(x, mid + g), (inner, mid + t / 2 + g), (inner, bottom - t - g), (x, bottom - g)]
        for name in sorted(shapes, key=lambda n: n in SEGMENTS[c]):
            if c != "-" or name == "g":
                poly(shapes[name], LIT if name in SEGMENTS[c] else UNLIT)
    return im.resize((w, h), Image.BOX)


def shell(footer=True):
    """Two rules. The status bar and the footer stay flat because FiiO's code draws into them."""
    a = Art()
    a.rect(0, 25, W, 26, DIM)
    if footer:
        a.rect(0, 176, W, 177, DIM)
    return a


def segments(a, x0, x1, y0, y1, names, chosen, cap):
    """A row of flat cells; the chosen one is a solid block."""
    step = (x1 - x0) / len(names)
    for k, name in enumerate(names):
        x, on = x0 + k * step, k == chosen
        a.rect(x, y0, x + step, y1, ORANGE if on else BG)
        if k and k not in (chosen, chosen + 1):
            a.rect(x, y0, x + 1, y1, DIM)
        a.text(x + step / 2, (y0 + y1 + cap) / 2, name, cap, BG if on else ORANGE, "m")


def home(page):
    _, first, second, jp = MENU[page]
    a = shell(False)
    wide = 104 if len(jp) == 2 else 78
    a.kanji(16, 36, wide, 128, jp, CREAM)
    x = 16 + wide * len(jp) + 14
    a.text(x, 97, first, 60, ORANGE)
    a.text(x, 163, second, 60, ORANGE)
    a.rect(0, 176, W, 177, DIM)
    segments(a, 0, W, 177, H, [m[0] for m in MENU], page, 20)
    return a.done()


def reel(a, x, y, t, r=32):
    """One reel. t runs 0..1 over the loop; every part repeats after a sixth of a turn."""
    turn = t * 60
    a.disc(x, y, r, ORANGE)
    for k in range(6):
        c, s = math.cos(math.radians(turn + 60 * k)), math.sin(math.radians(turn + 60 * k))
        a.disc(x + 24 * c, y + 24 * s, 4.2, BG)
    a.disc(x, y, 17, BG)
    for k in range(6):
        c, s = math.cos(math.radians(turn + 30 + 60 * k)), math.sin(math.radians(turn + 30 + 60 * k))
        a.line([(x + 8 * c, y + 8 * s), (x + 14 * c, y + 14 * s)], RED, 4)
    a.disc(x, y, 9.5, RED)
    a.disc(x, y, 3, BG)


def tape(a, t, x0=190, x1=290, y0=70, y1=116):
    """The window between the reels: slanted slabs that run from one to the other."""
    window = Art(x1 - x0, y1 - y0)
    w, h, step = x1 - x0, y1 - y0, 20
    for k in range(-2, w // step + 2):
        x = k * step + t * step
        window.poly([(x, h - 5), (x + 13, h - 5), (x + 25, 5), (x + 12, 5)], GREEN)
        window.poly([(x, h - 5), (x + 13, h - 5), (x + 15.4, h - 13), (x + 2.4, h - 13)], ORANGE)
    a.im.paste(window.im, (x0 * X, y0 * X))


def deck(t, jp):
    """The cassette: a word split either side of the two reels."""
    a = shell()
    a.kanji(20, 60, 76, 60, jp[0], CREAM)
    a.kanji(384, 60, 76, 60, jp[1], CREAM)
    reel(a, 147, 91, t)
    reel(a, 333, 91, t)
    return a


def hex_reel(a, x, y, t, r=35):
    """The Now Playing reel. Like reel(), it repeats after a sixth of a turn."""
    turn = t * 60
    a.disc(x, y, r + 1, line=FAINT, width=1)
    for k in range(6):
        a.arc(x, y, r - 1, turn + k * 60 + 6, turn + k * 60 + 48, ORANGE, 3)
    a.hexagon(x, y, r - 8, line=RED, width=2, turn=turn)
    for k in range(6):
        c, s = math.cos(math.radians(turn + 60 * k)), math.sin(math.radians(turn + 60 * k))
        a.line([(x + 13 * c, y + 13 * s), (x + (r - 9) * c, y + (r - 9) * s)], DIM, 1.4)
    a.hexagon(x, y, 11, RED, turn=turn)
    a.hexagon(x, y, 5, BG, turn=turn)


def scope(a, t, x0=192, x1=288, y=91):
    """Two waves travelling through the tape window."""
    a.rect(x0, y - 23, x1, y + 23, BG, DIM, 1)
    for x in range(x0 + 12, x1, 12):
        a.line([(x, y - 22), (x, y + 22)], FAINT, .7)
    a.line([(x0, y), (x1, y)], FAINT, .7)
    for color, phase, amp in ((GREEN, .5, 11), (ORANGE, 0, 16)):
        points = []
        for k in range(2 * (x1 - x0) - 3):
            x = x0 + 1 + k / 2
            u = (x - x0) / (x1 - x0)
            points.append((x, y + amp * math.sin(u * math.tau * 2 - (t + phase) * math.tau) * math.sin(u * math.pi)))
        a.line(points, color, 1.5)


def cassette(t):
    """Now Playing."""
    a = shell()
    a.hexagon(14, 13, 6, line=RED, width=1.6)
    a.poly([(461, 7), (473, 7), (467, 18)], line=ORANGE, width=1.5)
    a.hazard(8, 188, 66, 212)
    a.hazard(414, 188, 472, 212)
    a.rect(8, 216, 472, 217, FAINT)
    hex_reel(a, 147, 91, t)
    hex_reel(a, 333, 91, t)
    scope(a, t)
    for x, word, jp in ((18, "SOUND", "音響"), (392, "PLAYBACK", "再生")):
        a.text(x, 87, word, 15, ORANGE)
        a.d.text((x * X, 109 * X), jp, RED, font(19, "NotoSerifJP-Black-subset.otf"), "ls")
        for k in range(5):
            a.rect(x + k * 9, 114, x + 7 + k * 9, 116, DIM)
    return a.done()


def volume(t):
    a = deck(t, "音量")
    a.rect(190, 70, 290, 116, None, DIM, 1)
    return a.done()


def usb_choice(t, chosen):
    a = deck(t, "接続")
    tape(a, t)
    segments(a, 0, W, 177, H, ("USB DATA", "USB DAC"), chosen, 25)
    return a.done()


def usb_player(t):
    a = deck(t, "入力")
    a.text(240, 105, "USB DAC", 28, GREEN, "m")
    return a.done()


def usb_data():
    a = shell(False)
    a.kanji(16, 44, 84, 128, "接続", CREAM)
    a.text(198, 105, "USB DATA", 60, ORANGE)
    a.text(198, 171, "CONNECTED", 60, GREEN)
    return a.done()


def frame(a, x0, y0, x1, y1):
    a.rect(x0, y0, x1, y1, line=DIM, width=1)


def browser():
    a = shell()
    for x0, x1 in ((29, 191), (193, 452)):
        for y in (56.5, 85.5, 114.5, 143.5):
            a.line([(x0, y), (x1, y)], FAINT, 1)
        frame(a, x0, 27.5, x1, 173)
    return a.done()


def panel():
    a = shell()
    frame(a, 28, 28, 452, 164)
    return a.done()


def meters():
    a = shell()
    a.rect(240, 52, 241, 146, DIM)
    return a.done()


def cover():
    a = shell()
    a.rect(248, 57, 451, 58, DIM)
    return a.done()


def no_cover(base):
    """Shown when a track has no album art."""
    a = Art(240, 141)
    a.im.paste(base.crop((0, 27, 240, 168)).resize((240 * X, 141 * X), Image.NEAREST))
    a.rect(74, 6, 174, 136, (44, 6, 8))
    a.text(124, 68, "SOUND", 37, RED, "m")
    a.text(124, 112, "ONLY", 37, RED, "m")
    return a.done()


def updating():
    a = Art()
    a.kanji(16, 22, 92, 128, "更新中", CREAM)
    a.text(306, 149, "UPDATING", 45, ORANGE)
    a.rect(0, 172, W, H, RED)
    a.text(W / 2, 214, "DO NOT POWER OFF", 34, BG, "m")
    return a.done()


def power_off():
    """Every episode ends on this card: "to be continued"."""
    a = Art(bg=(0, 0, 0))
    a.kanji(238, 122, 70, 78, "つづく", CREAM)
    return a.done()


def set_time(box):
    a = Art(W, 195)
    frame(a, 28, 1, 452, 166)
    for row, names in enumerate((("YY", "MM", "DD"), ("HH", "MM", "SS"))):
        for col, name in enumerate(names):
            a.text(185 + 58 * col, 73 + 83 * row, name, 16, ORANGE, "m")
    im = a.done()
    for y in (12, 95):
        for x in (165, 223, 281):
            im.paste(box, (x, y))
    return im
