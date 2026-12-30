#!/usr/bin/env python3
"""Side-by-side comparison: ours (left, Xvfb + marco + PANELESS theme screenshot) | real Windows 2000 (right).

usage: <venv>/bin/python -I compare.py <out.png> <ours.png> <ours crop x,y,w,h|-> <ref> <ref crop x,y,w,h|->
                                        [caption-left] [caption-right]
Nothing is scaled: both halves are 1:1 pixels (Win2K captures are 96 dpi; ours run at GDK_SCALE=1).
"""
import sys

from PIL import Image, ImageDraw, ImageFont

FONT = '/var/tmp/paneless-build/upper/usr/share/fonts/truetype/wine/tahomabd.ttf'
BG = (58, 110, 165)          # Win2K default desktop blue


def crop(im, spec):
    if spec == '-':
        return im
    x, y, w, h = (int(v) for v in spec.split(','))
    return im.crop((x, y, x + w, y + h))


def main():
    out, ours, oc, ref, rc = sys.argv[1:6]
    cl = sys.argv[6] if len(sys.argv) > 6 else 'PANELESS (this build)'
    cr = sys.argv[7] if len(sys.argv) > 7 else 'Windows 2000 (reference)'
    a = crop(Image.open(ours).convert('RGB'), oc)
    b = crop(Image.open(ref).convert('RGB'), rc)
    pad, top = 10, 24
    W = a.width + b.width + pad * 3
    H = max(a.height, b.height) + top + pad
    im = Image.new('RGB', (W, H), BG)
    im.paste(a, (pad, top))
    im.paste(b, (pad * 2 + a.width, top))
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype(FONT, 11)
    except OSError:
        f = ImageFont.load_default()
    d.text((pad, 5), cl, fill=(255, 255, 255), font=f)
    d.text((pad * 2 + a.width, 5), cr, fill=(255, 255, 255), font=f)
    im.save(out)
    print(out, im.size)


if __name__ == '__main__':
    main()
