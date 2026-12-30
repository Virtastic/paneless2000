#!/usr/bin/env python3
"""make-cdplayer-fonts.py EXPDIR ROOTFS: the lettering of CD Player's window as pixel fonts, rasterized once from the CD's own fonts.
Measured on a real screenshot: the display is Microsoft Sans Serif 13 px made bold by GDI (every glyph drawn twice, 1 px apart; 0 pixels
different), the caption Tahoma Bold 10 px (0 pixels different), the time Microsoft Sans Serif 27 px with 3 px stems (0 and 1 as measured,
the other digits by the same rule), and the four words on the buttons are kept as measured.
Run with FREETYPE_PROPERTIES=truetype:interpreter-version=35 and python -I (needs Pillow, fontTools)."""
import importlib.util, os, sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
EXP, ROOT = sys.argv[1:3]
ART = os.path.join(ROOT, 'usr/share/paneless/cdplayer')
U, B = 100, 40


def pixels(ft, c, x=10):
    im = Image.new('1', (90, 60)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((x, B), c, font=ft, fill=1, anchor='ls')
    return {(i % 90 - x, i // 90 - B) for i, v in enumerate(im.getdata()) if v}


# FreeType draws a few of its glyphs (o, 0, 7, g...) other than Windows does; the CD's bitmap MS Sans Serif 10 pt is the same design
sp = importlib.util.spec_from_file_location('m', os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../cmd/tools/make-mssansserif.py'))
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
STRIKE = next(s for s in map(m.parse_fnt, m.fnt_resources(open(os.path.join(EXP, 'sserife.fon'), 'rb').read())) if s[0] == 10)
SHIFT = {'A': 1}                                                                         # as measured


def make(src, px, bold, asc, desc, name, out):
    ft = ImageFont.truetype(os.path.join(EXP, src), px, layout_engine=ImageFont.Layout.BASIC)
    order, cmap, gl, met = ['.notdef'], {}, {'.notdef': TTGlyphPen(None).glyph()}, {'.notdef': (6 * U, 0)}
    have = TTFont(os.path.join(EXP, src)).getBestCmap()
    for u in sorted(k for k in have if 0x20 <= k < 0x500 or 0x2010 <= k <= 0x2122):
        p = pixels(ft, chr(u))
        if bold and 32 < u < 127 and p:
            q = {(x, y - STRIKE[1]) for y, r in enumerate(STRIKE[4][u][1]) for x, v in enumerate(r) if v}
            d = min(x for x, _y in p) - min(x for x, _y in q) + SHIFT.get(chr(u), 0)
            p = {(x + d, y) for x, y in q}
        if bold: p |= {(x + 1, y) for x, y in p}
        pen = TTGlyphPen(None)
        for y in sorted({y for _x, y in p}):
            r = sorted(x for x, yy in p if yy == y); k = 0
            while k < len(r):
                j = k
                while j + 1 < len(r) and r[j + 1] == r[j] + 1: j += 1
                a, b, t = r[k] * U, (r[j] + 1) * U, -y * U
                pen.moveTo((a, t)); pen.lineTo((b, t)); pen.lineTo((b, t - U)); pen.lineTo((a, t - U)); pen.closePath()
                k = j + 1
        n = 'u%04X' % u
        order.append(n); cmap[u] = n; gl[n] = pen.glyph(); met[n] = ((round(ft.getlength(chr(u))) + bold) * U, min((x for x, _y in p), default=0) * U)
    fb = FontBuilder(px * U, isTTF=True)
    fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(gl); fb.setupHorizontalMetrics(met)
    fb.setupHorizontalHeader(ascent=asc * U, descent=-desc * U)
    fb.setupNameTable({'familyName': name, 'styleName': 'Regular', 'uniqueFontIdentifier': name, 'fullName': name, 'psName': name.replace(' ', '').lstrip('.'), 'version': 'Version 1.0'})
    fb.setupOS2(sTypoAscender=asc * U, sTypoDescender=-desc * U, sTypoLineGap=0, usWinAscent=asc * U, usWinDescent=desc * U)
    fb.setupPost()
    fb.save(os.path.join(ROOT, 'usr/share/fonts/truetype/paneless', out))


make('micross.ttf', 13, 1, 13, 3, 'PANELESS CD Display', 'PANELESS-CDDisplay.ttf')
make('tahomabd.ttf', 10, 0, 10, 3, 'PANELESS CD Caption', 'PANELESS-CDCaption.ttf')

ZERO = '''.....#####.....|...#########...|..####...####..|..###.....###..|..###.....###..|''' + '.###.......###.|' * 9 + '''..###.....###..|..###.....###..|..####...####..|...#########...|.....#####.....'''
ONE = '''.......###.....|.......###.....|.....#####.....|..########.....|..########.....''' + '|.......###.....' * 14
COLON = '|'.join('..###' if y in (6, 7, 8, 16, 17, 18) else '.' for y in range(19))
ft = ImageFont.truetype(os.path.join(EXP, 'micross.ttf'), 27, layout_engine=ImageFont.Layout.BASIC)
o = Image.new('RGBA', (15 * 12, 19))
for i, c in enumerate('0123456789:-'):
    if c in '01:':
        px = {(x, y) for y, r in enumerate({'0': ZERO, '1': ONE, ':': COLON}[c].split('|')) for x, v in enumerate(r) if v == '#'}
    else:
        px = {(x - 1, y + 19) for x, y in pixels(ft, c)}
        mid = (min(x for x, _y in px) + max(x for x, _y in px)) / 2
        px |= {(x + 1 if x < mid or c in ':-' else x - 1, y) for x, y in px}              # stems grow inwards, the outline stays
    for x, y in px:
        if 0 <= x < 15 and 0 <= y < 19: o.putpixel((i * 15 + x, y), (0, 255, 255, 255))
o.save(os.path.join(ART, 'digits.png'))

WORDS = {'options': '''.####........#..#....................|#....#.......#.......................|#....#.####.###.#...###..####...####.|#....#.#...#.#..#..#...#.#...#.#.....|#....#.#...#.#..#..#...#.#...#..###..|#....#.#...#.#..#..#...#.#...#.....#.|.####..####..##.#...###..#...#.####..|.......#.............................|.......#.............................''',
         'internet': '''#.......#........................#...|#.......#........................#...|#.####.###..###..###.####...###.###..|#.#...#.#..#...#.#...#...#.#...#.#...|#.#...#.#..#####.#...#...#.#####.#...|#.#...#.#..#.....#...#...#.#.....#...|#.#...#.##..####.#...#...#..####.##..''',
         'track': '''#####.................#.....|..#...................#.....|..#..###.####...###...#..#..|..#..#.......#.#...#..#.#...|..#..#....####.#......##....|..#..#...#...#.#...#..#.#...|..#..#....####..###...#..#..''',
         'disc': '''####..#..................|#...#....................|#...#.#...####..###......|#...#.#..#.....#...#.....|#...#.#...###..#.........|#...#.#......#.#...#.....|####..#..####...###......'''}
for n, s in WORDS.items():
    r = s.split('|'); im = Image.new('RGBA', (len(r[0]), len(r)))
    for y, l in enumerate(r):
        for x, v in enumerate(l):
            if v == '#': im.putpixel((x, y), (255, 255, 255, 255))
    im.save(os.path.join(ART, 'word-%s.png' % n))
