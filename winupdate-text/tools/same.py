#!/usr/bin/env python3
"""same.py BEFORE AFTER: (1) shared parts of the window, before against after; (2) text that only moved up with the shorter
heading line; (3) every 2x picture against its 1x picture with each pixel doubled. Prints different pixels."""
import sys
from PIL import Image, ImageChops
B, N = sys.argv[1:3]


def win(path):
    """the window alone: everything that is not the black desktop"""
    i = Image.open(path).convert('RGB'); return i.crop(i.getbbox())


def n(a, b):
    assert a.size == b.size, (a.size, b.size); d = ImageChops.difference(a, b).convert('L').point(lambda v: 255 if v else 0); return d.histogram()[255]


bad = 0
for k in (1, 2):
    c = lambda i, b: i.crop([v * k for v in b])
    for v in ('welcome', 'pick', 'critical', 'review', 'support', 'about'):
        a, b = win('%s/%s-%dx.png' % (B, v, k)), win('%s/%s-%dx.png' % (N, v, k)); r = []
        for what, box in (('title, menu, tool and address bars', (0, 0, 790, 105)), ('left column', (6, 187, 255, 548)), ('status bar', (6, 577, 790, 598))):
            r.append(n(c(a, box), c(b, box)))
        print('%dx %-9s title/menu/toolbar/address %d, left column %d, status bar %d' % ((k, v) + tuple(r))); bad += sum(r)
    for v, box in (('welcome', (272, 232, 780, 405)), ('support', (272, 232, 780, 405)), ('about', (272, 232, 780, 540)), ('review', (272, 232, 780, 300))):
        a, b = win('%s/%s-%dx.png' % (B, v, k)), win('%s/%s-%dx.png' % (N, v, k))
        e = min((n(c(a, box), c(b, (box[0], box[1] - dy, box[2], box[3] - dy))), dy) for dy in range(-1, 5)); print('%dx %-9s body text: %d different, moved up %d px' % ((k, v) + e)); bad += e[0]
    a, b = win(B + '/complete-%dx.png' % k), win(N + '/complete-%dx.png' % k); e = n(c(a, (95, 255, 711, 393)), c(b, (95, 255, 711, 393))); print('%dx message box: %d different' % (k, e)); bad += e
print('total', bad)
for v in 'welcome pick critical windows driver review history personalize support about'.split():
    a, b = win('%s/%s-1x.png' % (N, v)), win('%s/%s-2x.png' % (N, v)); box = (4, 190, 788, 575)      # below the logo, which has its own 2x picture
    print('doubled  %-11s %d' % (v, n(a.crop(box).resize((784 * 2, 385 * 2), Image.NEAREST), b.crop([q * 2 for q in box]))))
