#!/usr/bin/env python3
"""compare.py out.png before.png after.png ref.png "caption" [x0,y0,x1,y1 ref crop]
Three columns: before (current tree, stock marco) | ours (patched marco + helpbtn patches) | real Windows 2000.
A 4x zoom strip of each caption's right end (the buttons) is added underneath."""
import sys
from PIL import Image, ImageDraw, ImageFont
out, bef, aft, ref, cap = sys.argv[1:6]
ims = [Image.open(p).convert('RGB') for p in (bef, aft, ref)]
if len(sys.argv) > 6:
    ims[2] = ims[2].crop(tuple(int(v) for v in sys.argv[6].split(',')))
f = ImageFont.truetype('DejaVuSans.ttf', 13)
labels = ['before', 'PANELESS (ours, helpbtn)', 'Windows 2000 (real): ' + cap]
pad, top = 12, 26
zooms = [im.crop((max(0, im.width - 60), 0, im.width, 24)).resize((240, 96), Image.NEAREST) for im in ims]
W = sum(i.width for i in ims) + pad * 4
H = max(i.height for i in ims) + top + pad * 2 + 96 + top
c = Image.new('RGB', (W, H), (58, 110, 165)); d = ImageDraw.Draw(c)
x = pad
y2 = max(i.height for i in ims) + top + pad
for im, lb, z in zip(ims, labels, zooms):
    c.paste(im, (x, top)); d.text((x, 6), lb, fill='white', font=f)
    d.text((x, y2), 'caption buttons x4', fill='white', font=f); c.paste(z, (x, y2 + 20))
    x += im.width + pad
c.save(out, optimize=True)
