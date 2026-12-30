#!/usr/bin/env python3
"""The "System" font (vgasys.fon) as a TrueType font for text boxes, out of the dots accessories2 already took from the CD (sysfont.png)."""
import json
import os
import sys
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H + '/../rootfs/usr/lib/paneless-accessories/w2k')
import pixfont
SRC = H + '/../../../../accessories2/rootfs/usr/share/paneless-accessories/'
j = json.load(open(SRC + 'sysfont.json', encoding='utf-8'))
im = Image.open(SRC + 'sysfont.png').convert('RGBA')
g = {}
for c, (x, w) in j['glyphs'].items():
    if len(c) == 1:
        g[ord(c)] = (w, [[int(im.getpixel((x + i, y))[3] > 127) for i in range(w)] for y in range(j['height'])])
out = H + '/../rootfs/usr/share/fonts/truetype/paneless/PANELESS-System.ttf'
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'wb').write(pixfont.build('PANELESS System', g, j['height'], 13))
print(len(g), 'glyphs', os.path.getsize(out))
