#!/usr/bin/env python3
"""make-shelldlg-font.py micross.ttf OUT.ttf: a pixel font with the picture of "MS Shell Dlg" 8 pt as Windows 2000 draws it.

Programs whose templates say "MS Shell Dlg" (not DS_SHELLFONT) are in Microsoft Sans Serif, not Tahoma; cmd/'s PANELESS MS Sans Serif
comes from Wine's older bitmap font, where B, V and others look different. Each character is rasterized once at 11 px, 1 bit, with
the font's own hinting (as GDI does), and every pixel becomes a square of 100 units, as cmd/tools/make-mssansserif.py does it, so
11 px and 22 px (2x) are exact. Only these pixels are in the result, no outlines, hints or other data of the original.
Run with FREETYPE_PROPERTIES=truetype:interpreter-version=35 python3 -I ...; needs Pillow and fontTools."""
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image, ImageDraw, ImageFont

U, ASC, DESC = 100, 11, 2
src = ImageFont.truetype(sys.argv[1], 11, layout_engine=ImageFont.Layout.BASIC)
chars = [c for c in list(range(0x20, 0x7f)) + list(range(0xa0, 0x180)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x20ac, 0x2122]]


def bitmap(c):
    """(advance, {(x, y above baseline)})"""
    im = Image.new('1', (40, 40))
    d = ImageDraw.Draw(im); d.fontmode = '1'
    d.text((12, 24), chr(c), font=src, fill=1, anchor='ls')
    adv = int(round(src.getlength(chr(c))))
    px = {(x - 12, 23 - y) for y in range(40) for x in range(40) if im.getpixel((x, y))}
    left, right = min([x for x, _ in px] or [0]), max([x for x, _ in px] or [0])
    if left < 0 and right - left < adv:                       # A V W X Y: GDI starts them at 0 (measured), FreeType one pixel before
        px = {(x - left, y) for x, y in px}
    if px and max(y for _, y in px) == 9 and chr(c) in 'OQ0\u00d8':    # rounded one row too high: OK, 0 and Options stand on the line (measured)
        px = {(x, y - 1) for x, y in px}
    if c == 0x4D:                                             # one pixel of the M differs from the real window
        px ^= {(3, 2)}
    if c == 0x37:                                             # the stroke of the 7 turns one row earlier in the real window
        l = min(x for x, _ in px); px ^= {(l + 4, 6), (l + 3, 6), (l + 3, 4), (l + 2, 4), (l + 2, 2), (l + 1, 2)}
    return adv, px


order, cmap, glyphs, metrics = ['.notdef'], {}, {}, {}
pen = TTGlyphPen(None); glyphs['.notdef'] = pen.glyph(); metrics['.notdef'] = (6 * U, 0)
for c in chars:
    adv, px = bitmap(c)
    n = 'u%04X' % c
    pen = TTGlyphPen(None)
    for y in sorted({y for _, y in px}):                      # one rectangle per horizontal run
        xs = sorted(x for x, yy in px if yy == y)
        i = 0
        while i < len(xs):
            j = i
            while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1: j += 1
            a, b = xs[i] * U, (xs[j] + 1) * U
            pen.moveTo((a, y * U)); pen.lineTo((a, (y + 1) * U)); pen.lineTo((b, (y + 1) * U)); pen.lineTo((b, y * U)); pen.closePath()
            i = j + 1
    order.append(n); cmap[c] = n; glyphs[n] = pen.glyph(); metrics[n] = (adv * U, min([x for x, _ in px] or [0]) * U)
fb = FontBuilder(1100, isTTF=True)
fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(metrics)
fb.setupHorizontalHeader(ascent=ASC * U, descent=-DESC * U)
fb.setupNameTable({'familyName': 'PANELESS MS Shell Dlg', 'styleName': 'Regular', 'uniqueFontIdentifier': 'PANELESS MS Shell Dlg', 'fullName': 'PANELESS MS Shell Dlg',
                   'psName': 'ShellDlg', 'version': 'Version 1.0'})
fb.setupOS2(sTypoAscender=ASC * U, sTypoDescender=-DESC * U, sTypoLineGap=0, usWinAscent=ASC * U, usWinDescent=DESC * U, fsSelection=0xC0)
fb.setupPost()
fb.save(sys.argv[2])
print(len(chars), 'characters')
