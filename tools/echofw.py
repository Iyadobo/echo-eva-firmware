"""Read and patch the bitmaps inside FiiO SNOWSKY ECHO firmware (RKNanoD).

Only same-size, in-place pixel replacement is done: no code, table, offset or
length in FiiO's image changes, only pixels and the final checksum.
"""
import re
import struct

import numpy as np
from PIL import Image

MAGIC = b"ROCK26IMAGERES"
META = 108
NAME = re.compile(r"^(.*?)_\((\d+),(\d+)\)\.BMP$", re.I)


def _crc_table():
    table = []
    for n in range(256):
        c = n << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C10DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
        table.append(c)
    return table


_TABLE = _crc_table()


def rk_crc32(data):
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _TABLE[(crc >> 24) ^ b]
    return crc


class Resource:
    def __init__(self, index, name, offset, width, height):
        self.index, self.file, self.offset = index, name, offset
        self.width, self.height = width, height
        m = NAME.match(name)
        self.name = m.group(1) if m else name.rsplit(".", 1)[0]
        self.x, self.y = (int(m.group(2)), int(m.group(3))) if m else (0, 0)

    @property
    def size(self):
        return self.width * self.height * 2


class Firmware:
    def __init__(self, data):
        self.data = bytearray(data)
        self.base, self.length = struct.unpack_from("<II", self.data, 0x14C)
        part = bytes(self.data[self.base:self.base + self.length])
        at = part.find(MAGIC)
        if at < 0:
            raise ValueError("no image table: not an ECHO firmware image")
        self.count = struct.unpack_from("<I", part, at + 16)[0]
        records = [struct.unpack_from("<HHIII", part, at + 32 + i * 16) for i in range(self.count)]
        first = re.search(rb"TEST0_\(0,0\)\.BMP", part)
        if not first:
            raise ValueError("no name table")
        self.resources = []
        for i, (w, h, _, size, offset) in enumerate(records):
            name = part[first.start() + i * META:][:64].split(b"\0")[0].decode("ascii").strip()
            if size != w * h * 2 or not name.upper().endswith(".BMP"):
                raise ValueError(f"image {i} ({name}) is not in the expected format")
            self.resources.append(Resource(i, name, offset, w, h))

    def raw(self, r):
        a = self.base + r.offset
        return bytes(self.data[a:a + r.size])

    def image(self, r):
        px = np.frombuffer(self.raw(r), ">u2").reshape(r.height, r.width).astype(np.uint32)
        rgb = np.stack([(px >> 11) * 255 // 31, ((px >> 5) & 63) * 255 // 63, (px & 31) * 255 // 31], -1)
        return Image.fromarray(rgb.astype(np.uint8))

    def replace(self, r, image):
        if image.size != (r.width, r.height):
            raise ValueError(f"{r.file}: need {r.width}x{r.height}, got {image.size}")
        a = np.asarray(image.convert("RGB")).astype(np.uint16)
        px = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
        at = self.base + r.offset
        self.data[at:at + r.size] = px.astype(">u2").tobytes()

    def finish(self):
        struct.pack_into("<I", self.data, len(self.data) - 4, rk_crc32(self.data[:-4]))
        return bytes(self.data)
