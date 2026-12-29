"""Run with FiiO's file:  ECHO_STOCK=ECHOV310.IMG python -m unittest discover tests"""
import os
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build
import listfont
from echofw import Firmware, rk_crc32

STOCK = os.environ.get("ECHO_STOCK")


@unittest.skipUnless(STOCK, "set ECHO_STOCK to FiiO's ECHOV310.IMG")
class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = Path(STOCK).read_bytes()
        cls.new = build.build(cls.stock)
        cls.a, cls.b = Firmware(cls.stock), Firmware(cls.new)

    def pixels(self, fw, r):
        return np.frombuffer(fw.raw(r), ">u2")

    def test_checksum_routine_matches_fiio(self):
        self.assertEqual(rk_crc32(self.stock[:-4]), struct.unpack("<I", self.stock[-4:])[0])

    def test_new_checksum_is_valid(self):
        self.assertEqual(rk_crc32(self.new[:-4]), struct.unpack("<I", self.new[-4:])[0])

    def test_code_and_tables_are_untouched(self):
        start, stride, _ = listfont.LARGE
        self.assertEqual(self.stock[:start], self.new[:start])         # program code and the small font
        self.assertEqual(self.stock[start + 65536 * stride:build.LANGUAGE_TABLE],
                         self.new[start + 65536 * stride:build.LANGUAGE_TABLE])
        first = self.a.base + 32 + 16 * self.a.count
        self.assertEqual(self.stock[self.a.base:first], self.new[self.a.base:first])
        last = self.a.base + max(r.offset + r.size for r in self.a.resources)
        self.assertEqual(self.stock[last:-4], self.new[last:-4])

    def test_only_latin_letters_were_redrawn(self):
        start, stride, height = listfont.LARGE
        ours = {ord(c) for c in listfont.characters()}
        for code in range(65536):
            at = start + code * stride
            old, new = self.stock[at:at + stride], self.new[at:at + stride]
            if old != new:
                self.assertIn(code, ours)
                step = new[2 * height] & 0x7F
                self.assertEqual(new[2 * height] & 0x80, 0x80)
                self.assertTrue(2 <= step <= 16)
                for k in range(height):                                # no ink beyond the letter's width
                    self.assertEqual(int.from_bytes(new[2 * k:2 * k + 2], "big") & (0xFFFF >> step - 1), 0)
        for char in "AZaz09éÜñ":
            at = start + ord(char) * stride
            self.assertNotEqual(self.stock[at:at + stride], self.new[at:at + stride], char)

    def test_what_fiio_updater_checks(self):
        end = struct.unpack_from("<I", self.new, 0x1F4)[0]
        self.assertEqual(self.new[0x1F8:0x200], b"RKnanoFW")
        self.assertEqual(self.new[:512], self.new[end:end + 512])

    def test_other_themes_are_untouched(self):
        for r in self.a.resources:
            if 98 <= r.index < 457 or r.index > 820:
                self.assertEqual(self.a.raw(r), self.b.raw(r), r.file)

    def test_transparent_pixels(self):
        for r in self.a.resources:
            if self.a.raw(r) == self.b.raw(r):
                continue
            old, new = self.pixels(self.a, r) == build.KEY, self.pixels(self.b, r) == build.KEY
            if r.name in build.KEYED:
                self.assertTrue((old == new).all(), r.file)
            else:
                self.assertFalse(new.any(), r.file)

    def test_every_theme_picture_was_replaced(self):
        same = [r.name for r in self.a.resources
                if 457 <= r.index <= 820 and r.width > 1 and self.a.raw(r) == self.b.raw(r)]
        self.assertEqual(same, [])

    def test_name_in_every_language(self):
        for at in build.name_fields(self.new):
            self.assertEqual(self.new[at:at + 200].decode("utf-16-le", "replace").split("\0")[0], "EVANGELION")

    def test_refuses_another_file(self):
        with self.assertRaises(SystemExit):
            build.build(self.stock[:-1] + b"\0")


if __name__ == "__main__":
    unittest.main()
