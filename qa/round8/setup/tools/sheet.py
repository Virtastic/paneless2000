#!/usr/bin/env python3
"""sheet.py OUT.png COLUMNS SCALE FILE... : the Setup window of each screen picture, cut out, side by side with its name."""
import os, sys
from PIL import Image, ImageDraw
out, cols, k, files = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
ims = []
for f in files:
    i = Image.open(f).convert("RGB")
    w, h = i.size
    y = (h + (252 if "before" in f or "after" in f else 0) * k) // 2 if os.environ.get("LOW") else h // 2
    ims.append((os.path.basename(f)[:-4], i.crop((w // 2 - 262 * k, y - 215 * k, w // 2 + 262 * k, y + 205 * k))))
W, H = ims[0][1].size
s = Image.new("RGB", (cols * W, -(-len(ims) // cols) * (H + 14)), (255, 255, 255))
for n, (t, i) in enumerate(ims):
    x, y = n % cols * W, n // cols * (H + 14)
    s.paste(i, (x, y + 14)); ImageDraw.Draw(s).text((x + 4, y + 1), t, fill=(0, 0, 0))
s.save(out)
