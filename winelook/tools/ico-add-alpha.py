#!/usr/bin/env python3
"""ico-add-alpha.py IN.ico OUT.ico [--only-32bpp]

Windows 2000 icons have 4- and 8-bit images with a 1-bit AND mask and no alpha. Some
Wine code paths (ImageList_AddIcon into an ILC_COLOR32 list without ILC_MASK, used by the
Open dialog's places bar) ignore the mask and paint the transparent pixels black. This
adds a 32 bpp BGRA copy of every image, with alpha taken from the AND mask (0 or 255),
so every consumer gets the exact Win2K pixels with real transparency. The original
images are kept after it. Pure Python, no PIL.
"""
import struct, sys


def decode(entry_bytes):
    """-> (w, h, rows[y][x] = (b, g, r, a)) from a BMP-style ICO image."""
    (hsize, w, h2, planes, bpp, comp, isize, xr, yr, used, imp) = struct.unpack_from('<IiiHHIIiiII', entry_bytes, 0)
    if entry_bytes[:8] == b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG entry')
    h = h2 // 2
    off = hsize
    pal = []
    if bpp <= 8:
        n = used or (1 << bpp)
        for i in range(n):
            b, g, r, _ = entry_bytes[off + 4 * i: off + 4 * i + 4]
            pal.append((b, g, r))
        off += 4 * n
    xor_stride = ((w * bpp + 31) // 32) * 4
    and_stride = ((w + 31) // 32) * 4
    xor_off = off
    and_off = off + xor_stride * h
    rows = []
    for y in range(h):
        sy = h - 1 - y   # bottom-up
        xrow = entry_bytes[xor_off + sy * xor_stride: xor_off + (sy + 1) * xor_stride]
        arow = entry_bytes[and_off + sy * and_stride: and_off + (sy + 1) * and_stride]
        row = []
        for x in range(w):
            if bpp == 32:
                b, g, r, a = xrow[4 * x: 4 * x + 4]
            else:
                if bpp == 24:
                    b, g, r = xrow[3 * x: 3 * x + 3]
                elif bpp == 8:
                    b, g, r = pal[xrow[x]]
                elif bpp == 4:
                    v = xrow[x // 2]
                    b, g, r = pal[(v >> 4) if x % 2 == 0 else (v & 15)]
                elif bpp == 1:
                    v = xrow[x // 8]
                    b, g, r = pal[(v >> (7 - x % 8)) & 1]
                else:
                    raise ValueError('bpp %d' % bpp)
                masked = (arow[x // 8] >> (7 - x % 8)) & 1
                a = 0 if masked else 255
                if masked:
                    b = g = r = 0
            row.append((b, g, r, a))
        rows.append(row)
    return w, h, bpp, rows


def encode32(w, h, rows):
    hdr = struct.pack('<IiiHHIIiiII', 40, w, h * 2, 1, 32, 0, w * h * 4 + ((w + 31) // 32) * 4 * h, 0, 0, 0, 0)
    xor = bytearray()
    for y in range(h - 1, -1, -1):
        for (b, g, r, a) in rows[y]:
            xor += bytes((b, g, r, a))
    and_stride = ((w + 31) // 32) * 4
    andm = bytearray()
    for y in range(h - 1, -1, -1):
        bits = bytearray(and_stride)
        for x, (b, g, r, a) in enumerate(rows[y]):
            if a == 0:
                bits[x // 8] |= 0x80 >> (x % 8)
        andm += bits
    return hdr + bytes(xor) + bytes(andm)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    data = open(src, 'rb').read()
    _, typ, count = struct.unpack_from('<HHH', data, 0)
    entries = []
    for i in range(count):
        bw, bh, cc, res, planes, bpp, size, off = struct.unpack_from('<BBBBHHII', data, 6 + 16 * i)
        entries.append((bw, bh, cc, planes, bpp, data[off: off + size]))
    best = {}
    for e in entries:
        w, h, bpp, rows = decode(e[5])
        if w not in best or bpp > best[w][0]:
            best[w] = (bpp, w, h, rows)
    new = []
    for w in sorted(best, reverse=True):
        bpp, w, h, rows = best[w]
        if bpp == 32:
            continue
        new.append((w & 255, h & 255, 0, 1, 32, encode32(w, h, rows)))
    out_entries = new + ([] if '--only-32bpp' in sys.argv else entries)
    out = bytearray(struct.pack('<HHH', 0, 1, len(out_entries)))
    off = 6 + 16 * len(out_entries)
    blobs = b''
    for (bw, bh, cc, planes, bpp, blob) in out_entries:
        out += struct.pack('<BBBBHHII', bw, bh, cc, 0, planes, bpp, len(blob), off + len(blobs))
        blobs += blob
    open(dst, 'wb').write(bytes(out) + blobs)


if __name__ == '__main__':
    main()
