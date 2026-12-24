#!/usr/bin/env python3
"""tb-crop.py out.png width file.png... : sheet of window pictures at their real size"""
import sys, os
from PIL import Image, ImageDraw
out, W = sys.argv[1], int(sys.argv[2]); ims = []
for f in sys.argv[3:]:
    i = Image.open(f).convert("RGB"); c = i if i.width < 1000 else i.resize((i.width // 2, i.height // 2))
    ims.append((os.path.basename(f)[:-4], c))
rows, r, w = [], [], 0
for n, i in sorted(ims, key=lambda x: -x[1].height):
    if w + i.width + 10 > W and r: rows.append(r); r, w = [], 0
    r.append((n, i)); w += i.width + 10
if r: rows.append(r)
s = Image.new("RGB", (W, sum(max(i.height for _, i in r) + 20 for r in rows)), "white"); d = ImageDraw.Draw(s); y = 0
for r in rows:
    x = 0
    for n, i in r: d.text((x + 2, y + 3), n, fill="black"); s.paste(i, (x, y + 16)); x += i.width + 10
    y += max(i.height for _, i in r) + 20
s.save(out); print(s.size)
