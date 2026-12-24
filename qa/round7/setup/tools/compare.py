#!/usr/bin/env python3
"""compare.py OURS.png REFERENCE OUT.png : our wizard (cut out of a 1280x800 screen) beside a real Windows 2000 picture."""
import sys
from PIL import Image
o = Image.open(sys.argv[1]).convert("RGB"); o = o.crop((o.width // 2 - 254, o.height // 2 - 195, o.width // 2 + 254, o.height // 2 + 195))
r = Image.open(sys.argv[2]).convert("RGB")
if r.width < 400: r = r.resize((504, r.height * 504 // r.width), 1)
else: r = r.crop((66, 45, 574, 435))
W = Image.new("RGB", (o.width + r.width + 12, max(o.height, r.height)), (255, 255, 255)); W.paste(r, (0, 0)); W.paste(o, (r.width + 12, 0)); W.save(sys.argv[3])
