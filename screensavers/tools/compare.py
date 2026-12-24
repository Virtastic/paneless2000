#!/usr/bin/env python3
"""compare.py out.png "ours label" ours.png "real label" real.png [real2.png ...]
Side-by-side: ours | real (each scaled to the same height, real refs upscaled with NEAREST so their
real resolution stays visible), with a caption bar."""
import sys
from PIL import Image, ImageDraw, ImageFont

out, lo, ours, lr, *reals = sys.argv[1:]
H = 600
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)


def fit(p, nearest=False):
    im = Image.open(p).convert("RGB")
    w = round(im.width * H / im.height)
    return im.resize((w, H), Image.NEAREST if nearest and im.height < H else Image.LANCZOS)


tiles = [(fit(ours), lo)] + [(fit(r, True), lr + "  [" + r.split("/")[-1] + "]") for r in reals]
W = sum(t.width for t, _ in tiles) + 12 * (len(tiles) + 1)
img = Image.new("RGB", (W, H + 56), (60, 60, 60))
d = ImageDraw.Draw(img)
x = 12
for t, lab in tiles:
    img.paste(t, (x, 44))
    d.text((x, 12), lab, fill=(255, 255, 255), font=FONT)
    x += t.width + 12
img.save(out)
