#!/usr/bin/env python3
"""Draw the letters of our pixel fonts (PANELESS Tahoma 8-16, regular and bold) from the real Tahoma.

Wine's bitmaps, used until 2026-12-22, are close for the regular face but wrong for the bold one: at 11 px (every title bar)
most words were some pixels off, and at 13, 15 and 16 px "bold" was simply the regular letters.  The letters now come from the
user's Windows 2000 CD (I386/TAHOMA.TT_, TAHOMABD.TT_) through FreeType's black-and-white hinting, which is what GDI did:
"Logon Message", "Mouse Properties", "About Notepad", "Control Panel", "My Computer", "Windows Task Manager" and "Command
Prompt" in real screenshots match pixel for pixel.  Only the finished bitmaps go into our files.  Joined letters (fi, fl) are
switched off: Windows never joins them.

Run after make-paneless-fonts.py:  real-strikes.py REAL_TAHOMA.TTF REAL_TAHOMABD.TTF FONT_DIR     (python3-fonttools, freetype-py)
"""
import os
import re
import sys

import freetype as ft
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.BitmapGlyphMetrics import SmallGlyphMetrics
from fontTools.ttLib.tables.E_B_D_T_ import ebdt_bitmap_format_2
from fontTools.ttLib.tables.E_B_L_C_ import eblc_index_sub_table_1


def draw(face, code, n):
    """-> (rows as '01' strings, bearingX, bearingY, advance)"""
    face.set_pixel_sizes(0, n)
    face.load_char(chr(code), ft.FT_LOAD_RENDER | ft.FT_LOAD_TARGET_MONO)
    s, b = face.glyph, face.glyph.bitmap
    rows = [''.join('1' if b.buffer[y * b.pitch + (x >> 3)] >> (7 - (x & 7)) & 1 else '0' for x in range(b.width)) for y in range(b.rows)]
    return rows or ['0'], s.bitmap_left if rows else 0, s.bitmap_top if rows else 1, round(s.advance.x / 64)


def old(g):
    m = g.metrics
    return ([''.join('1' if g.getRow(r, bitDepth=1)[x >> 3] >> (7 - (x & 7)) & 1 else '0' for x in range(m.width)) for r in range(m.height)],
            getattr(m, 'BearingX', getattr(m, 'horiBearingX', 0)), getattr(m, 'BearingY', getattr(m, 'horiBearingY', 0)),
            getattr(m, 'Advance', getattr(m, 'horiAdvance', 0)))


def smear(rows, bx, by, adv):
    return [''.join('1' if a == '1' or b == '1' else '0' for a, b in zip(r + '0', '0' + r)) for r in rows], bx, by, adv + 1


def bitmap(font, rows, bx, by, adv, k):
    g = ebdt_bitmap_format_2(b'', font)
    g.metrics = m = SmallGlyphMetrics()
    rows = [''.join(c * k for c in r) for r in rows for _ in range(k)]
    m.height, m.width, m.BearingX, m.BearingY, m.Advance = len(rows), len(rows[0]), bx * k, by * k, adv * k
    packed = [bytes(int(r[i:i + 8].ljust(8, '0'), 2) for i in range(0, len(r), 8)) for r in rows]
    g.setRows(packed, bitDepth=1, metrics=m)
    if hasattr(g, 'data'):
        g.imageData = getattr(g, 'imageData', b'')
    return g


def main():
    real = {'Regular': ft.Face(sys.argv[1]), 'Bold': ft.Face(sys.argv[2])}
    folder = sys.argv[3]
    for file in sorted(os.listdir(folder)):
        m = re.fullmatch(r'PANELESS-Tahoma(\d+)-(Regular|Bold)\.ttf', file)
        if not m:
            continue
        n, face = int(m[1]), real[m[2]]
        path = os.path.join(folder, file)
        f = TTFont(path)
        ebdt, eblc, upm = f['EBDT'], f['EBLC'], f['head'].unitsPerEm
        const = {}
        for sub in eblc.strikes[0].indexSubTables:
            if hasattr(sub, 'metrics'):
                const.update((x, sub.metrics) for x in sub.names)
        codes = {}
        for code, name in f.getBestCmap().items():
            codes.setdefault(name, code)
        new, kept = {}, 0
        for name in set(ebdt.strikeData[0]) | set(codes):
            code = codes.get(name)
            if code and face.get_char_index(chr(code)):
                new[name] = draw(face, code, n)
            elif name in ebdt.strikeData[0]:                    # not in the real font: keep Wine's drawing
                g = ebdt.strikeData[0][name]
                if not hasattr(g, 'metrics'):
                    g.metrics = const[name]
                new[name] = smear(*old(g)) if m[2] == 'Bold' and n > 12 else old(g)
                kept += 1
        order = sorted(new, key=f.getGlyphID)
        for i, k in enumerate((1, 2)):
            ebdt.strikeData[i] = {x: bitmap(f, *new[x], k) for x in order}
            sub = eblc_index_sub_table_1(b'', f)
            sub.names, sub.indexFormat, sub.imageFormat = list(order), 1, 2
            sub.firstGlyphIndex, sub.lastGlyphIndex, sub.imageDataOffset = f.getGlyphID(order[0]), f.getGlyphID(order[-1]), 0
            eblc.strikes[i].indexSubTables = [sub]
            for sb in (eblc.strikes[i].bitmapSizeTable.hori, eblc.strikes[i].bitmapSizeTable.vert):
                sb.widthMax = min(127, k * max(len(new[x][0][0]) for x in order))
        for x in order:                              # design advance = exactly the bitmap's, at 1x and 2x
            a = new[x][3]
            du = round(a * upm / n)
            assert round(du * n / upm) == a and round(du * 2 * n / upm) == 2 * a, x
            f['hmtx'].metrics[x] = (du, f['hmtx'].metrics[x][1])
        if 'GSUB' in f:
            for r in f['GSUB'].table.FeatureList.FeatureRecord:
                if r.FeatureTag in ('liga', 'clig', 'dlig'):
                    r.Feature.LookupListIndex, r.Feature.LookupCount = [], 0
        f.save(path)
        print('%s: %d letters from the real font, %d kept' % (file, len(new) - kept, kept))


if __name__ == '__main__':
    main()
