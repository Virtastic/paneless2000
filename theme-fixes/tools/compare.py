#!/usr/bin/env python3
"""side-by-side compare: compare.py OUT.png SCALE OURS.png[:x0,y0,x1,y1] REF.png[:x0,y0,x1,y1] [label-ours] [label-ref]
Crops are in source pixels; 'auto' = bounding box of non-black pixels. Nearest-neighbour upscale."""
import sys
from PIL import Image, ImageDraw
out, sc = sys.argv[1], int(sys.argv[2])
def load(spec):
    p, _, c = spec.partition(':')
    im = Image.open(p).convert('RGB')
    if c == 'auto': im = im.crop(im.getbbox())
    elif c: im = im.crop(tuple(int(v) for v in c.split(',')))
    return im.resize((im.width * sc, im.height * sc), Image.NEAREST)
a, b = load(sys.argv[3]), load(sys.argv[4])
la = sys.argv[5] if len(sys.argv) > 5 else 'PANELESS (ours, theme-fixes)'
lb = sys.argv[6] if len(sys.argv) > 6 else 'Windows 2000 (real)'
W = a.width + b.width + 30; H = max(a.height, b.height) + 24
c = Image.new('RGB', (W, H), (255, 0, 255)); d = ImageDraw.Draw(c)
c.paste(a, (10, 18)); c.paste(b, (a.width + 20, 18))
d.text((10, 3), la, fill=(0, 0, 0)); d.text((a.width + 20, 3), lb, fill=(0, 0, 0))
c.save(out); print(out, c.size)
