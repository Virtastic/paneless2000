#!/usr/bin/python3 -I
# Build PANELESS-MSSansSerif8.ttf from Wine's MS Sans Serif bitmap font (sserife.fon, LGPL).
#
# Win2K's console Properties dialog uses "MS Shell Dlg" = MS Sans Serif 8 pt (13 px cell,
# 11 px em). Pango cannot use .fon bitmap fonts, so every pixel of the 8 pt strike becomes a
# square outline on a 100-units-per-pixel grid (unitsPerEm 1100). At 11 px (and 22 px at 2x)
# each square lands exactly on device pixels, so the text is the original bitmap, crisp.
#
# usage: make-mssansserif.py [/usr/share/wine/fonts/sserife.fon] [out.ttf]
# needs python3-fonttools (Debian/Ubuntu package) or fontTools on PYTHONPATH.
import struct
import sys

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

SRC = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/wine/fonts/sserife.fon"
OUT = sys.argv[2] if len(sys.argv) > 2 else "PANELESS-MSSansSerif8.ttf"
U = 100                       # font units per pixel


def fnt_resources(d):
    ne = struct.unpack_from("<I", d, 0x3C)[0]
    assert d[ne:ne + 2] == b"NE"
    rt = ne + struct.unpack_from("<H", d, ne + 0x24)[0]
    shift = struct.unpack_from("<H", d, rt)[0]
    p = rt + 2
    while True:
        tid, cnt = struct.unpack_from("<HH", d, p)
        p += 8
        if tid == 0:
            return
        for _ in range(cnt):
            off, ln = struct.unpack_from("<HH", d, p)
            p += 12
            if tid == 0x8008:
                yield d[off << shift:(off << shift) + (ln << shift)]


def parse_fnt(f):
    ver = struct.unpack_from("<H", f, 0)[0]
    pts = struct.unpack_from("<H", f, 0x44)[0]
    ascent, ileading = struct.unpack_from("<HH", f, 0x4A)
    pixh = struct.unpack_from("<H", f, 0x58)[0]
    first, last = f[0x5F], f[0x60]
    tbl = 0x94 if ver == 0x300 else 0x76
    esz = 6 if ver == 0x300 else 4
    glyphs = {}
    for i, ch in enumerate(range(first, last + 2)):
        if ver == 0x300:
            w, off = struct.unpack_from("<HI", f, tbl + i * esz)
        else:
            w, off = struct.unpack_from("<HH", f, tbl + i * esz)
        cols = (w + 7) // 8
        rows = []
        for y in range(pixh):
            bits = []
            for c in range(cols):
                b = f[off + c * pixh + y]
                bits += [(b >> (7 - k)) & 1 for k in range(8)]
            rows.append(bits[:w])
        glyphs[ch] = (w, rows)
    return pts, ascent, ileading, pixh, glyphs


def main():
    d = open(SRC, "rb").read()
    strikes = [parse_fnt(f) for f in fnt_resources(d)]
    pts, ascent, ileading, pixh, glyphs = next(s for s in strikes if s[0] == 8)
    em = pixh - ileading                       # 11 px
    order, cmap, outlines, metrics = [".notdef"], {}, {}, {}
    pen = TTGlyphPen(None)
    outlines[".notdef"] = pen.glyph()
    metrics[".notdef"] = (5 * U, 0)
    for code, (w, rows) in sorted(glyphs.items()):
        if code > 255:
            continue
        try:
            uni = ord(bytes([code]).decode("cp1252"))
        except UnicodeDecodeError:
            continue
        name = "uni%04X" % uni
        pen = TTGlyphPen(None)
        for y, row in enumerate(rows):
            top = (ascent - y) * U             # baseline is `ascent` px below the cell top
            x = 0
            while x < w:
                if row[x]:
                    s = x
                    while x < w and row[x]:
                        x += 1
                    pen.moveTo((s * U, top))
                    pen.lineTo((x * U, top))
                    pen.lineTo((x * U, top - U))
                    pen.lineTo((s * U, top - U))
                    pen.closePath()
                else:
                    x += 1
        order.append(name)
        cmap[uni] = name
        outlines[name] = pen.glyph()
        metrics[name] = (w * U, 0)
    if 0xA0 not in cmap and 0x20 in cmap:
        cmap[0xA0] = cmap[0x20]
    fb = FontBuilder(em * U, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(outlines)
    fb.setupHorizontalMetrics(metrics)
    asc, desc = ascent * U, (pixh - ascent) * U
    fb.setupHorizontalHeader(ascent=asc, descent=-desc, lineGap=0)
    fam = "PANELESS MS Sans Serif"
    fb.setupNameTable({"familyName": fam, "styleName": "Regular",
                       "uniqueFontIdentifier": fam + " Regular 8pt", "fullName": fam,
                       "psName": "PANELESS-MSSansSerif8",
                       "copyright": "Glyphs from Wine's MS Sans Serif (sserife.fon), (c) the Wine project, "
                                    "GNU LGPL 2.1 or later",
                       "licenseDescription": "GNU Lesser General Public License 2.1 or later"})
    fb.setupOS2(sTypoAscender=asc, sTypoDescender=-desc, sTypoLineGap=0,
                usWinAscent=asc, usWinDescent=desc, achVendID="M2K ",
                fsType=0, usWeightClass=400)
    fb.setupPost()
    fb.font["head"].flags |= 1 << 3            # integer ppem scaling
    fb.save(OUT)
    print(OUT, "em", em, "px; ascent", ascent, "descent", pixh - ascent, "glyphs", len(order))


if __name__ == "__main__":
    main()
