#!/usr/bin/env python3
"""compare.py OUT.png LABEL1 IMG1 BOX1 LABEL2 IMG2 BOX2 ...   (BOX = x0,y0,x1,y1 or 'all')
Side-by-side panels, each crop nearest-neighbour scaled by its own ZOOM factor given as img@zoom."""
import sys
from PIL import Image, ImageDraw
out = sys.argv[1]; a = sys.argv[2:]
panels = []
for i in range(0, len(a), 3):
    lab, spec, box = a[i], a[i + 1], a[i + 2]
    path, _, z = spec.partition("@"); z = float(z or 1)
    im = Image.open(path).convert("RGB")
    if box != "all": im = im.crop(tuple(int(v) for v in box.split(",")))
    im = im.resize((int(im.width * z), int(im.height * z)), Image.NEAREST)
    panels.append((lab, im))
W = max(p.width for _, p in panels); H = sum(p.height + 22 for _, p in panels)
s = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(s); y = 0
for lab, p in panels:
    d.text((4, y + 5), lab, fill=(0, 0, 0)); s.paste(p, (0, y + 20)); y += p.height + 22
s.save(out); print(out, s.size)
