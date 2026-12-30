#!/usr/bin/env python3
"""compare.py ours.png ref.png out.png [ref-crop x0,y0,x1,y1] [scale]
Side by side: ours | real Windows 2000 (same pixel scale), labelled."""
import sys
from PIL import Image, ImageDraw
ours, ref, out = sys.argv[1:4]
a = Image.open(ours).convert("RGB")
r = Image.open(ref).convert("RGB")
if len(sys.argv) > 4 and sys.argv[4] != "-":
    r = r.crop(tuple(int(v) for v in sys.argv[4].split(",")))
sc = int(sys.argv[5]) if len(sys.argv) > 5 else 2
W, H = a.width + r.width + 30, max(a.height, r.height) + 24
c = Image.new("RGB", (W, H), (255, 255, 255))
c.paste(a, (10, 20)); c.paste(r, (a.width + 20, 20))
d = ImageDraw.Draw(c)
d.text((10, 4), "PANELESS (ours)", fill=(0, 0, 0)); d.text((a.width + 20, 4), "Windows 2000 (real)", fill=(0, 0, 0))
c.resize((W * sc, H * sc), Image.NEAREST).save(out)
