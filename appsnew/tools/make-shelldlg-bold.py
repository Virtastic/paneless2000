#!/usr/bin/env python3
"""make-shelldlg-bold.py PANELESS-MSShellDlg8.ttf OUT.ttf: the bold letters of "MS Shell Dlg" 8 pt.

Microsoft Sans Serif has no bold face: GDI writes every letter twice, the second time 1 px further right, and moves on by 1 px
more (measured on the headings and options of the real Network Connection Wizard: no pixel different). Needs fontTools."""
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

U, ASC, DESC = 100, 11, 2
src = TTFont(sys.argv[1])
order, glyphs, metrics = src.getGlyphOrder(), {}, {}
for n in order:
    g, px = src['glyf'][n], set()
    if g.numberOfContours > 0:                                # every contour is one run of pixels: a rectangle 1 px high
        pts, ends = g.coordinates, g.endPtsOfContours
        for a, b in zip([0] + [e + 1 for e in ends], ends):
            xs, ys = [p[0] // U for p in pts[a:b + 1]], [p[1] // U for p in pts[a:b + 1]]
            px |= {(x, min(ys)) for x in range(min(xs), max(xs))}
    px |= {(x + 1, y) for x, y in px}
    pen = TTGlyphPen(None)
    for y in sorted({y for _, y in px}):
        xs = sorted(x for x, yy in px if yy == y)
        i = 0
        while i < len(xs):
            j = i
            while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
                j += 1
            l, r = xs[i] * U, (xs[j] + 1) * U
            pen.moveTo((l, y * U)); pen.lineTo((l, (y + 1) * U)); pen.lineTo((r, (y + 1) * U)); pen.lineTo((r, y * U)); pen.closePath()
            i = j + 1
    glyphs[n], metrics[n] = pen.glyph(), (src['hmtx'][n][0] + U, min([x for x, _ in px] or [0]) * U)
fb = FontBuilder(1100, isTTF=True)
fb.setupGlyphOrder(order); fb.setupCharacterMap(src.getBestCmap()); fb.setupGlyf(glyphs); fb.setupHorizontalMetrics(metrics)
fb.setupHorizontalHeader(ascent=ASC * U, descent=-DESC * U)
fb.setupNameTable({'familyName': 'PANELESS MS Shell Dlg', 'styleName': 'Bold', 'uniqueFontIdentifier': 'PANELESS MS Shell Dlg Bold',
                   'fullName': 'PANELESS MS Shell Dlg Bold', 'psName': 'ShellDlg-Bold', 'version': 'Version 1.0'})
fb.setupOS2(sTypoAscender=ASC * U, sTypoDescender=-DESC * U, sTypoLineGap=0, usWinAscent=ASC * U, usWinDescent=DESC * U, fsSelection=0x20,
            usWeightClass=700)
fb.font['head'].macStyle = 1
fb.setupPost()
fb.save(sys.argv[2])
print(len(order) - 1, 'characters')
