"""Evangelion-inspired artwork for the 480x222 ECHO screen, drawn in code."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
W, H, X = 480, 222, 4
BG = (8, 4, 8)
ORANGE, RED, GREEN = (240, 135, 36), (227, 28, 24), (94, 227, 155)
CREAM, GOLD = (244, 232, 220), (243, 215, 106)
DIM, FAINT = (128, 64, 14), (48, 24, 12)
SEL = (168, 52, 8)       # about as bright as the stock grey bar, so FiiO's text stays readable
DIALOG = (176, 88, 16)   # same idea for pop-up boxes
_cache = {}


def font(size, kind="700"):
    name = "NotoSerifJP-Black-subset.otf" if kind == "jp" else f"BarlowCondensed-{kind}.ttf"
    return _cache.setdefault((size, kind), ImageFont.truetype(str(FONTS / name), round(size * X)))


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

    def text(self, x, y, s, size, fill, kind="700", anchor="ls", spacing=0):
        f = font(size, kind)
        if not spacing:
            self.d.text((x * X, y * X), s, fill, f, anchor)
            return x + f.getlength(s) / X
        for c in s:
            self.d.text((x * X, y * X), c, fill, f, "ls")
            x += f.getlength(c) / X + spacing
        return x

    def hexagon(self, x, y, r, fill=None, line=None, width=1, turn=0):
        self.poly([(x + r * math.cos(math.radians(turn + 60 * k)), y + r * math.sin(math.radians(turn + 60 * k)))
                   for k in range(6)], fill, line, width)

    def hazard(self, x0, y0, x1, y1, a=ORANGE, b=BG, step=8):
        tile = Art(x1 - x0, y1 - y0, b)
        h = y1 - y0
        for x in range(-h - step * 2, x1 - x0 + step, step * 2):
            tile.poly([(x, h), (x + step, h), (x + step + h, 0), (x + h, 0)], a)
        self.im.paste(tile.im, (x0 * X, y0 * X))

    def done(self):
        return self.im.resize((self.w, self.h), Image.BOX)


def icon(a, kind, x, y, s, c, bg):
    """Menu icons centred on x, y inside a box of side s."""
    u, w = s / 20, s / 10
    if kind == "folder":
        a.poly([(x - 9*u, y - 7*u), (x - 2*u, y - 7*u), (x + u, y - 4*u), (x + 9*u, y - 4*u), (x + 9*u, y + 7*u),
                (x - 9*u, y + 7*u)], line=c, width=w)
    elif kind == "library":
        for k, end in ((-6, 9), (-1, 1), (4, 0)):
            a.line([(x - 9*u, y + k*u), (x + end*u, y + k*u)], c, w)
        a.line([(x + 6*u, y + 6*u), (x + 6*u, y - 2*u), (x + 10*u, y - u)], c, w)
        a.disc(x + 4*u, y + 6*u, 2.8*u, c)
    elif kind == "note":
        a.line([(x - 4*u, y + 6*u), (x - 4*u, y - 7*u), (x + 7*u, y - 9*u), (x + 7*u, y + 4*u)], c, w)
        a.disc(x - 6.4*u, y + 6*u, 3.2*u, c)
        a.disc(x + 4.6*u, y + 4*u, 3.2*u, c)
    elif kind == "book":
        a.poly([(x - 6*u, y - 9*u), (x + 7*u, y - 9*u), (x + 7*u, y + 8*u), (x - 6*u, y + 8*u)], line=c, width=w)
        for k in (-4, 0, 4):
            a.line([(x - 2.5*u, y + k*u), (x + 3.5*u, y + k*u)], c, w * .8)
    elif kind == "tune":
        for k, p in ((-7, 3), (0, -4), (7, 1)):
            a.line([(x + k*u, y - 9*u), (x + k*u, y + 9*u)], c, w * .8)
            a.rect(x + (k - 3)*u, y + (p - 2)*u, x + (k + 3)*u, y + (p + 2)*u, c)
    elif kind == "gear":
        for k in range(8):
            t = math.radians(45 * k)
            a.line([(x + 5*u*math.cos(t), y + 5*u*math.sin(t)), (x + 9.5*u*math.cos(t), y + 9.5*u*math.sin(t))], c, 3.4*u)
        a.disc(x, y, 6.6*u, c)
        a.disc(x, y, 2.9*u, bg)


MENU = [("folder", "FILE BROWSER", "記録"), ("library", "MUSIC LIBRARY", "音楽庫"), ("note", "NOW PLAYING", "再生"),
        ("book", "TEXT READER", "文書"), ("tune", "MUSIC SETTINGS", "調整"), ("gear", "SYSTEM SETTINGS", "設定")]


def shell(footer=True):
    """Everything outside the areas FiiO's code draws text into."""
    a = Art()
    a.rect(0, 25.5, W, 26.5, DIM)
    a.hexagon(14, 13, 6, line=RED, width=1.6)
    a.poly([(461, 7), (473, 7), (467, 18)], line=ORANGE, width=1.5)
    if footer:
        a.rect(0, 176, W, 177, DIM)
        a.hazard(8, 188, 66, 212, ORANGE, BG, 7)
        a.hazard(414, 188, 472, 212, ORANGE, BG, 7)
        a.rect(8, 216, 472, 217, FAINT)
    return a


def home(page):
    kind, title, jp = MENU[page]
    a = shell(False)
    a.text(26, 50, f"SECTION {page + 1:02d}", 13, ORANGE, spacing=1.4)
    for k in range(6):
        a.rect(112 + k * 17, 42, 125 + k * 17, 47, ORANGE if k == page else FAINT)
    size = 47 if len(title) < 13 else 40
    a.text(24, 98, title, size, CREAM)
    a.text(25, 142, jp, 32, RED, "jp")
    a.hazard(136, 124, 284, 134, ORANGE, BG, 6)
    # Hexagon field behind the page icon
    cx, cy, r = 384, 92, 40
    for dx, dy in ((0, -2), (0, 2), (1, -1), (1, 1), (-1, -1), (-1, 1)):
        a.hexagon(cx + dx * r * 1.56, cy + dy * r * .9, r - 3, line=FAINT, width=1.2)
    a.rect(0, 0, W, 25.5, BG)
    a.hexagon(14, 13, 6, line=RED, width=1.6)
    a.poly([(461, 7), (473, 7), (467, 18)], line=ORANGE, width=1.5)
    a.rect(0, 25.5, W, 26.5, DIM)
    a.hexagon(cx, cy, r, BG, RED, 2.5)
    a.hexagon(cx, cy, r - 6, line=ORANGE, width=1)
    icon(a, kind, cx, cy, 36, CREAM, BG)
    a.rect(0, 160, W, H, BG)
    a.rect(0, 160, W, 161, DIM)
    for k, (name, _, _) in enumerate(MENU):
        x0 = 27 + k * 71.5
        on = k == page
        pts = [(x0 + 8, 170), (x0 + 68, 170), (x0 + 60, 210), (x0, 210)]
        a.poly(pts, ORANGE if on else (20, 12, 12), ORANGE if on else DIM, 1.2)
        icon(a, name, x0 + 34, 190, 21, BG if on else ORANGE, ORANGE if on else (20, 12, 12))
    return a.done()


def reel(a, x, y, t, r=35):
    """One reel. t runs 0..1 over the loop; every part repeats after a sixth of a turn."""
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


def scope(a, t, x0=192, x1=288, y=93):
    a.rect(x0, y - 23, x1, y + 23, BG, DIM, 1)
    for x in range(x0 + 12, x1, 12):
        a.line([(x, y - 22), (x, y + 22)], FAINT, .7)
    a.line([(x0, y), (x1, y)], FAINT, .7)
    for color, phase, amp in ((GREEN, .5, 11), (ORANGE, 0, 16)):
        a.line([(x, y + amp * math.sin((x - x0) / (x1 - x0) * math.tau * 2 - (t + phase) * math.tau)
                 * math.sin((x - x0) / (x1 - x0) * math.pi)) for x in np.arange(x0 + 1, x1 - 1, .5)], color, 1.5)


def sides(a, left, left_jp, right, right_jp):
    a.text(18, 88, left, 12, ORANGE, spacing=1)
    a.text(18, 111, left_jp, 19, RED, "jp")
    a.text(392, 88, right, 12, ORANGE, spacing=1)
    a.text(392, 111, right_jp, 19, RED, "jp")
    for k in range(5):
        a.rect(18 + k * 9, 116, 25 + k * 9, 118, DIM)
        a.rect(392 + k * 9, 116, 399 + k * 9, 118, DIM)


def cassette(t):
    a = shell()
    reel(a, 147, 93, t)
    reel(a, 333, 93, t)
    scope(a, t)
    sides(a, "SOUND", "音響", "PLAYBACK", "再生")
    return a.done()


def volume(t):
    a = shell()
    reel(a, 147, 93, t)
    reel(a, 333, 93, t)
    a.rect(190, 70, 290, 116, BG, DIM, 1)
    sides(a, "OUTPUT", "音量", "LEVEL", "調整")
    return a.done()


def tabs(a, chosen):
    for k, name in enumerate(("USB DATA", "USB DAC")):
        x0, on = 76 + k * 166, k == chosen
        a.poly([(x0 + 8, 182), (x0 + 162, 182), (x0 + 154, 212), (x0, 212)], ORANGE if on else (20, 12, 12),
               ORANGE if on else DIM, 1.2)
        a.text(x0 + 81, 197, name, 20, BG if on else ORANGE, anchor="mm")


def usb_choice(t, chosen):
    a = shell()
    reel(a, 147, 93, t)
    reel(a, 333, 93, t)
    scope(a, t)
    sides(a, "EXTERNAL", "外部", "LINK", "接続")
    tabs(a, chosen)
    return a.done()


def usb_player(t):
    a = shell()
    reel(a, 147, 93, t)
    reel(a, 333, 93, t)
    a.rect(190, 70, 290, 116, BG, RED, 1.4)
    a.text(240, 93, "USB DAC", 25, CREAM, anchor="mm")
    sides(a, "EXTERNAL", "外部", "LINK", "接続")
    a.text(240, 201, "DIGITAL INPUT", 17, ORANGE, anchor="ms")
    return a.done()


def usb_data():
    a = shell()
    a.poly([(160, 52), (246, 52), (246, 108), (160, 108)], line=ORANGE, width=3)
    a.line([(203, 108), (203, 120)], ORANGE, 3)
    a.line([(178, 121), (228, 121)], ORANGE, 3)
    a.text(203, 80, "DATA", 27, CREAM, anchor="mm")
    a.line([(246, 80), (272, 80)], RED, 3)
    a.hexagon(300, 80, 26, line=RED, width=3)
    a.hexagon(300, 80, 12, RED)
    a.text(203, 154, "CONNECTED", 20, ORANGE, anchor="ms")
    a.text(300, 153, "接続", 19, RED, "jp", "ms")
    return a.done()


def frame(a, x0, y0, x1, y1, c=ORANGE):
    a.rect(x0, y0, x1, y1, line=DIM, width=1)
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            a.line([(x + sx * 12, y + sy), (x + sx, y + sy), (x + sx, y + sy * 12)], c, 2)


def browser():
    a = shell()
    for x0, x1 in ((29, 191), (193, 452)):
        for y in (56.5, 85.5, 114.5, 143.5):
            a.line([(x0, y), (x1, y)], FAINT, 1)
        frame(a, x0, 27.5, x1, 173)
    a.text(240, 201, "ARCHIVE", 15, DIM, anchor="ms", spacing=0)
    return a.done()


def panel():
    a = shell()
    frame(a, 28, 28, 452, 164)
    return a.done()


def meters():
    a = shell()
    for x0 in (52, 266):
        frame(a, x0, 49, x0 + 176, 141, RED)
        for k in range(1, 8):
            a.line([(x0 + k * 22, 51), (x0 + k * 22, 139)], (20, 12, 12), .7)
    a.text(140, 137, "L", 14, DIM, anchor="ms")
    a.text(354, 137, "R", 14, DIM, anchor="ms")
    return a.done()


def cover():
    a = shell()
    frame(a, 241, 28, 451, 173)
    a.line([(243, 57), (449, 57)], DIM, 1)
    return a.done()


def no_cover(base):
    """Shown when a track has no album art."""
    a = Art(240, 141)
    a.im.paste(base.crop((0, 27, 240, 168)).resize((240 * X, 141 * X), Image.NEAREST))
    a.rect(62, 6, 182, 134, (0, 0, 0), RED, 2)
    a.rect(67, 11, 177, 129, line=(96, 8, 8), width=1)
    a.text(122, 58, "SOUND", 38, RED, anchor="ms")
    a.text(122, 90, "ONLY", 38, RED, anchor="ms")
    a.text(122, 118, "音響", 19, RED, "jp", "ms")
    return a.done()


def message(lines, jp, color=ORANGE):
    a = Art(bg=(0, 0, 0))
    a.hazard(0, 0, W, 20, color, (0, 0, 0), 14)
    a.hazard(0, 202, W, 222, color, (0, 0, 0), 14)
    a.text(240, 98, lines[0], 46, CREAM, anchor="ms")
    a.text(240, 132, lines[1], 24, color, anchor="ms")
    a.text(240, 176, jp, 30, RED, "jp", "ms")
    for x in (58, 422):
        a.hexagon(x, 111, 32, line=RED, width=3)
        a.hexagon(x, 111, 22, line=color, width=1.5)
        a.text(x, 111, "!", 34, RED, anchor="mm")
    return a.done()


def set_time(box):
    a = Art(W, 195)
    frame(a, 28, 1, 452, 166)
    for row, names in enumerate((("YY", "MM", "DD"), ("HH", "MM", "SS"))):
        for col, name in enumerate(names):
            a.text(185 + 58 * col, 66 + 83 * row, name, 14, ORANGE, anchor="ms")
    im = a.done()
    for y in (12, 95):
        for x in (165, 223, 281):
            im.paste(box, (x, y))
    return im
