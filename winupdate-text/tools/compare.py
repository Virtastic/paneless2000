#!/usr/bin/env python3
"""compare.py FONTDIR BEFORE AFTER REFS OUT: the compare-*.png sheets. Nothing is resized except where the caption says so."""
import sys
from PIL import Image, ImageDraw, ImageFont
from pixelcheck import line, best
F, B, N, R, O = sys.argv[1:6]
V, VB, A, T, TB = [F + '/' + n + '.ttf' for n in ('verdana', 'verdanab', 'arial', 'tahoma', 'tahomabd')]
W, K, HD, LK, SH, DIM = (255, 255, 255), (0, 0, 0), (0x5a, 0x7e, 0xdc), (0x33, 0x33, 0xff), (0x21, 0x5d, 0xc6), None
cap = ImageFont.truetype(T, 13); big = ImageFont.truetype(TB, 15)


def page(d, v, k):
    i = Image.open('%s/%s-%dx.png' % (d, v, k)).convert('RGB'); i = i.crop(i.getbbox()); return i.crop((6 * k, 106 * k, i.width, i.height))


def cut(d, v, k, box): return page(d, v, k).crop([q * k for q in box])


def model(v, box, rows):
    """our picture with its text wiped and drawn again from the CD's fonts, the way Windows 2000 does: (box, colour, [(font, size, text)])"""
    im = page(N, v, 1); p = im.load()
    for b, col, parts in rows:
        s = {(x, y) for y in range(b[1], b[3]) for x in range(b[0], b[2]) if p[x, y] == col}; m, x = set(), 0
        for f, n, t in parts:
            q, w = line(f, n, t); m |= {(a + x, c) for a, c in q}; x += w
        x0, y0 = min(x for x, _ in s) - min(x for x, _ in m), min(y for _, y in s) - min(y for _, y in m); bg = p[b[0], b[1]]
        for x, y in s: p[x, y] = bg
        for x, y in m: p[x + x0, y + y0] = col
    return im.crop(box)


def dbl(i, k): return i.resize((i.width * k, i.height * k), Image.NEAREST)


def sheet(name, title, rows):
    """rows: heading str | (caption, picture)"""
    w = max(max((r[1].width for r in rows if not isinstance(r, str)), default=0), 760) + 24; h = 40 + sum(30 if isinstance(r, str) else r[1].height + 32 for r in rows)
    s = Image.new('RGB', (w, h), (236, 236, 236)); g = ImageDraw.Draw(s); g.text((12, 10), title, K, big); y = 40
    for r in rows:
        if isinstance(r, str): g.text((12, y + 8), r, (0, 0, 160), big); y += 30; continue
        g.text((12, y + 4), r[0], K, cap); s.paste(r[1], (12, y + 22)); y += r[1].height + 32
    s.save('%s/compare-%s.png' % (O, name)); print(name, s.size)


def both(v, box, rows, extra=()):
    m = model(v, box, rows); out = []
    for k in (1, 2):
        out += ['At %dx' % k, ('Windows 2000: letters and widths of the CD\'s own fonts, drawn as GDI does' + (', every pixel doubled' if k == 2 else ''), dbl(m, k)), ('Ours now', cut(N, v, k, box)), ('Ours before', cut(B, v, k, box))]
    return out + list(extra)


me = Image.open(R + '/wiki_Win_Update_ME.png').convert('RGB'); xp = Image.open(R + '/mit-wu4-select_updates.jpg').convert('RGB'); sc = 632 / 1014.5
small = lambda i: i.resize((round(i.width * sc), round(i.height * sc)), Image.LANCZOS)
nav = [(VB, 10, 'Home')]
for n in ('Windows Catalog', 'Windows Family', 'Office Update', 'Windows Update Worldwide'): nav += [(V, 10, '  |  '), (VB, 10, n)]
menu = [(V, 10, 'All Products | Support | Search | microsoft.com Guide')]
sheet('navigation', 'Navigation bar', both('welcome', (0, 56, 600, 80), [((10, 60, 600, 79), W, nav)], ['The real site (Windows ME; this capture exists only at 62% size)', ('Real', me.crop((0, 35, 374, 50))), ('Ours now, reduced to the same size', small(cut(N, 'welcome', 1, (0, 56, 600, 80))))])
      + ['Black menu, 1x', ('Windows 2000 letters', model('welcome', (460, 0, 788, 21), [((476, 3, 784, 18), W, menu)])), ('Ours now', cut(N, 'welcome', 1, (460, 0, 788, 21)))])
sheet('footer', 'Footer', both('welcome', (0, 444, 480, 468), [((4, 449, 290, 463), W, [(V, 10, '\u00a9 2003 Microsoft Corporation. All rights reserved.')])], ['The real site (Windows ME; capture at 62% size, one year later)', ('Real', me.crop((0, 400, 300, 414))), ('Ours now, reduced to the same size', small(cut(N, 'welcome', 1, (0, 444, 480, 468))))]))
sheet('left-column', 'Left column', both('welcome', (0, 80, 250, 350), [((20, 96, 130, 113), W, [(TB, 11, 'Windows Update')]), ((24, 208, 230, 222), SH, [(TB, 11, 'Other Options')])] + [((40, y, 230, y + 15), LK, [(T, 11, t)]) for y, t in
      ((229, 'View installation history'), (250, 'Personalize Windows Update'), (271, 'Get help and support'), (327, 'About Windows Update'))] + [((24, 306, 230, 319), SH, [(TB, 11, 'See Also')])], ['The real site (Windows ME; capture at 62% size)', ('Real', me.crop((0, 50, 156, 218))), ('Ours now, reduced to the same size', small(cut(N, 'welcome', 1, (0, 80, 250, 350))))]))
hb = (260, 84, 640, 118); h = lambda t: [((266, 88, 700, 114), HD, [(A, 19, t)])]; hr = []
for k in (1, 2):
    hr.append('At %dx' % k)
    for v, t in (('welcome', 'Welcome to Windows Update'), ('pick', 'Pick updates to install'), ('review', 'Total Selected Updates')):
        hr += [('Windows 2000: Arial from the CD, drawn as GDI does', dbl(model(v, hb, h(t)), k)), ('Ours now', cut(N, v, k, hb)), ('Ours before', cut(B, v, k, hb))]
sheet('headings', 'Headings', ['The real site on a system without Franklin Gothic (Windows ME; capture at 62% size)', ('Real', me.crop((160, 50, 400, 72))), ('Ours now, reduced to the same size', small(cut(N, 'welcome', 1, (257, 80, 642, 116)))), ('Ours before, reduced to the same size', small(cut(B, 'welcome', 1, (257, 80, 642, 116))))] + hr)
sheet('body', 'Body text', both('welcome', (260, 120, 788, 180), [((266, 126, 780, 140), K, [(T, 11, "Get the latest updates available for your computer's operating system, software, and hardware.")])], ['Unscaled real capture (Windows XP, same font), other page: 1x', ('Real', xp.crop((8, 40, 700, 80))), ('Ours now', cut(N, 'review', 1, (256, 120, 788, 172)))]))
sheet('updates-list', 'Updates list', ['At 1x', ('Real, unscaled (Windows XP; its updates have other names)', xp.crop((8, 120, 758, 370))), ('Ours now', cut(N, 'review', 1, (254, 200, 788, 444))), ('Ours before', cut(B, 'review', 1, (254, 200, 788, 444))),
      'At 2x', ('Real, every pixel doubled', dbl(xp.crop((8, 120, 758, 370)), 2)), ('Ours now', cut(N, 'review', 2, (254, 200, 788, 444)))])
a = small(page(N, 'welcome', 1).crop((0, 0, 788, 468))); s = me.crop((0, 0, 632, 414))
sheet('whole-page', 'Whole page, both at 62% size (the real capture exists only like this)', [('Real site on Windows ME, 2006', s), ('Ours now (smaller window)', a), ('Ours before', small(page(B, 'welcome', 1).crop((0, 0, 788, 468))))])

g = Image.open(R + '/site-logo.gif').convert('RGB'); lb = (0, 0, 337, 60); z = lambda i: i.resize((i.width * 3, i.height * 3), Image.NEAREST)
sheet('logo', 'Logo', ['At 1x', ("The site's own picture", g), ('Ours now', cut(N, 'welcome', 1, lb)), ('Ours before', cut(B, 'welcome', 1, lb)), '1x, enlarged three times to see the letters', ("The site's own picture", z(g)), ('Ours now', z(cut(N, 'welcome', 1, lb))), ('Ours before', z(cut(B, 'welcome', 1, lb))),
      'At 2x', ('Ours now', cut(N, 'welcome', 2, lb)), ('Ours before', cut(B, 'welcome', 2, lb))])
