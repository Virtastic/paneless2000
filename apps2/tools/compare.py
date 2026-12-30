#!/usr/bin/env python3
"""compare.py ours.png real.png out.png [zoom]  -> side-by-side "PANELESS (ours) | real Windows 2000"."""
import sys
from PIL import Image, ImageDraw
a, b = Image.open(sys.argv[1]).convert("RGB"), Image.open(sys.argv[2]).convert("RGB")
z = int(sys.argv[4]) if len(sys.argv) > 4 else 1
if z > 1:
    a = a.resize((a.width * z, a.height * z), Image.NEAREST)
    b = b.resize((b.width * z, b.height * z), Image.NEAREST)
H = max(a.height, b.height) + 22
c = Image.new("RGB", (a.width + b.width + 12, H), (255, 255, 255))
c.paste(a, (0, 22)); c.paste(b, (a.width + 12, 22))
d = ImageDraw.Draw(c)
d.text((4, 5), "PANELESS (ours)", fill=(0, 0, 0)); d.text((a.width + 16, 5), "real Windows 2000", fill=(0, 0, 0))
c.save(sys.argv[3])
