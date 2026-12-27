#!/usr/bin/env python3
"""bmp.py FROM TO: NetMeeting's bitmaps (made with icons.py --bmp) with the colour magenta made transparent"""
import os, sys
from PIL import Image
for n in sorted(os.listdir(sys.argv[1])):
    if n.endswith('-32.png') or n.startswith('nmft-18') and False: continue
    im = Image.open(os.path.join(sys.argv[1], n)).convert('RGBA'); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            if px[x, y][:3] == (255, 0, 255): px[x, y] = (0, 0, 0, 0)
    im.save(os.path.join(sys.argv[2], n), optimize=True)
