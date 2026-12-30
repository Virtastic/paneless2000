#!/usr/bin/env python3
"""Build a side-by-side comparison image: ours (left) | real Windows 2000 (right).

usage: <venv>/bin/python -I compare.py <out.png> <ours.png> <ref image> [caption-left] [caption-right] [ref crop x0,y0,x1,y1]

`ours.png` is a shoot.py screenshot; if `ours.png.json` exists (window geometry written by the
autotest hook) a Windows 2000 window frame (title bar, borders, caption buttons) is painted
around each window, because the host has no marco WM: on the real image marco (Redmond97
Millennium frames) draws these.  Nothing is scaled: both halves are 1:1 pixels.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     '../rootfs/usr/local/share/paneless/admintools/icons/16')
FONT_B = '/var/tmp/paneless-build/upper/usr/share/fonts/truetype/wine/tahomabd.ttf'
FONT = '/var/tmp/paneless-build/upper/usr/share/fonts/truetype/wine/tahoma.ttf'
FACE = (212, 208, 200)


def bevel(d, x0, y0, x1, y1, outer=((255, 255, 255), (64, 64, 64)), inner=((212, 208, 200), (128, 128, 128))):
    (lt, rb), (lt2, rb2) = outer, inner
    d.line([(x0, y1), (x0, y0), (x1, y0)], fill=lt2 if outer[0] == FACE else lt)
    d.line([(x0, y1), (x1, y1), (x1, y0)], fill=rb)
    d.line([(x0 + 1, y1 - 1), (x0 + 1, y0 + 1), (x1 - 1, y0 + 1)], fill=lt2 if outer[0] != FACE else lt)
    d.line([(x0 + 1, y1 - 1), (x1 - 1, y1 - 1), (x1 - 1, y0 + 1)], fill=rb2)


def caption_button(d, x, y, kind):
    w, h = 16, 14
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=FACE)
    d.line([(x, y + h - 1), (x, y), (x + w - 1, y)], fill=(255, 255, 255))
    d.line([(x, y + h - 1), (x + w - 1, y + h - 1), (x + w - 1, y)], fill=(64, 64, 64))
    d.line([(x + 1, y + h - 2), (x + w - 2, y + h - 2), (x + w - 2, y + 1)], fill=(128, 128, 128))
    k = (0, 0, 0)
    if kind == 'close':
        for i in range(6):
            d.point([(x + 4 + i, y + 3 + i), (x + 5 + i, y + 3 + i), (x + 9 - i, y + 3 + i),
                     (x + 10 - i, y + 3 + i)], fill=k)
    elif kind == 'max':
        d.rectangle([x + 3, y + 2, x + 11, y + 10], outline=k)
        d.line([(x + 3, y + 3), (x + 11, y + 3)], fill=k)
    elif kind == 'min':
        d.line([(x + 4, y + 9), (x + 9, y + 9)], fill=k)
        d.line([(x + 4, y + 10), (x + 9, y + 10)], fill=k)
    elif kind == 'help':
        f = ImageFont.truetype(FONT_B, 11)
        d.text((x + 5, y + 0), '?', font=f, fill=k)


def frame(img, win):
    """Win2K frame around client rect (x, y, w, h): 4 px border + 18 px caption."""
    d = ImageDraw.Draw(img)
    d.fontmode = '1'
    x, y, w, h = win['x'], win['y'], win['w'], win['h']
    X0, Y0, X1, Y1 = x - 4, y - 23, x + w + 3, y + h + 3
    d.rectangle([X0, Y0, X1, Y1], outline=FACE)
    d.line([(X0, Y1), (X0, Y0), (X1, Y0)], fill=FACE)
    d.line([(X0 + 1, Y1 - 1), (X0 + 1, Y0 + 1), (X1 - 1, Y0 + 1)], fill=(255, 255, 255))
    d.line([(X0, Y1), (X1, Y1), (X1, Y0)], fill=(64, 64, 64))
    d.line([(X0 + 1, Y1 - 1), (X1 - 1, Y1 - 1), (X1 - 1, Y0 + 1)], fill=(128, 128, 128))
    d.rectangle([X0 + 2, Y0 + 2, X1 - 2, Y0 + 22], fill=FACE)
    d.rectangle([X0 + 2, y - 1, X0 + 3, Y1 - 2], fill=FACE)
    d.rectangle([X1 - 3, y - 1, X1 - 2, Y1 - 2], fill=FACE)
    d.rectangle([X0 + 2, Y1 - 3, X1 - 2, Y1 - 2], fill=FACE)
    # caption gradient #0A246A -> #A6CAF0
    cx0, cy0, cx1, cy1 = X0 + 4, Y0 + 4, X1 - 4, Y0 + 21
    a, b = (10, 36, 106), (166, 202, 240)
    for i in range(cx0, cx1 + 1):
        t = (i - cx0) / max(1, cx1 - cx0)
        d.line([(i, cy0), (i, cy1)], fill=tuple(int(a[c] + (b[c] - a[c]) * t) for c in range(3)))
    tx = cx0 + 2
    if win.get('icon') and not win.get('dialog'):
        p = os.path.join(ICONS, win['icon'] + '.png')
        if os.path.exists(p):
            ic = Image.open(p).convert('RGBA')
            img.paste(ic, (cx0 + 1, cy0 + 1), ic)
            tx = cx0 + 20
    f = ImageFont.truetype(FONT_B, 11)
    d.text((tx, cy0 + 2), win['title'], font=f, fill=(255, 255, 255))
    bx = cx1 - 2 - 16
    by = cy0 + 2
    kinds = win.get('buttons') or ('help,close' if win.get('dialog') else 'min,max,close')
    kinds = kinds.split(',')
    for k in reversed(kinds):
        caption_button(d, bx, by, k)
        bx -= 16 if k != 'close' else 18
        if k == 'max':
            bx -= 0


def ours_image(path):
    img = Image.open(path).convert('RGB')
    meta = path + '.json'
    if os.path.exists(meta):
        wins = json.load(open(meta))
        for w in wins:
            frame(img, w)
        x0 = min(w['x'] - 4 for w in wins)
        y0 = min(w['y'] - 23 for w in wins)
        x1 = max(w['x'] + w['w'] + 4 for w in wins)
        y1 = max(w['y'] + w['h'] + 4 for w in wins)
        img = img.crop((max(0, x0), max(0, y0), x1, y1))
    else:
        bb = img.convert('L').point(lambda v: 255 if v else 0).getbbox()
        if bb:
            img = img.crop(bb)
    return img


def main():
    out, ours, ref = sys.argv[1:4]
    capl = sys.argv[4] if len(sys.argv) > 4 else 'PANELESS (this build, real Linux data)'
    capr = sys.argv[5] if len(sys.argv) > 5 else 'Windows 2000 (reference)'
    a = ours_image(ours)
    b = Image.open(ref).convert('RGB')
    if len(sys.argv) > 6:
        b = b.crop(tuple(int(v) for v in sys.argv[6].split(',')))
    pad = 10
    W = a.width + b.width + pad * 3
    H = max(a.height, b.height) + 30 + pad
    s = Image.new('RGB', (W, H), (58, 110, 165))
    d = ImageDraw.Draw(s)
    d.fontmode = '1'
    f = ImageFont.truetype(FONT_B, 11)
    d.text((pad, 8), capl, font=f, fill=(255, 255, 255))
    d.text((a.width + pad * 2, 8), capr, font=f, fill=(255, 255, 255))
    s.paste(a, (pad, 28))
    s.paste(b, (a.width + pad * 2, 28))
    s.save(out)
    print(out, s.size)


if __name__ == '__main__':
    main()
