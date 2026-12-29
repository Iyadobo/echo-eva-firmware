"""The bitmap fonts FiiO's code uses for song titles, lists and menus.

Both fonts are plain tables indexed by Unicode. A character is one 16-bit row per
line, then a byte holding 0x80 + how far to move right. Latin letters, digits and
punctuation of the large font (titles and lists) are redrawn. The small one (artist
and album under a song) stays, because bolder letters would leave room for less text.
"""
import struct
import unicodedata
from pathlib import Path

GLYPHS = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "list-font.txt"
# start in the file, bytes per character, rows
SMALL = (0x17CCBC, 32, 12)
LARGE = (0x37E8C2, 33, 16)
TOP = 2                       # row of the large font where a capital starts
MARKS = {"\u0300": ("##.", ".##"), "\u0301": (".##", "##."), "\u0302": (".##.", "#..#"), "\u0303": (".#.#", "#.#."),
         "\u0308": ("##.##", "##.##"), "\u030a": (".##.", ".##."), "\u030c": ("#..#", ".##."),
         "\u0306": ("#..#", ".##."), "\u0304": ("####",), "\u0307": ("##", "##"), "\u030b": (".#.#", "#.#.")}
BELOW = {"\u0327": (".##", "..#", "##."), "\u0328": ("##.", ".##"), "\u0326": (".#", "#.")}


def load():
    """Character -> 14 rows of text art, all equally wide."""
    glyphs = {}
    for line in GLYPHS.read_text(encoding="utf-8").splitlines()[2:]:
        char, first, *rows = line.split()
        art = []
        for row in rows:
            row, _, times = row.partition("*")
            art += [row] * int(times or 1)
        blank = "." * len(art[0])
        if any(len(row) != len(blank) for row in art) or int(first) + len(art) > 14:
            raise ValueError(f"bad drawing for {char}")
        glyphs[char] = [blank] * int(first) + art + [blank] * (14 - int(first) - len(art))
    return glyphs


def place(char, glyphs):
    """The 16 finished rows of one character, or None if it is not ours to draw."""
    parts = unicodedata.normalize("NFD", char)
    base, marks = (char, "") if char in glyphs else (parts[0], parts[1:])
    if base not in glyphs or any(m not in MARKS and m not in BELOW for m in marks):
        return None
    art = glyphs["ı" if marks and base == "i" else base]
    if any(m in MARKS for m in marks) and "#" in art[0]:
        # a capital under an accent gives up the row most like the one above it
        twin = min(range(2, 10), key=lambda k: (sum(a != b for a, b in zip(art[k], art[k - 1])), abs(k - 5)))
        art = ["." * len(art[0])] + art[:twin] + art[twin + 1:]
    inked = [k for k, row in enumerate(art) if "#" in row]
    shapes = [(m, MARKS.get(m) or BELOW[m]) for m in marks]
    width = max(len(art[0]), *(len(shape[0]) for _, shape in shapes), 0)
    pad = (width - len(art[0])) // 2
    rows = ["." * width] * TOP + [("." * pad + row).ljust(width, ".") for row in art]
    for m, shape in shapes:
        at = TOP + inked[-1] + 1 if m in BELOW else max(0, TOP + inked[0] - 1 - len(shape))
        left = (width - len(shape[0]) + 1) // 2
        for k, line in enumerate(shape[:len(rows) - at]):
            line = ("." * left + line).ljust(width, ".")
            rows[at + k] = "".join("#" if "#" in pair else "." for pair in zip(rows[at + k], line))
    return rows


def characters():
    return [chr(c) for c in (*range(0x21, 0x7F), *range(0xC0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C,
                             0x201D, 0x2026)]


def apply(data):
    """Write the letters into the large font; returns the byte ranges that changed."""
    glyphs, changed = load(), []
    start, stride, height = LARGE
    for char in characters():
        rows = place(char, glyphs)
        at = start + ord(char) * stride
        if rows is None or data[at + 2 * height] & 0x80 == 0:      # not drawn, or FiiO's font lacks it
            continue
        if len(rows) != height or len(rows[0]) > 15:
            raise SystemExit(f"{char!r} does not fit")
        bits = (int(row.replace(".", "0").replace("#", "1").ljust(16, "0"), 2) for row in rows)
        data[at:at + 2 * height + 1] = struct.pack(">16HB", *bits, 0x80 | len(rows[0]) + 1)
        changed.append((at, at + 2 * height + 1))
    return changed


def write(data, image, x, y, text, fill, font=LARGE):
    """Draw text for the previews, straight from the font inside a firmware file."""
    start, stride, height = font
    for char in text:
        at = start + ord(char) * stride
        for k in range(height):
            bits = int.from_bytes(data[at + 2 * k:at + 2 * k + 2], "big")
            for c in range(16):
                if bits >> (15 - c) & 1 and x + c < image.width and y + k < image.height:
                    image.putpixel((x + c, y + k), fill)
        x += data[at + 2 * height] & 0x7F or 4      # a space says 0; 4 is a guess at what FiiO's code uses
    return x
