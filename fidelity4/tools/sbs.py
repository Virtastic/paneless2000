#!/usr/bin/env python3
"""sbs.py out.png "label1" img1[@x0,y0,x1,y1][*scale] "label2" img2[...] ...
Side-by-side compare sheet: each column is an optional crop then a nearest-neighbour scale.
SBS_VERT=1 stacks the images top to bottom instead (label above each)."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]; args = sys.argv[2:]
cols = []
for lab, spec in zip(args[0::2], args[1::2]):
    sc = 1
    if '*' in spec: spec, s = spec.rsplit('*', 1); sc = float(s)
    box = None
    if '@' in spec: spec, b = spec.rsplit('@', 1); box = tuple(int(v) for v in b.split(','))
    im = Image.open(spec).convert('RGB')
    if box: im = im.crop(box)
    if sc != 1: im = im.resize((int(im.width * sc), int(im.height * sc)), Image.NEAREST)
    cols.append((lab, im))
f = ImageFont.truetype('DejaVuSans.ttf', 14)
pad, top = 10, 24
if os.environ.get('SBS_VERT'):
    W = max(i.width for _, i in cols) + 2 * pad
    H = sum(i.height + top for _, i in cols) + pad
    c = Image.new('RGB', (W, H), (255, 0, 255)); d = ImageDraw.Draw(c)
    y = 0
    for lab, im in cols:
        d.text((pad, y + 4), lab, fill=(0, 0, 0), font=f); c.paste(im, (pad, y + top)); y += im.height + top
    c.save(out); sys.exit(0)
W = sum(i.width for _, i in cols) + pad * (len(cols) + 1)
H = max(i.height for _, i in cols) + top + pad
c = Image.new('RGB', (W, H), (255, 0, 255)); d = ImageDraw.Draw(c)
x = pad
for lab, im in cols:
    d.text((x, 4), lab, fill=(0, 0, 0), font=f); c.paste(im, (x, top)); x += im.width + pad
c.save(out)
