#!/usr/bin/env python3
"""lucon-lines.py IN.ttf OUT.ttf: Lucida Console with the line height of Windows 2000.

GDI makes the line of 10 pt (13.33 px) 13 rows high, FreeType rounds ascent and descent up one by one and gets 14. The ascent in
the tables is lowered to 0.7495 em so that both roundings give 13 (and 12 pt gives 16, as GDI does); the letters stay the same."""
import math, sys
from fontTools.ttLib import TTFont
f = TTFont(sys.argv[1], recalcBBoxes=False, recalcTimestamp=False)
u = f["head"].unitsPerEm
h, o = f["hhea"], f["OS/2"]
old = (h.ascent, h.descent, h.lineGap, o.usWinAscent, o.usWinDescent, o.sTypoAscender, o.sTypoDescender, o.sTypoLineGap)
print(u, old)
new = int(u * 0.7495)
for px in (11, 12, 13.334, 14.667, 16, 18.667, 24):
    print(px, math.ceil(h.ascent * px / u) + math.ceil(-h.descent * px / u), math.ceil(new * px / u) + math.ceil(-h.descent * px / u))
h.ascent = o.usWinAscent = new
if o.sTypoAscender > new:
    o.sTypoAscender = new
f.save(sys.argv[2], reorderTables=False)
