#!/usr/bin/env python3
"""contact sheet: tb-sheet.py out.png cols width file.png..."""
import sys, os
from PIL import Image, ImageDraw
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); ims = []
for f in sys.argv[4:]:
    i = Image.open(f).convert("RGB"); i = i.resize((w, max(1, round(i.height * w / i.width))), Image.LANCZOS) if i.width > w else i; ims.append((os.path.basename(f)[:-4], i))
rows = [ims[k:k + cols] for k in range(0, len(ims), cols)]
H = sum(max(i.height for _, i in r) + 22 for r in rows); s = Image.new("RGB", (cols * (w + 8), H), "white"); d = ImageDraw.Draw(s); y = 0
for r in rows:
    for k, (n, i) in enumerate(r): d.text((k * (w + 8) + 2, y + 4), n, fill="black"); s.paste(i, (k * (w + 8), y + 18))
    y += max(i.height for _, i in r) + 22
s.save(out)
