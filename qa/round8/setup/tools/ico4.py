"""The frames of a Windows .ico file, so that the 16-colour (4 bit) drawing of an icon can be taken instead of the 256-colour one."""
import struct
from PIL import Image


def frames(path):
    """[(width, bits per pixel, RGBA image)]; frames stored as PNG are left out (Windows 2000 has none)."""
    b = open(path, "rb").read()
    out = []
    if b[:4] != b"\0\0\1\0":
        return out
    for i in range(struct.unpack_from("<H", b, 4)[0]):
        size, off = struct.unpack_from("<II", b, 6 + 16 * i + 8)
        d = b[off:off + size]
        if len(d) < 40 or d[:4] != b"\x28\0\0\0":
            continue
        w, h, _planes, bpp = struct.unpack_from("<iiHH", d, 4)
        h //= 2
        used = struct.unpack_from("<I", d, 32)[0]
        n = (used or 1 << bpp) if bpp <= 8 else 0
        pal = [(d[40 + 4 * k + 2], d[40 + 4 * k + 1], d[40 + 4 * k]) for k in range(n)]
        p = 40 + 4 * n
        row, mrow = (w * bpp + 31) // 32 * 4, (w + 31) // 32 * 4
        m = p + row * h
        im = Image.new("RGBA", (w, h))
        for y in range(h):
            for x in range(w):
                a = p + row * (h - 1 - y)
                if bpp <= 8:
                    v = d[a + x * bpp // 8] >> (8 - bpp - x * bpp % 8) & ((1 << bpp) - 1)
                    c = pal[v] if v < n else (0, 0, 0)
                elif bpp in (24, 32):
                    q = a + x * bpp // 8
                    c = (d[q + 2], d[q + 1], d[q])
                else:
                    c = (0, 0, 0)
                q = m + mrow * (h - 1 - y) + x // 8
                hole = q < len(d) and d[q] >> (7 - x % 8) & 1
                im.putpixel((x, y), (0, 0, 0, 0) if hole else c + (255,))
        out.append((w, bpp, im))
    return out
