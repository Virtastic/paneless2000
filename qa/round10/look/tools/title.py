#!/usr/bin/env python3
"""title.py IMG... : first white column and white rows of a caption's text (x 22..60, y 3..21)."""
import sys
from PIL import Image
for p in sys.argv[1:]:
    im=Image.open(p).convert('RGB'); px=im.load()
    pts=[(x,y) for x in range(22,60) for y in range(2,22) if px[x,y]==(255,255,255)]
    print(p.split('/')[-1][:44], min(x for x,_ in pts), min(y for _,y in pts), max(y for _,y in pts)) if pts else print(p,'-')
