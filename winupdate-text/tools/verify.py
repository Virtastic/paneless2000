#!/usr/bin/env python3
"""verify.py FONTDIR SHOTDIR: our window's text rows against what GDI draws with the CD's fonts (the method that pixelcheck.py
proved on real captures). FONTDIR: arial, verdana, verdanab, tahoma, tahomabd .ttf. Prints different pixels per row, at 1x and 2x."""
import sys
from PIL import Image
from pixelcheck import line, best
F, D = sys.argv[1:3]
V, VB, A, T, TB = [F + '/' + n + '.ttf' for n in ('verdana', 'verdanab', 'arial', 'tahoma', 'tahomabd')]


def ink(im, box, k, fg, tol):
    """pixels of the text colour; at 2x also counts pixels that are not whole 2x2 blocks"""
    im = im.crop([v * k for v in box]); p = im.load(); near = lambda c: sum(abs(a - b) for a, b in zip(c, fg)) <= tol
    s = set(); broken = 0
    for y in range(im.height // k):
        for x in range(im.width // k):
            b = [near(p[x * k + i, y * k + j]) for i in range(k) for j in range(k)]
            if all(b): s.add((x, y))
            elif any(b): broken += 1
    return s, broken


def model(parts):
    px, x = set(), 0
    for f, n, t in parts:
        q, w = line(f, n, t); px |= {(a + x, b) for a, b in q}; x += w
    return px


W, BK, HD, LK, SH = (255, 255, 255), (0, 0, 0), (0x5a, 0x7e, 0xdc), (0x33, 0x33, 0xff), (0x21, 0x5d, 0xc6)
S = [(VB, 10, 'Home')]
for n in ('Windows Catalog', 'Windows Family', 'Office Update', 'Windows Update Worldwide'): S += [(V, 10, '  |  '), (VB, 10, n)]
ROWS = (('welcome', 'navigation row', (10, 60, 600, 79), W, S), ('welcome', 'black menu', (476, 3, 784, 18), W, [(V, 10, 'All Products | Support | Search | microsoft.com Guide')]),
        ('welcome', 'footer', (4, 449, 290, 463), W, [(V, 10, '\u00a9 2003 Microsoft Corporation. All rights reserved.')]),
        ('welcome', 'pane title', (20, 96, 130, 113), W, [(TB, 11, 'Windows Update')]), ('welcome', 'left link', (40, 229, 230, 244), LK, [(T, 11, 'View installation history')]),
        ('welcome', 'left section', (24, 208, 230, 222), SH, [(TB, 11, 'Other Options')]), ('welcome', 'heading', (266, 88, 700, 114), HD, [(A, 19, 'Welcome to Windows Update')]),
        ('pick', 'heading', (266, 88, 700, 114), HD, [(A, 19, 'Pick updates to install')]), ('review', 'heading', (266, 88, 700, 114), HD, [(A, 19, 'Total Selected Updates')]),
        ('welcome', 'body text', (266, 126, 780, 139), BK, [(T, 11, "Get the latest updates available for your computer's operating system, software, and hardware.")]),
        ('review', 'bold line', (264, 122, 700, 140), BK, [(TB, 11, 'Review and install your selected updates')]),
        ('review', 'list title', (274, 245, 700, 260), BK, [(TB, 11, 'Security Update for Windows 2000 Kernel')]))


def origin(im, k):
    """where the page starts: the header's left edge, found by its blue bottom rows and the white line under them"""
    B = (0x64, 0x87, 0xdc); p = im.load()
    for y in range(k * 78, im.height, k):
        for x in range(0, im.width // 2, k):
            if p[x, y] == W and p[x, y - k] == B and all(p[x + i * k, y] == W and p[x + i * k, y - k] == B for i in range(0, 400, 7)): return x // k, y // k - 79
    raise SystemExit('page not found')


bad = 0
for k in (1, 2):
    for shot, what, box, fg, parts in ROWS:
        im = Image.open('%s/%s-%dx.png' % (D, shot, k)).convert('RGB')
        off = origin(im, k)
        b = (box[0] + off[0], box[1] + off[1], box[2] + off[0], box[3] + off[1])
        s, broken = ink(im, b, k, fg, 8); x0 = min((x for x, _ in s), default=0); m = model(parts); mx = min(x for x, _ in m)
        e = best(m, {(x - x0 + mx, y) for x, y in s}, 3, b[3] - b[1]); bad += e[0] + broken
        if '-v' in sys.argv and e[0]: print(sorted({(x + e[1], y + e[2]) for x, y in m} ^ {(x - x0 + mx, y) for x, y in s})[:12])
        print('%dx %-8s %-15s %3d of %4d pixels different%s' % (k, shot, what, e[0], len(m), '; %d not doubled' % broken if broken else ''))
print('total', bad)
