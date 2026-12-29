"""Build the Evangelion ECHO firmware from FiiO's own ECHOV310.IMG.

    python tools/build.py ECHOV310.IMG out/ECHOV311.IMG
"""
import argparse
import hashlib
import struct
from pathlib import Path

import numpy as np
from PIL import Image

import evaart as art
import listfont
from echofw import Firmware

STOCK_SHA256 = "331434d6c14d8046b81d06581097cf25f6e56419e6ee4bd9ac1a2837d323ec60"
KEY = 0xF800                      # FiiO's code treats pure red as transparent in some images
KEYED = {"BLOWPOWER", "BWARNING_BOX", "BMUSIC_A_B_MODE_BACK", "BMUSIC_A_MODE", "BMUSIC_A_B_MODE",
         *(f"BRECORDER_RECORDING{n}" for n in (11, 12, 18, 19)), *(f"BUSB_DACSHOW{n}" for n in range(1, 6))}
REELS = [f"BRECORDER_RECORDING{n}" for n in (*range(1, 11), *range(13, 18))]
PAGES = {"BMAINMENUPAGE30": 0, "BMAINMENUPAGE20": 1, "BMAINMENUPAGE10": 2,
         "BMAINMENUPAGE52": 3, "BMAINMENUPAGE50": 4, "BMAINMENUPAGE40": 5}
# Background scraps FiiO's code redraws to erase old text: name -> (screen, x, y)
SCRAPS = {"BMUSIC_BOTTOM": ("cassette", 30, 37), "BMUSIC_BOTTOMA": ("cover", 245, 36),
          "BMUSIC_BOTTOMB": ("meters", 30, 31), "BSEL_ICONPART0A": ("cover", 280, 70),
          "BSEL_ICONPART0B": ("cover", 280, 98), "BSEL_ICONPART0C": ("cover", 280, 127),
          "BSEL_ICONPART0D": ("meters", 82, 159), "BSEL_ICONPART0E": ("meters", 210, 159),
          "BSEL_ICONPART0F": ("meters", 336, 159), "BMUSIC_ID2_1": ("cassette", 100, 130),
          "BMUSIC_ID2_2": ("cassette", 220, 130), "BMUSIC_ID2_3": ("cassette", 362, 130),
          "BBROWSER_BACKGROUND": ("browser", 0, 27), "BMUSIC_B": ("cover", 38, 48)}
FLAT = {"BMUSIC_SLIDERBK": art.BG, "BAKEY32": art.BG, "BAKEY32A": art.BG, "BPLAY_TIME0": art.BG,
        "BPLAY_TIME1": art.BG, "BFM_FREGUAGE": art.ORANGE, "BFM_FREGUAGE_BK": art.FAINT,
        "BPLAY_SCROLL": art.ORANGE, "BPLAY_SCROLLBLANK": art.FAINT, "BSM_COM_VOLUME_006": art.ORANGE,
        "BSM_COM_VOLUME_007": art.DIM, "BTIME_BACK_BOXE": art.ORANGE, "BTIME_BACK_BOXF": (40, 20, 12)}
# Number pictures: what the entries after 0-9 show
COUNTERS = {"BFILE_NUMBER_UP": "/:", "BTIME_NUM1_": "-:", "BTIME_NUM3_": "/", "BTIME_NUM_": "-:", "BVOLNUM_": ""}
NAMES = 0x770D66                  # "Galaxy Green" in the first language; ours is one entry earlier
LANGUAGE_TABLE, LANGUAGES, NAME_STRIDE, NAME_BYTES = 0x75A812, 21, 258, 200
TITLE = "EVANGELION"
DISC = (15, 12, 11)              # centre and radius of the round menu icons


def split(image):
    a = np.asarray(image.convert("RGB")).astype(float)
    light = a @ (.299, .587, .114)
    return a, light, a.max(-1) - a.min(-1)


def mix(a, b, t):
    return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * np.clip(t, 0, 1)[..., None]


def disc(image):
    """The round menu icons: FiiO's symbol on a clean new disc, without the noise of the original."""
    _, light, _ = split(image)
    edge = np.median(np.concatenate([light[0], light[-1]]))
    chosen = edge > 62
    low, high = (180, 240) if chosen else (120, 225)
    symbol = np.clip((light - low) / (high - low), 0, 1)
    k = 8
    y, x = np.mgrid[0:25 * k, 0:29 * k] / k + .5 / k
    inside = (np.hypot(x - DISC[0], y - DISC[1]) < DISC[2]).reshape(25, k, 29, k).mean((1, 3))
    under, fill, ink = (art.SEL, art.ORANGE, (16, 4, 4)) if chosen else (art.BG, (84, 40, 10), art.ORANGE)
    out = mix(np.broadcast_to(np.array(under, float), (25, 29, 3)), fill, inside)
    return Image.fromarray(mix(out, ink, symbol * (inside > 0)).round().astype(np.uint8))


def tone(image, ink=art.CREAM, ground=None, grooves=False, boost=1.0, red_ink=art.RED):
    """Recolour a small grey UI part, keeping its shape and contrast."""
    a, light, sat = split(image)
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]).round().astype(int)
    values, counts = np.unique(edge, axis=0, return_counts=True)
    if ground is None:
        ground = float(values[counts.argmax()] @ (.299, .587, .114))
    if ground > 200:
        base, ground = np.array(art.BG), 0.0
    elif ground > 100:
        base = np.array(art.DIALOG)
    elif ground > 62:
        base = np.array(art.SEL)
    else:
        base = np.array(art.BG)
    span = np.clip((light - ground - 14) / (238 - ground - 14), 0, 1)      # 14: compression noise
    out = mix(base, ink, span ** boost)
    if grooves:   # slider tracks, darker than their surroundings
        out = np.where((light < ground - 10)[..., None], art.FAINT, out)
    strong = sat > 60
    red = strong & (a[..., 0] > 1.6 * a[..., 1]) & (a[..., 0] > 1.6 * a[..., 2])
    green = strong & (a[..., 1] > 1.3 * a[..., 0]) & (a[..., 1] > 1.3 * a[..., 2])
    out = np.where(red[..., None], mix(base, red_ink, a[..., 0] / 235), out)
    out = np.where(green[..., None], mix(base, art.GREEN, a[..., 1] / 235), out)
    out = np.where((strong & ~red & ~green)[..., None], np.maximum(a, base), out)
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def stamp(target, stock, box, ink=art.ORANGE, floor=95):
    """Copy only the bright marks (scales, symbols) of a stock screen onto a new one."""
    a, light, sat = split(stock.crop(box))
    under = np.asarray(target.crop(box)).astype(float)
    out = under + (np.asarray(ink, float) - under) * np.clip((light - floor) / (225 - floor), 0, 1)[..., None]
    red = (sat > 70) & (a[..., 0] > 1.6 * a[..., 1])
    out = np.where(red[..., None], under + (np.array(art.RED) - under) * np.clip(a[..., :1] / 235, 0, 1), out)
    target.paste(Image.fromarray(out.clip(0, 255).astype(np.uint8)), box[:2])
    return target


def warm(image):
    """Turn the cyan of the shared start-up and charging art orange."""
    a, light, sat = split(image)
    out = np.where((sat > 24)[..., None], mix((0, 0, 0), art.ORANGE, a.max(-1) / 235), a)
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


class Theme:
    def __init__(self, firmware):
        self.fw = firmware
        self.stock = {r.name: firmware.image(r) for r in firmware.resources}
        s = self.stock
        self.screens = {"meters": art.meters(), "cover": art.cover(), "browser": art.browser(),
                        "cassette": self.symbols(art.cassette(0), s["BMUSIC_BACKGROUND"], 0)}
        stamp(self.screens["meters"], s["BCLK00"], (52, 50, 440, 130))
        for box in ((60, 150, 82, 174), (188, 150, 210, 174), (314, 150, 336, 174)):
            stamp(self.screens["meters"], s["BCLK00"], box)
        stamp(self.screens["cover"], s["BMUSIC_BACKGROUND1"], (258, 64, 280, 146))

    @staticmethod
    def symbols(target, stock, top):
        for box in ((80, 125, 99, 145), (198, 125, 219, 146), (342, 125, 362, 144)):
            stamp(target, stock, (box[0], box[1] - top, box[2], box[3] - top))
        return target

    @staticmethod
    def dots(screen, chosen):
        for k, x in enumerate((220, 259)):
            for y in range(41, 48):
                for px in range(x - 3, x + 4):
                    if (px - x) ** 2 + (y - 44) ** 2 <= 10:
                        screen.putpixel((px, y), art.ORANGE if k == chosen else art.DIM)
        return screen

    def volume(self, name, t, top, size):
        """The volume page: our art plus FiiO's level scale and + VOL - text."""
        screen, stock = art.volume(t), self.stock[name]
        part = screen.crop((0, top, size[0], top + size[1]))
        stamp(part, stock, (75, 36 - top, 400, 56 - top), floor=60) if top else None
        return stamp(part, stock, (190, 128 - top, 295, 146 - top))

    def draw(self, r):
        """The new picture for one image, or None to leave FiiO's."""
        n, size = r.name, (r.width, r.height)
        if r.index < 98:
            if n.startswith("POWEROFF0"):
                return art.power_off()
            if n in ("UPDATAEN", "UPDATACH"):
                return art.updating()
            if "POWERON" in n or n.startswith("CHARGELEVEL"):
                return warm(self.stock[n])
            return None
        if not 457 <= r.index <= 820 or r.width < 2 and n not in FLAT:
            return None
        if n in FLAT:
            return Image.new("RGB", size, FLAT[n])
        if n in PAGES:
            return art.home(PAGES[n])
        if n in SCRAPS:
            screen, x, y = SCRAPS[n]
            return self.screens[screen].crop((x, y, x + r.width, y + r.height))
        if n in REELS:
            t = REELS.index(n) / len(REELS)
            return self.symbols(art.cassette(t).crop((0, 27, 480, 27 + r.height)), self.stock[n], 27)
        if n.startswith("BRECORDER_RECORDING"):
            return self.screens["cassette"].crop((0, 0, *size))
        full = {"BCLK00": "meters", "BMUSIC_BACKGROUND": "cassette", "BMUSIC_BACKGROUND1": "cover",
                "BBROWSER_BACKGROUND1": "browser"}
        if n in full:
            return self.screens[full[n]]
        if n == "BMDB_BACKGROUND":
            return art.panel()
        if n == "BMUSIC_BACKGROUND2":
            return art.no_cover(self.screens["cover"])
        if n == "BUSB_BACKGROUND":
            return art.usb_data()
        if n == "BTIME_BACK_BOX":
            return art.set_time(Image.new("RGB", (40, 40), FLAT["BTIME_BACK_BOXF"]))
        if n in ("BUSB_DATA", "BUSB_DAC"):
            chosen = int(n == "BUSB_DAC")
            return self.dots(art.usb_choice(0, chosen), chosen)
        if n.startswith("BUSB_DACSHOW"):
            return art.usb_choice(int(n[-1]) / 5 - .2, 0).crop((0, 27, r.width, 27 + r.height))
        if n == "BUSB_PLAYER":
            return art.usb_player(0)
        if n.startswith("BUSB_PLAYER"):
            return art.usb_player((int(n[-1], 16) - 1) / 15).crop((0, 27, r.width, 27 + r.height))
        if n.startswith("BSM_COM_VOLUME_00") and n[-1] in "012345":
            step = int(n[-1])
            return self.volume(n, max(step - 1, 0) / 5, 27 if step else 0, size)
        for prefix, extra in COUNTERS.items():
            if n.startswith(prefix) and n[len(prefix):].isdigit():
                ground = FLAT["BTIME_BACK_BOXF"] if prefix == "BTIME_NUM1_" else art.BG
                return art.countdown(("0123456789" + extra)[int(n[len(prefix):])], *size, ground)
        if n.startswith("BP_GREENC"):
            return art.countdown(n[9], *size)
        if size == (29, 25):
            return disc(self.stock[n])
        digits = ("BVOLNUM", "BMUSIC_EQ", "BSETMENU", "BKEY4",
                  "BSM_COM", "BKEYCHANGE")
        ink = art.ORANGE if n.startswith(digits) else art.CREAM
        if "BATT" in n or "SORTBAK" in n:          # white outline round a dark middle
            return tone(self.stock[n], ink, ground=41.0)
        if 733 <= r.index <= 739:                  # the coloured SQ, HR and DSD badges
            return tone(self.stock[n], ink, ground=24.0)
        if n == "BLOWPOWER":
            return tone(self.stock[n], ink, red_ink=(48, 4, 4))
        if n.startswith("BSETMENU"):
            return tone(self.stock[n], ink, grooves=True)
        if n in ("BSM_COM_VOLUME_009", "BVOLNUM_X", "BKEYCHANGE"):
            return tone(self.stock[n], ink, grooves=n == "BVOLNUM_X", boost=.55)
        return tone(self.stock[n], ink)

    def apply(self):
        changed = []
        for r in self.fw.resources:
            picture = self.draw(r)
            if picture is None:
                continue
            before = np.frombuffer(self.fw.raw(r), ">u2")
            self.fw.replace(r, picture)
            at = self.fw.base + r.offset
            now = np.frombuffer(bytes(self.fw.data[at:at + r.size]), ">u2").copy()
            now[now == KEY] = 0xE8E3
            if r.name in KEYED:
                now[before == KEY] = KEY
            self.fw.data[at:at + r.size] = now.tobytes()
            changed.append((at, at + r.size))
        return changed


def name_fields(data):
    table = [struct.unpack_from("<I", data, LANGUAGE_TABLE + 2 + 4 * k)[0] for k in range(LANGUAGES)]
    return [NAMES - NAME_STRIDE + offset - table[0] for offset in table]


def rename(data):
    fields = []
    if data[NAMES:NAMES + 6].decode("utf-16-le") != "星瀚绿":
        raise SystemExit("theme names are not where they should be")
    for at in name_fields(data):
        old = bytes(data[at:at + NAME_BYTES]).decode("utf-16-le", "replace").split("\0")[0]
        width = max(len(old), len(TITLE)) * 2 + 2
        data[at:at + width] = TITLE.encode("utf-16-le").ljust(width, b"\0")
        fields.append((at, at + width))
    return fields


def check_only(stock, new, allowed):
    """Prove that nothing but pictures, list letters, the theme's name and the checksum changed."""
    if len(stock) != len(new):
        raise SystemExit("size changed")
    differs = np.frombuffer(stock, np.uint8) != np.frombuffer(new, np.uint8)
    for start, end in allowed:
        differs[start:end] = False
    if differs.any():
        raise SystemExit(f"unexpected change at {int(differs.argmax()):#x}")


def build(stock):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA256:
        raise SystemExit("this is not FiiO's ECHOV310.IMG (V3.1.0)")
    fw = Firmware(stock)
    allowed = Theme(fw).apply() + listfont.apply(fw.data) + rename(fw.data) + [(len(stock) - 4, len(stock))]
    new = fw.finish()
    check_only(stock, new, allowed)
    return new


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stock", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    new = build(a.stock.read_bytes())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(new)
    print(f"{a.out}  {len(new)} bytes\nSHA-256 {hashlib.sha256(new).hexdigest()}")


if __name__ == "__main__":
    main()
