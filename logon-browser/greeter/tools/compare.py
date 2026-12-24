#!/usr/bin/env python3
"""Side-by-side + diff of a greeter screenshot against a real Win2K capture.
Usage: compare.py <ref.png> <shot.png> <x0,y0,x1,y1 region> <out.png> [zoom]"""
import sys
from PIL import Image, ImageChops
ref, shot, reg, out = sys.argv[1:5]
z = int(sys.argv[5]) if len(sys.argv) > 5 else 2
box = tuple(int(v) for v in reg.split(","))
a = Image.open(ref).convert("RGB").crop(box)
b = Image.open(shot).convert("RGB").crop(box)
d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
w, h = a.size
o = Image.new("RGB", (w * 3 + 8, h), (255, 0, 255))
o.paste(a, (0, 0)); o.paste(b, (w + 4, 0)); o.paste(Image.merge("RGB", (d, d, d)), (2 * w + 8, 0))
o = o.resize((o.width * z, o.height * z), Image.NEAREST)
o.save(out)
print("differing px:", sum(1 for v in d.getdata() if v), "of", w * h)
