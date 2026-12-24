#!/usr/bin/env python3
"""compare.py OUT.png "label=file.png[@zoom]" ...: pictures side by side with labels, enlarged by whole numbers only"""
import sys
from PIL import Image, ImageDraw, ImageFont
f = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans.ttf" if len(sys.argv) and __import__("os").path.exists("/usr/share/fonts/TTF/DejaVuSans.ttf") else __import__("subprocess").run(["fc-match", "-f", "%{file}", "sans"], capture_output=True, text=True).stdout, 13)
ims = []
for a in sys.argv[2:]:
    lab, p = a.split("=", 1)
    z = 1
    if "@" in p and p.rsplit("@", 1)[1].isdigit():
        p, z = p.rsplit("@", 1)
    im = Image.open(p).convert("RGB"); z = int(z)
    ims.append((lab, im.resize((im.width * z, im.height * z), 0)))
W = sum(max(i.width, int(f.getlength(l))) + 16 for l, i in ims) + 16
H = max(i.height for _, i in ims) + 44
o = Image.new("RGB", (W, H), (58, 110, 165)); d = ImageDraw.Draw(o); x = 16
for l, i in ims:
    d.text((x, 8), l, fill="white", font=f); o.paste(i, (x, 30)); x += max(i.width, int(f.getlength(l))) + 16
o.save(sys.argv[1])
