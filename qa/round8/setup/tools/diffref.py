#!/usr/bin/env python3
"""diffref.py OURS.png REF.png WX WY : pixels of our 504x386 window (cut at WX,WY) that differ from the real one at 68,47, by region."""
import sys
from PIL import Image
o = Image.open(sys.argv[1]).convert("RGB"); r = Image.open(sys.argv[2]).convert("RGB"); wx, wy = int(sys.argv[3]), int(sys.argv[4])
R = {"frame+title": (0, 0, 504, 22), "left edge": (0, 0, 3, 386), "right edge": (501, 0, 504, 386), "bottom": (0, 383, 504, 386), "header icon": (440, 22, 501, 80),
     "header line": (3, 80, 501, 83), "wizard picture": (3, 22, 167, 335), "button line": (3, 334, 501, 338), "Back": (252, 347, 329, 374), "Next/Finish": (329, 347, 408, 374), "icon": (40, 98, 80, 140), "heading": (170, 30, 500, 76)}
for n, (a, b, c, d) in R.items():
    bad = [(x, y) for y in range(b, d) for x in range(a, c) if o.getpixel((wx + x, wy + y)) != r.getpixel((68 + x, 47 + y))]
    print("%-15s %5d of %6d differ" % (n, len(bad), (c - a) * (d - b)), bad[:4])
