#!/usr/bin/env python3
"""print colour runs along a column or row: rows.py img x|y N  (x N = down column N, y N = along row N)"""
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB"); ax, n = sys.argv[2], int(sys.argv[3])
L = im.height if ax == "x" else im.width; g = (lambda k: im.getpixel((n, k))) if ax == "x" else (lambda k: im.getpixel((k, n)))
o = []; s = 0
for k in range(1, L + 1):
    if k == L or max(abs(a - b) for a, b in zip(g(k), g(s))) > 24: o.append("%d-%d #%02x%02x%02x" % ((s, k - 1) + g(s))); s = k
print("  ".join(o))
