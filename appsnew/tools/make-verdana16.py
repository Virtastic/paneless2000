#!/usr/bin/env python3
"""make-verdana16.py verdanab.ttf OUT.ttf: the title letters of the Windows 2000 wizards, Verdana Bold 12 pt = 16 px.

Drawn with the font's own hinting, black and white, whole pixels from letter to letter, as GDI does it ("Welcome to the Add Printer"
of the real wizard: no pixel different); GTK leaves the hinting out. Every pixel becomes a square of 100 units, so 16 px and 32 px
(2x) are exact; no outlines, hints or other data of the original are in the result.
Run with FREETYPE_PROPERTIES=truetype:interpreter-version=35 python3 -I ...; needs Pillow and fontTools."""
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image, ImageDraw, ImageFont

U, ASC, DESC = 100, 15, 3                                      # 18 px from line to line (measured)
src = ImageFont.truetype(sys.argv[1], 16, layout_engine=ImageFont.Layout.BASIC)
chars = [c for c in list(range(0x20, 0x7f)) + list(range(0xa0, 0x180)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x20ac, 0x2122]]
order, cmap, glyphs, metrics = ['.notdef'], {}, {}, {}
pen = TTGlyphPen(None); glyphs['.notdef'] = pen.glyph(); metrics['.notdef'] = (8 * U, 0)
for c in chars:
    im = Image.new('1', (120, 60))
    d = ImageDraw.Draw(im); d.fontmode = '1'
    d.text((15, 36), chr(c) + '      dg', font=src, fill=1, anchor='ls')      # alone some letters (A, i) come out one row too high
    px = {(x - 15, 35 - y) for y in range(60) for x in range(15 + int(src.getlength(chr(c))) + 8) if im.getpixel((x, y))}
    n = 'u%04X' % c
    pen = TTGlyphPen(None)
    runs = {}                                                 # one rectangle per run of pixels, as tall as the run repeats: FreeType
    for y in sorted({y for _, y in px}):                      # draws the dot of the i one row too high when it is two flat ones
        xs = sorted(x for x, yy in px if yy == y)
        i = 0
        while i < len(xs):
            j = i
            while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
                j += 1
            k = (xs[i], xs[j] + 1)
            old = next((r for r in runs.get(k, []) if r[1] == y), None)
            if old:
                old[1] = y + 1
            else:
                runs.setdefault(k, []).append([y, y + 1])
            i = j + 1
    for (a, b), rows in sorted(runs.items()):
        for lo, hi in rows:
            pen.moveTo((a * U, lo * U)); pen.lineTo((a * U, hi * U)); pen.lineTo((b * U, hi * U)); pen.lineTo((b * U, lo * U)); pen.closePath()
    order.append(n); cmap[c] = n; glyphs[n] = pen.glyph()
    metrics[n] = (int(round(src.getlength(chr(c)))) * U, min([x for x, _ in px] or [0]) * U)
fb = FontBuilder(1600, isTTF=True)
fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(metrics)
fb.setupHorizontalHeader(ascent=ASC * U, descent=-DESC * U)
fb.setupNameTable({'familyName': 'PANELESS Verdana 16', 'styleName': 'Bold', 'uniqueFontIdentifier': 'PANELESS Verdana 16 Bold',
                   'fullName': 'PANELESS Verdana 16 Bold', 'psName': 'Verdana16-Bold', 'version': 'Version 1.0'})
fb.setupOS2(sTypoAscender=ASC * U, sTypoDescender=-DESC * U, sTypoLineGap=0, usWinAscent=ASC * U, usWinDescent=DESC * U, fsSelection=0x20,
            usWeightClass=700)
fb.font['head'].macStyle = 1
fb.setupPost()
fb.save(sys.argv[2])
print(len(chars), 'characters')
