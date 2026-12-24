#!/usr/bin/env python3
# framediff.py OURS REF TOP FRAME [SKIPX0 SKIPX1]: pixel-compare the window frame of two framed grabs of
# possibly different sizes (caption-gradient shades are not compared, only frame/button/text colours #d4d0c8 #fff #808080 #404040 #000): caption band (TOP rows; left part aligned left, right part aligned right),
# side borders (FRAME px) and the bottom border.  Columns [SKIPX0,SKIPX1) of the caption (the title
# text, whose gradient position depends on the window width) are skipped.  Prints mismatch counts.
import sys
from PIL import Image
a = Image.open(sys.argv[1]).convert('RGB'); b = Image.open(sys.argv[2]).convert('RGB')
top, fr = int(sys.argv[3]), int(sys.argv[4])
sx0, sx1 = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (10**9, 10**9)
aw, ah = a.size; bw, bh = b.size
half = min(aw, bw) // 2
TOL = 0
PAL = {(212, 208, 200), (255, 255, 255), (128, 128, 128), (64, 64, 64), (0, 0, 0)}   # frame/button/text colours
bad = {'caption-left': 0, 'caption-right': 0, 'left': 0, 'right': 0, 'bottom': 0}
first = {}
def cmp(key, pa, pb, where):
    ca, cb = a.getpixel(pa), b.getpixel(pb)
    if ca == cb or (ca not in PAL and cb not in PAL):
        return   # equal, or both caption-gradient shades (Win2K's gradient depends on the width)
    if max(abs(i - j) for i, j in zip(ca, cb)) > TOL:
        bad[key] += 1; first.setdefault(key, (where, a.getpixel(pa), b.getpixel(pb)))
for y in range(top):
    for x in range(min(half, 40)):           # left caption incl. icon/title start
        if sx0 <= x < sx1: continue
        cmp('caption-left', (x, y), (x, y), (x, y))
    for d in range(1, 70):                   # right caption incl. buttons
        cmp('caption-right', (aw - d, y), (bw - d, y), (-d, y))
for y in range(top, min(ah, bh) - fr):
    for x in range(fr + 1):
        cmp('left', (x, y), (x, y), (x, y))
        cmp('right', (aw - 1 - x, y), (bw - 1 - x, y), (-1 - x, y))
for d in range(1, fr + 1):
    for x in range(min(aw, bw) // 2):
        cmp('bottom', (x, ah - d), (x, bh - d), (x, -d))
        cmp('bottom', (aw - 1 - x, ah - d), (bw - 1 - x, bh - d), (-1 - x, -d))
print(' '.join('%s=%d' % kv for kv in bad.items()))
for k, v in first.items(): print('  first', k, v)
