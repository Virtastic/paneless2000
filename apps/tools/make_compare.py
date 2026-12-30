#!/usr/bin/env python3
"""Side-by-side QA image: ours (left) | real Windows 2000 (right), 1:1 pixels, captioned.

usage: python -I make_compare.py out.png ours.png ref.png "ref caption" [x0,y0,x1,y1 crop of ref]
`ours.png` is an Xvfb root-window grab on a black root: it is cropped to the non-black
bounding box (the window incl. its frame).
"""
import sys
from PIL import Image, ImageDraw, ImageFont

out, ours, ref, cap = sys.argv[1:5]
a = Image.open(ours).convert('RGB')
bb = a.point(lambda v: 255 if v > 8 else 0).convert('L').getbbox()
a = a.crop(bb) if bb else a
b = Image.open(ref).convert('RGB')
if len(sys.argv) > 5:
    b = b.crop(tuple(int(v) for v in sys.argv[5].split(',')))
try:
    f = ImageFont.truetype('DejaVuSans.ttf', 13)
except OSError:
    f = ImageFont.load_default()
pad, top = 12, 26
W = a.width + b.width + pad * 3
H = max(a.height, b.height) + top + pad
c = Image.new('RGB', (W, H), (58, 110, 165))
d = ImageDraw.Draw(c)
c.paste(a, (pad, top)); c.paste(b, (pad * 2 + a.width, top))
d.text((pad, 6), 'PANELESS (ours)', fill='white', font=f)
d.text((pad * 2 + a.width, 6), 'Windows 2000 (real): ' + cap, fill='white', font=f)
c.save(out, optimize=True)
print(out, c.size)
