"""Draw a real app icon with nothing but the standard library.

No Pillow, no fonts on disk: a 5x7 bitmap font covers A-Z and 0-9, and the PNG
encoder below is ~20 lines. The result is a rounded square with a soft gradient
and the app's initial, emitted at every density Android asks for.
"""
import re
import struct
import zlib

SIZES = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
MAX_TITLE = 40

# 5x7 glyphs, one string per row, '#' is ink. Kept tiny on purpose.
_FONT = {
    'A': ('01110', '10001', '10001', '11111', '10001', '10001', '10001'),
    'B': ('11110', '10001', '10001', '11110', '10001', '10001', '11110'),
    'C': ('01110', '10001', '10000', '10000', '10000', '10001', '01110'),
    'D': ('11110', '10001', '10001', '10001', '10001', '10001', '11110'),
    'E': ('11111', '10000', '10000', '11110', '10000', '10000', '11111'),
    'F': ('11111', '10000', '10000', '11110', '10000', '10000', '10000'),
    'G': ('01110', '10001', '10000', '10111', '10001', '10001', '01110'),
    'H': ('10001', '10001', '10001', '11111', '10001', '10001', '10001'),
    'I': ('11111', '00100', '00100', '00100', '00100', '00100', '11111'),
    'J': ('00111', '00010', '00010', '00010', '00010', '10010', '01100'),
    'K': ('10001', '10010', '10100', '11000', '10100', '10010', '10001'),
    'L': ('10000', '10000', '10000', '10000', '10000', '10000', '11111'),
    'M': ('10001', '11011', '10101', '10101', '10001', '10001', '10001'),
    'N': ('10001', '11001', '10101', '10011', '10001', '10001', '10001'),
    'O': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
    'P': ('11110', '10001', '10001', '11110', '10000', '10000', '10000'),
    'Q': ('01110', '10001', '10001', '10001', '10101', '10010', '01101'),
    'R': ('11110', '10001', '10001', '11110', '10100', '10010', '10001'),
    'S': ('01111', '10000', '10000', '01110', '00001', '00001', '11110'),
    'T': ('11111', '00100', '00100', '00100', '00100', '00100', '00100'),
    'U': ('10001', '10001', '10001', '10001', '10001', '10001', '01110'),
    'V': ('10001', '10001', '10001', '10001', '10001', '01010', '00100'),
    'W': ('10001', '10001', '10001', '10101', '10101', '11011', '10001'),
    'X': ('10001', '10001', '01010', '00100', '01010', '10001', '10001'),
    'Y': ('10001', '10001', '01010', '00100', '00100', '00100', '00100'),
    'Z': ('11111', '00001', '00010', '00100', '01000', '10000', '11111'),
    '0': ('01110', '10001', '10011', '10101', '11001', '10001', '01110'),
    '1': ('00100', '01100', '00100', '00100', '00100', '00100', '01110'),
    '2': ('01110', '10001', '00001', '00010', '00100', '01000', '11111'),
    '3': ('11110', '00001', '00001', '01110', '00001', '00001', '11110'),
    '4': ('00010', '00110', '01010', '10010', '11111', '00010', '00010'),
    '5': ('11111', '10000', '11110', '00001', '00001', '10001', '01110'),
    '6': ('00110', '01000', '10000', '11110', '10001', '10001', '01110'),
    '7': ('11111', '00001', '00010', '00100', '01000', '01000', '01000'),
    '8': ('01110', '10001', '10001', '01110', '10001', '10001', '01110'),
    '9': ('01110', '10001', '10001', '01111', '00001', '00010', '01100'),
}


def initial(title):
    """The letter to draw: first letter of the name, else a neutral mark."""
    letters = re.sub(r'[^A-Za-z0-9]', '', title or '')
    return (letters[:1] or 'A').upper()


def _chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data +
            struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF))


def _png(size, rows):
    raw = b''.join(b'\x00' + bytes(row) for row in rows)
    return (b'\x89PNG\r\n\x1a\n' +
            _chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) +
            _chunk(b'IDAT', zlib.compress(raw, 9)) +
            _chunk(b'IEND', b''))


def _rounded(x, y, size, radius):
    """True when a pixel is inside a rounded square of this size."""
    cx = min(max(x, radius), size - 1 - radius)
    cy = min(max(y, radius), size - 1 - radius)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2 or (
        radius <= x < size - radius or radius <= y < size - radius)


def render(title, size):
    """One square PNG of the given size."""
    letter = _FONT.get(initial(title), _FONT['A'])
    radius = max(2, size // 5)
    glyph_h = int(size * 0.44)
    scale = max(1, glyph_h // 7)
    glyph_w = scale * 5
    left = (size - glyph_w) // 2
    top = (size - scale * 7) // 2
    rows = []
    for y in range(size):
        ratio = y / max(1, size - 1)
        base = (int(34 + 46 * ratio), int(48 + 34 * ratio), int(120 + 70 * ratio))
        row = []
        for x in range(size):
            if not _rounded(x, y, size, radius):
                row.extend((0, 0, 0, 0))
                continue
            r, g, b = base
            # the initial, drawn with the same soft edge
            gx, gy = (x - left) // scale, (y - top) // scale
            if 0 <= gx < 5 and 0 <= gy < 7 and letter[gy][gx] == '1':
                r, g, b = 255, 255, 255
            row.extend((r, g, b, 255))
        rows.append(row)
    return _png(size, rows)


def icon_files(title):
    """Android resource paths mapped to PNG bytes, one per density."""
    title = (title or 'App')[:MAX_TITLE]
    return {'res/mipmap-%s/ic_launcher.png' % density: render(title, size)
            for density, size in SIZES.items()}
