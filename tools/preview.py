"""Preview pictures made from the images inside a built .IMG.

    python tools/preview.py out/ECHOV311.IMG previews

Pictures, icons, digits and letters all come out of the firmware file. FiiO's code
places the text on the player, so here the positions and the sample words are made up.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from echofw import Firmware
from listfont import LARGE, SMALL, write

WHITE = (240, 240, 240)
ZOOM = 4


class Player:
    def __init__(self, path):
        fw = Firmware(Path(path).read_bytes())
        self.res = {r.name: r for r in fw.resources}
        self.fw = fw

    def get(self, name):
        return self.fw.image(self.res[name])

    def put(self, im, name, x, y):
        part = self.get(name)
        raw = np.frombuffer(self.fw.raw(self.res[name]), ">u2").reshape(part.height, part.width)
        im.paste(part, (x, y), Image.fromarray(((raw != 0xF800) * 255).astype(np.uint8)))

    def text(self, im, x, y, s, font=LARGE):
        write(self.fw.data, im, x, y, s, WHITE, font)

    def digits(self, im, x, y, s):
        for c in s:
            name = "BTIME_NUM_" + ("11" if c == ":" else "0" + c)
            self.put(im, name, x, y)
            x += self.res[name].width + 1

    def status(self, im):
        for name, x, y in (("BMUSIC_PLAY_STATE", 34, 7), ("BMUSIC_EQ_NOR", 54, 6), ("BMUSIC_LOOP_MODE04", 84, 6),
                           ("BCARDHAVE", 310, 6), ("BEARHAVE", 346, 5), ("BMUSIC_BATTERY05", 423, 6)):
            if name in self.res:
                self.put(im, name, x, y)

    def screens(self):
        for name, page in (("home-now-playing", "10"), ("home-library", "20"), ("home-files", "30"),
                           ("home-music-settings", "50"), ("home-text", "52"), ("home-system", "40")):
            im = self.get("BMAINMENUPAGE" + page)
            self.status(im)
            yield name, im
        yield "playing-cassette", self.cassette(0)
        im = self.get("BCLK00")
        for x in (38, 252):
            self.put(im, "CLK08", x, 57)
        self.playing(im, 34, 31, ((84, 159), (212, 159), (338, 159)))
        yield "playing-meters", im
        im = self.get("BMUSIC_BACKGROUND1")
        self.put(im, "BMUSIC_BACKGROUND2", 0, 27)
        self.playing(im, 250, 36, ((290, 70), (290, 98), (290, 127)), LARGE)
        yield "playing-cover", im
        im = self.get("BBROWSER_BACKGROUND1")
        self.status(im)
        self.put(im, "BSEL_ICON2", 31, 57)
        self.put(im, "BSEL_ICON4", 194, 29)
        for k, (icon, label) in enumerate((("BNOWPLAY", "Now playing"), ("BALLMUSIC_BLUE", "All songs"),
                                           ("BSINGER", "Artists"), ("BABLUM", "Albums"), ("BGENRE", "Genres"))):
            self.put(im, icon, 37, 30 + 29 * k)
            self.text(im, 74, 34 + 29 * k, label)
        for k, label in enumerate(("Track one", "Track two", "Track three", "Track four", "Track five")):
            self.put(im, "BBROWSER_FILETYPE_MUSIC" + ("_BLUE" if k == 0 else ""), 202, 32 + 29 * k)
            self.text(im, 232, 34 + 29 * k, label)
        yield "library", im
        im = self.get("BSM_COM_VOLUME_000")
        im.paste(self.get("BSM_COM_VOLUME_001"), (0, 27))
        for k, c in enumerate("24"):
            self.put(im, f"BP_GREENC{c}_(0.0)", 227 + 13 * k, 84)
        yield "volume", im
        yield "usb-choice", self.get("BUSB_DAC")
        yield "usb-dac", self.get("BUSB_PLAYER")
        yield "usb-data", self.get("BUSB_BACKGROUND")
        yield "updating", self.get("UPDATAEN")
        yield "power-off", self.get("POWEROFF0_(0.0)")

    def playing(self, im, x, y, spots, font=SMALL):
        self.status(im)
        self.text(im, x, y, "Song title")
        for (px, py), label in zip(spots, ("Artist", "Album", "Genre")):
            self.text(im, px, py, label, font)
        self.digits(im, 90, 190, "01:24")
        self.digits(im, 350, 190, "04:05")
        bar, rest = self.get("BFM_FREGUAGE"), self.get("BFM_FREGUAGE_BK")
        for px in range(145, 340):
            im.paste(bar if px < 212 else rest, (px, 196))

    def cassette(self, k):
        im = self.get("BMUSIC_BACKGROUND")
        names = [n for n in self.res if n.startswith("BRECORDER_RECORDING") and self.res[n].height == 134]
        im.paste(self.get(names[k % len(names)]), (0, 27))
        self.playing(im, 200, 37, ((102, 131), (222, 131), (364, 131)))
        return im


def main():
    player, out = Player(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    shots = list(player.screens())
    big = [(n, im.resize((480 * ZOOM, 222 * ZOOM), Image.NEAREST)) for n, im in shots]
    for name, im in big:
        im.save(out / f"{name}.png", optimize=True)
    for first in range(0, len(big), 4):
        sheet = Image.new("RGB", (960 * ZOOM + 120, 444 * ZOOM + 120), (44, 44, 52))
        for k, (_, im) in enumerate(big[first:first + 4]):
            sheet.paste(im, (40 + k % 2 * (480 * ZOOM + 40), 40 + k // 2 * (222 * ZOOM + 40)))
        sheet.save(out / f"sheet-{first // 4 + 1}.png", optimize=True)
    frames = [player.cassette(k).resize((1440, 666), Image.NEAREST) for k in range(15)]
    frames[0].save(out / "playing.gif", save_all=True, append_images=frames[1:], duration=90, loop=0)


if __name__ == "__main__":
    main()
