#!/usr/bin/env python3
"""compare.py OURS REF OUT [SCALE] [OURS_CROP x,y,w,h|-] [REF_CROP x,y,w,h|-] [REF_CAPTION]
Side by side: ours (left) | real Windows 2000 (right), nearest-neighbour scaled, with captions."""
import sys
from PIL import Image, ImageDraw


def crop(im, spec):
    if spec and spec != '-':
        x, y, w, h = map(int, spec.split(','))
        im = im.crop((x, y, x + w, y + h))
    return im


ours = Image.open(sys.argv[1]).convert('RGB')
ref = Image.open(sys.argv[2]).convert('RGB')
out = sys.argv[3]
sc = float(sys.argv[4]) if len(sys.argv) > 4 else 1
ours = crop(ours, sys.argv[5] if len(sys.argv) > 5 else None)
ref = crop(ref, sys.argv[6] if len(sys.argv) > 6 else None)
ours = ours.resize((int(ours.width * sc), int(ours.height * sc)), Image.NEAREST)
ref = ref.resize((int(ref.width * sc), int(ref.height * sc)), Image.NEAREST)
pad, top = 12, 22
W = ours.width + ref.width + pad * 3
H = max(ours.height, ref.height) + top + pad
im = Image.new('RGB', (W, H), (58, 110, 165))
d = ImageDraw.Draw(im)
d.text((pad, 5), 'PANELESS Explorer (ours)', fill=(255, 255, 255))
d.text((pad * 2 + ours.width, 5), sys.argv[7] if len(sys.argv) > 7 else 'Real Windows 2000 (reference)', fill=(255, 255, 255))
im.paste(ours, (pad, top))
im.paste(ref, (pad * 2 + ours.width, top))
im.save(out)
print(out, im.size)
