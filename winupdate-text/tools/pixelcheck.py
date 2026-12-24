#!/usr/bin/env python3
"""pixelcheck.py: does black-and-white FreeType drawing of the CD's fonts equal a real, unscaled Windows 2000 capture?
Draws a line with the hinted advance widths and slides it over the picture; prints the smallest number of different pixels."""
import sys, freetype as ft
from PIL import Image


def line(path, n, text):
    f = ft.Face(path); f.set_pixel_sizes(0, n); x = 0; px = set()
    for c in text:
        f.load_char(c, ft.FT_LOAD_RENDER | ft.FT_LOAD_TARGET_MONO); g, b = f.glyph, f.glyph.bitmap
        for r in range(b.rows):
            for k in range(b.width):
                if b.buffer[r * b.pitch + (k >> 3)] >> (7 - (k & 7)) & 1:
                    px.add((x + g.bitmap_left + k, r - g.bitmap_top))
        x += round(g.advance.x / 64)
    return px, x


def ink(im, box, fg, bg):
    im = im.convert('RGB').crop(box); d = lambda a, b: sum((p - q) ** 2 for p, q in zip(a, b))
    p = im.load(); return {(x, y) for y in range(im.height) for x in range(im.width) if d(p[x, y], fg) < d(p[x, y], bg)}


def best(px, real, w, h):
    m = None
    for dy in range(0, h + 5):
        for dx in range(-3, w):
            e = len({(x + dx, y + dy) for x, y in px} ^ real)
            if m is None or e < m[0]: m = (e, dx, dy)
    return m


def check(ref, box, fg, bg, path, n, text):
    im = Image.open(ref); real = ink(im, box, fg, bg); px, w = line(path, n, text); e = best(px, real, 14, box[3] - box[1])
    print('%4d of %4d pixels different  %s %d px  %r' % (e[0], len(real), path.split('/')[-1], n, text)); return e


if __name__ == '__main__':
    F = sys.argv[1]; H = sys.argv[2] + '/gg_system_features_help_win2000pro.png'; W = (255, 255, 255)
    check(H, (386, 262, 484, 286), (255, 51, 0), W, F + '/arialbd.ttf', 19, 'Start Here')
    check(H, (282, 417, 478, 430), (0, 0, 0), W, F + '/verdana.ttf', 9, '\u00a9 1985-1999 Microsoft Corporation.')
    check(H, (326, 429, 434, 443), (0, 0, 0), W, F + '/verdana.ttf', 9, 'All rights reserved.')
    for y, t in ((288, 'Find it fast'), (305, "If you've used"), (318, 'Windows before'), (335, 'Troubleshooting'), (352, 'Information and'), (365, 'support on the'), (378, 'Web')):
        check(H, (401, y, 515, y + 14), (0, 51, 102), W, F + '/verdanab.ttf', 11, t)
