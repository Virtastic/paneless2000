#!/usr/bin/env python3
"""Side by side: our window | the real one.  usage: compare.py out.png ours.png WxH+X+Y|full ref.png WxH+X+Y|full [label] [scale-of-ours]"""
import re, sys
from PIL import Image, ImageDraw
def cut(f, g):
    i = Image.open(f).convert("RGB")
    if g != "full": w, h, x, y = map(int, re.match(r"(\d+)x(\d+)\+(\d+)\+(\d+)", g).groups()); i = i.crop((x, y, x + w, y + h))
    return i
o, a, ga, b, gb = sys.argv[1:6]; label = sys.argv[6] if len(sys.argv) > 6 else ""
A, B = cut(a, ga), cut(b, gb); H = max(A.height, B.height)
s = Image.new("RGB", (A.width + B.width + 24, H + 22), "white"); d = ImageDraw.Draw(s)
d.text((4, 4), "PANELESS " + label, fill="black"); d.text((A.width + 24, 4), "real (" + b.split("/")[-1] + ")", fill="black")
s.paste(A, (0, 20)); s.paste(B, (A.width + 24, 20)); s.save(o); print(o, A.size, B.size)
