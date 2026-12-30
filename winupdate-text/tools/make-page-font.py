#!/usr/bin/env python3
"""The page's fonts as pixel outlines, one per face and size: exact at 1x, every pixel doubled at 2x, never smoothed.
Letters and widths come from the Windows 2000 CD's own fonts through FreeType's black-and-white hinting. That is what GDI
drew: tools/pixelcheck.py finds 0 different pixels against a real capture (Arial Bold 19, Verdana 9, Verdana Bold 11).
  PANELESS Update Heading   Arial, 19 px: page headings
  PANELESS Update Text       Verdana regular and bold, 10 px: menu, navigation row and footer
usage: make-page-font.py FONTDIR OUTDIR      (FONTDIR holds arial.ttf, verdana.ttf, verdanab.ttf)
       make-page-font.py --check REAL.TTF PIXELFONT.TTF SIZE"""
import sys
import freetype as ft
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.ttProgram import Program
PX = 100
CHARS = list(range(0x20, 0x7f)) + list(range(0xa0, 0x180)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x20ac, 0x2122]


def glyph(face, c):
    """-> ({(x, y) of black pixels, y up}, advance) in whole pixels"""
    face.load_char(chr(c), ft.FT_LOAD_RENDER | ft.FT_LOAD_TARGET_MONO); g, b = face.glyph, face.glyph.bitmap
    return {(g.bitmap_left + x, g.bitmap_top - 1 - y) for y in range(b.rows) for x in range(b.width) if b.buffer[y * b.pitch + (x >> 3)] >> (7 - (x & 7)) & 1}, round(g.advance.x / 64)


def lines(path, n):
    """ascent and descent in pixels as GDI has them (VDMX table, 1:1 pixels)"""
    v = TTFont(path)['VDMX']
    for r in v.ratRanges:
        if r['xRatio'] in (0, 1) and r['yStartRatio'] <= 1 <= r['yEndRatio']:
            top, bottom = v.groups[r['groupIndex']][n]; return top, -bottom
    raise SystemExit('no VDMX row')


def build(path, n, family, style, out):
    face = ft.Face(path); face.set_pixel_sizes(0, n); up, down = lines(path, n); order, cmap, glyphs, met = ['.notdef'], {}, {}, {}
    glyphs['.notdef'] = TTGlyphPen(None).glyph(); met['.notdef'] = (n // 2 * PX, 0)
    for c in CHARS:
        if not face.get_char_index(chr(c)): continue
        px, adv = glyph(face, c); p = TTGlyphPen(None)
        for y in sorted({y for _, y in px}):            # one box per run of pixels
            for x in sorted(x for x, r in px if r == y and (x - 1, y) not in px):
                e = x
                while (e, y) in px: e += 1
                p.moveTo((x * PX, y * PX)); p.lineTo((x * PX, (y + 1) * PX)); p.lineTo((e * PX, (y + 1) * PX)); p.lineTo((e * PX, y * PX)); p.closePath()
        k = 'u%04X' % c; order.append(k); cmap[c] = k; glyphs[k] = p.glyph(); met[k] = (adv * PX, min((x for x, _ in px), default=0) * PX)
    b = FontBuilder(n * PX, isTTF=True); b.setupGlyphOrder(order); b.setupCharacterMap(cmap); b.setupGlyf(glyphs); b.setupHorizontalMetrics(met)
    b.setupHorizontalHeader(ascent=up * PX, descent=-down * PX); full = family + ('' if style == 'Regular' else ' ' + style)
    b.setupNameTable({'familyName': family, 'styleName': style, 'uniqueFontIdentifier': full + ' %d px' % n, 'fullName': full, 'psName': full.replace(' ', '') + '-' + style})
    b.setupOS2(sTypoAscender=up * PX, sTypoDescender=-down * PX, sTypoLineGap=0, usWinAscent=up * PX, usWinDescent=down * PX, usWeightClass=700 if style == 'Bold' else 400, fsSelection=0x20 if style == 'Bold' else 0x40)
    b.setupPost(underlinePosition=-150, underlineThickness=PX); b.font['head'].macStyle = int(style == 'Bold')
    # FreeType runs its auto-hinter over a font without a program and moves pixels (dots of i); 12 bytes that do nothing stop that
    t = b.font['prep'] = newTable('prep'); t.program = Program(); t.program.fromBytecode(bytes([0xb0, 0, 0x21] * 4)); b.font['maxp'].maxStackElements = 1
    b.save(out)
    print('%s: %d letters, line %d + %d px' % (out.split('/')[-1], len(order) - 1, up, down))


def check(path, old, n):
    a, b = ft.Face(path), ft.Face(old); a.set_pixel_sizes(0, n); b.set_pixel_sizes(0, n); bad = []; seen = 0
    for c in CHARS:
        if a.get_char_index(chr(c)) and b.get_char_index(chr(c)):
            seen += 1
            if glyph(a, c) != glyph(b, c): bad.append(chr(c))
    print('%s: %d letters, %d differ from the CD font %s' % (old.split('/')[-1], seen, len(bad), ''.join(bad)), lines(path, n))


if __name__ == '__main__':
    if sys.argv[1] == '--check': check(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else:
        for src, n, family, style in (('arial', 19, 'Heading', 'Regular'), ('verdana', 10, 'Text', 'Regular'), ('verdanab', 10, 'Text', 'Bold')):
            build('%s/%s.ttf' % (sys.argv[1], src), n, 'PANELESS Update ' + family, style, '%s/PANELESS-Update%s-%s.ttf' % (sys.argv[2], family, style))
