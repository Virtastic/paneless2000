#!/usr/bin/env python3
# menu2x.py SHOT1X X1 Y1 SHOT2X X2 Y2 [W H]: is the 2x window menu an exact 2x2 doubling of the 1x one
# outside the text (frame, glyph column, separator, item rows)?  Text is rendered natively at 2x.
import sys
from PIL import Image
a = Image.open(sys.argv[1]).convert('RGB'); b = Image.open(sys.argv[4]).convert('RGB')
x1, y1, x2, y2 = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[5]), int(sys.argv[6])
W, H = (int(sys.argv[7]), int(sys.argv[8])) if len(sys.argv) > 8 else (146, 129)
TEXT = range(24, W - 4)   # label + Alt+F4 columns (1x)
bad = n = 0; first = None
for y in range(H):
    for x in range(W):
        if x in TEXT and 3 <= y < H - 3:
            continue
        p = a.getpixel((x1 + x, y1 + y))
        for dy in (0, 1):
            for dx in (0, 1):
                n += 1
                q = b.getpixel((x2 + 2 * x + dx, y2 + 2 * y + dy))
                if p != q:
                    bad += 1; first = first or ((x, y), p, q)
print('compared %d 2x px (frame + glyph column), mismatches %d %s' % (n, bad, first or ''))
