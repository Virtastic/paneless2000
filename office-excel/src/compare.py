#!/usr/bin/env python3
"""compare.py OUT.png "LEFT-LABEL" left.png[:x0,y0,x1,y1[@scale]] "RIGHT-LABEL" right.png[:box[@scale]]"""
import sys
from PIL import Image, ImageDraw

def load(spec):
    scale = 1.0
    if "@" in spec:
        spec, sc = spec.rsplit("@", 1); scale = float(sc)
    box = None
    if ":" in spec:
        spec, b = spec.split(":", 1); box = tuple(int(v) for v in b.split(","))
    im = Image.open(spec).convert("RGB")
    if box: im = im.crop(box)
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.NEAREST)
    return im

out, l1, s1, l2, s2 = sys.argv[1:6]
a, b = load(s1), load(s2)
H = max(a.height, b.height) + 24
c = Image.new("RGB", (a.width + b.width + 30, H), (255, 255, 255))
d = ImageDraw.Draw(c)
d.text((4, 4), l1, fill=(0, 0, 0)); d.text((a.width + 26, 4), l2, fill=(0, 0, 0))
c.paste(a, (0, 24)); c.paste(b, (a.width + 30, 24))
d.line([(a.width + 14, 0), (a.width + 14, H)], fill=(255, 0, 0), width=2)
c.save(out); print(out, c.size)
